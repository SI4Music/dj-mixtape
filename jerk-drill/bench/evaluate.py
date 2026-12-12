"""Compare a saved production run with corresponding passages of its published targets."""
import argparse
import csv
import json
import hashlib
from pathlib import Path
import sys
import tempfile

import numpy as np
import soundfile as sf
from scipy.signal import butter, fftconvolve, sosfilt, stft

from run_baseline import HERE, RATE as ANALYSIS_RATE, decode
from render import RATE, measure, write_json
from review_mix import export_matched, read_window, spectrum

HOP = 512
MIN_CORRELATION = 0.45
MIN_NULL_MARGIN = 0.08


def chroma(audio):
    freq, _, z = stft(audio, ANALYSIS_RATE, nperseg=4096, noverlap=4096-HOP)
    valid = (freq >= 160) & (freq <= 2350)
    pitches = np.rint(69 + 12 * np.log2(freq[valid]/440)).astype(int) % 12
    mag = np.abs(z[valid])
    # Retain peaks with definition above adjacent FFT bins. Broadband drums otherwise flatten the contour.
    narrow = np.maximum(0, mag - (np.roll(mag, 2, axis=0) + np.roll(mag, -2, axis=0)) / 2)
    values = np.stack([narrow[pitches == note].sum(0) for note in range(12)], axis=1)
    values = np.sqrt(values + 1e-12)
    return values / np.maximum(np.linalg.norm(values, axis=1, keepdims=True), 1e-6)


def moving_correlations(template, reference):
    n = len(template)
    src = template - template.mean(0)
    src_norm = np.linalg.norm(src)
    sums = np.vstack((np.zeros((1, 12)), np.cumsum(reference, axis=0, dtype=np.float64)))
    squares = np.r_[0, np.cumsum(np.square(reference).sum(1), dtype=np.float64)]
    energy = squares[n:] - squares[:-n] - ((sums[n:] - sums[:-n])**2).sum(1) / n
    denominator = np.maximum(1e-8, src_norm * np.sqrt(np.maximum(0, energy)))
    best = (-1, 0, 0)
    for shift in range(-4, 5):
        oriented = np.roll(src, shift, axis=1)
        # Sliding, mean-centred correlation across all twelve pitch classes.
        scores = fftconvolve(reference, oriented[::-1], mode="valid", axes=0).sum(1) / denominator
        idx = int(np.argmax(scores))
        best = max(best, (float(scores[idx]), idx, shift))
    return best


def locate(template, reference, src_duration):
    if len(template) < 12 or len(reference) < 20:
        raise ValueError("Too little audio for estimating a phrase correspondence")
    chunks = np.array_split(template, 8)
    control = np.vstack([chunks[i] for i in (5, 1, 7, 2, 0, 6, 3, 4)])
    peaks = []
    for trial in (template, control):
        best = (-1, 0, 0, 1)
        for factor in np.linspace(.65, 1.45, 33):
            n = round(len(trial)*factor)
            if n > len(reference):
                continue
            at = np.linspace(0, len(trial)-1, n)
            warped = np.stack([np.interp(at, np.arange(len(trial)), v) for v in trial.T], axis=1)
            score, idx, shift = moving_correlations(warped, reference)
            best = max(best, (score, idx, shift, factor))
        peaks.append(best)
    score, idx, shift, ratio = peaks[0]
    margin = score-peaks[1][0]
    if score < 0:
        raise ValueError("The target is shorter than the query")
    return {"reference_start_s": round(idx*HOP/ANALYSIS_RATE, 4),
            "reference_duration_s": round(src_duration*ratio, 4), "pitch_offset_semitones": shift,
            "reference_to_source_duration_ratio": round(ratio, 3), "chroma_correlation": round(score, 4),
            "margin_over_shuffled_query": round(margin, 4),
            "cue_status": "proposed" if score >= MIN_CORRELATION and margin >= MIN_NULL_MARGIN else "needs manual cue"}


def match_recording(folder, ref_path, duration):
    key = {"source":hashlib.sha256((folder/"source.wav").read_bytes()).hexdigest(),
           "reference":hashlib.sha256(ref_path.read_bytes()).hexdigest(), "algorithm":"chroma-v1"}
    cache = folder/"phrase-proposal.json"
    if cache.exists():
        saved = json.loads(cache.read_text())
        if saved["input"] == key:
            return saved["proposal"]
    proposal = locate(chroma(decode(folder/"source.wav")[:, 0]), chroma(decode(ref_path)[:, 0]), duration)
    write_json(cache, {"input":key, "proposal":proposal})
    return proposal


def audio_features(audio, meter):
    spec = spectrum(audio)
    low = sum(spec[part]["energy_pct"] or 0 for part in ("25-60", "60-120"))
    bass = sosfilt(butter(3, [30, 120], fs=RATE, btype="bandpass", output="sos"), audio, axis=0)
    width = round(.05 * RATE)
    envelope = np.mean(bass[:len(bass)//width*width].reshape(-1, width, 2)**2, axis=(1,2))
    spread = 10*np.log10((np.percentile(envelope, 90)+1e-12)/(np.percentile(envelope, 25)+1e-12))
    return {"low_energy_pct": round(low, 3), "bass_envelope_spread_db": round(float(spread), 3),
            "peak_to_loudness_db": round(meter["true_peak_dbtp"]-meter["lufs_i"], 3),
            "mono_160_5000_vs_full_stereo_db": spec["mono_160_5000_vs_full_stereo_db"]}


def audition(tracks, destination, metrics=True):
    destination.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp:
        meter_path = Path(temp)/"scan.wav"
        previews = []
        for label, audio in tracks.items():
            sf.write(meter_path, audio, RATE, subtype="FLOAT")
            previews.append((dict(label=label, **measure(meter_path)), audio))
        logged = export_matched(previews, destination)
    spread = max(x['lufs_i'] for x in logged)-min(x['lufs_i'] for x in logged)
    if spread > .20001:
        raise ValueError("Playback loudness spread exceeds 0.2 LU")
    for info in logged:
        wav = destination / info["file"]
        flac = wav.with_suffix(".flac")
        with sf.SoundFile(wav) as source, sf.SoundFile(flac, "w", source.samplerate,
                source.channels, subtype="PCM_24") as target:
            for block in source.blocks(blocksize=65536, dtype="int32"):
                target.write(block)
        with sf.SoundFile(wav) as expected, sf.SoundFile(flac) as actual:
            if expected.frames != actual.frames or any(
                not np.array_equal(block, actual.read(len(block), dtype="int32"))
                for block in expected.blocks(blocksize=65536, dtype="int32")
            ):
                raise ValueError("Lossless audition conversion changed decoded samples")
        wav.unlink()
        info["file"] = flac.name
    features = {s["label"]:audio_features(a, s) for s,a in previews} if metrics else {}
    return logged, round(spread, 3), features


def run(args):
    if not (args.run/"results.json").is_file():
        raise ValueError("Finish the baseline render before evaluating it.")
    with args.corpus.open() as f:
        rows = list(csv.DictReader(f))
    states = json.loads((args.run/"results.json").read_text())
    outcomes, trials = [], []
    args.out.mkdir(parents=True, exist_ok=True)
    for row in rows:
        key = row["case_id"]
        folder = args.run/key
        result = {"case_id": key, "song": row["song"], "split": row["split"],
                  "render_status": states[key], "comparison": "no candidate", "listening": "unrated"}
        outcomes.append(result)
        if states[key] != "rendered":
            continue
        audit = json.loads((folder/"baseline/audit.json").read_text())
        cue = json.loads((folder/"source.json").read_text())
        result.update({"source_bpm_estimate": round(cue["source_bpm_estimate"], 2),
                       "source_start_s": round(cue["source_start_s"], 4),
                       "source_duration_s": round(cue["source_duration_s"], 4),
                       "warp_ratio": round(audit["clips"][0]["tempo_ratio"], 4),
                       "candidate_lufs_i": audit["wav"]["lufs_i"], "candidate_dbtp": audit["wav"]["true_peak_dbtp"],
                       "gain_limited_by_peak": audit["master_gain_limited_by_peak"]})
        ref_id = row["drill_media_page"].rsplit("/",1)[-1]
        path = args.media/(ref_id+".mp3")
        result["comparison"] = "reference audio unavailable"
        if not ref_id or not path.is_file():
            continue
        try:
            match = match_recording(folder, path, cue["source_duration_s"])
            result.update(match)
            if match["cue_status"] != "proposed":
                result["comparison"] = "manual phrase alignment needed"
                continue
            dest = args.out/"audio"/key
            tracks = {"original": read_window(folder/"source.wav", 0, cue["source_duration_s"]),
                      "candidate": sf.read(folder/"baseline/mix.wav", dtype="float32")[0],
                      "reference": read_window(path, match["reference_start_s"], match["reference_duration_s"])}
            logs, spread, stats = audition(tracks,dest)
            result.update(comparison="matched by contour, listener confirmation pending", match_spread_lu=spread)
            for metric in stats["candidate"]:
                for name in ("original","candidate","reference"):
                    result[f"{name}_{metric}"] = stats[name][metric]
                result["delta_"+metric] = round(stats["candidate"][metric]-stats["reference"][metric], 3)
            trials.append({"id":key, "song":row["song"], "artist":row["primary_artist"], "kind":"Published drill vs harness",
                           "cue":f"Interior phrase, original at {cue['source_start_s']:.1f} s. Confirm the phrase by ear.",
                           "source":"audio/"+key+"/original.flac", "left":"audio/"+key+"/candidate.flac",
                           "right":"audio/"+key+"/reference.flac", "leftName":"Frozen harness", "rightName":"Published drill mix",
                           "spreadLU":spread, "levels":logs})
        except (OSError, ValueError, RuntimeError, ArithmeticError) as exc:
            result["comparison"] = "comparison error: "+str(exc)
    fields = list(dict.fromkeys(k for r in outcomes for k in r))
    with (args.out/"runs.csv").open("w", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=fields);writer.writeheader();writer.writerows(outcomes)
    write_json(args.out/"trials.json", trials)
    print(f"{len(outcomes)} statuses, {len(trials)} listening trials.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    for key in ("run","media","out"):
        p.add_argument("--"+key,required=True,type=Path)
    run(p.parse_args())
