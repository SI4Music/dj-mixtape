"""Locate reconstruction errors in successive passages on the published timeline."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf
import soxr

from grade import SR, distance, event_f1, mel_power, onset_times
from refine_kick import selected_rendition
from support import write_json, write_rows


PASSAGE_SECONDS = 12
SIZES = (1024, 4096)


def rms_and_width(stereo):
    left, right = stereo.T
    mid_power = np.mean(((left + right) * .5) ** 2, dtype="float64")
    side_power = np.mean(((left - right) * .5) ** 2, dtype="float64")
    return mid_power + side_power, 10 * np.log10((side_power + 1e-12) / (mid_power + 1e-12))


def track_rms(stream):
    power = sum(np.sum(block ** 2, dtype="float64") for block in
                stream.blocks(blocksize=65536, dtype="float32", always_2d=True))
    stream.seek(0)
    return np.sqrt(power / (stream.frames * stream.channels))


def analyze_passages(folder):
    target = folder / "target/source.wav"
    candidate = folder / "render/reconstruction.wav"
    passages = []
    with sf.SoundFile(target) as reference, sf.SoundFile(candidate) as render:
        if (reference.samplerate, render.samplerate, reference.channels, render.channels) != (SR, SR, 2, 2):
            raise ValueError("Expected matched stereo masters at 44.1 kHz")
        if reference.frames != render.frames:
            raise ValueError("Master timelines differ")
        reference_gain, render_gain = track_rms(reference), track_rms(render)
        if min(reference_gain, render_gain) <= 1e-7:
            raise ValueError("Cannot measure a silent master")
        for first in range(0, reference.frames, PASSAGE_SECONDS * SR):
            a = reference.read(PASSAGE_SECONDS * SR, dtype="float32", always_2d=True) / reference_gain
            b = render.read(len(a), dtype="float32", always_2d=True) / render_gain
            a_power, a_width = rms_and_width(a)
            b_power, b_width = rms_and_width(b)
            a_mono = soxr.resample(a.mean(axis=1), SR, 16000)
            b_mono = soxr.resample(b.mean(axis=1), SR, 16000)
            spectral = []
            for size in SIZES:
                ref_mel, cand_mel = mel_power(a_mono, size), mel_power(b_mono, size)
                if np.any(ref_mel > 1e-9) or np.any(cand_mel > 1e-9):
                    spectral.append(distance(cand_mel, ref_mel))
            # Identical silent segments have zero error. Exclude a silent reference
            # and short final remainders from the listening cue selection below.
            ref_hits, cand_hits = (onset_times(a, SR), onset_times(b, SR)) if len(a) >= SR // 100 else ([], [])
            f1, matched = event_f1(ref_hits, cand_hits, .05)
            level_delta = 10 * np.log10((b_power + 1e-12) / (a_power + 1e-12))
            passages.append({
                "start_s": round(first / SR, 3),
                "end_s": round((first + len(a)) / SR, 3),
                "reference_rms_vs_track_db": round(10 * np.log10(max(a_power, 1e-12)), 2),
                "spectral_error_db": round(float(np.mean(spectral)) if spectral else 0.0, 3),
                "level_delta_db": round(float(level_delta), 2),
                "side_mid_delta_db": round(float(b_width - a_width), 2),
                "target_low_attacks": len(ref_hits),
                "rendered_low_attacks": len(cand_hits),
                "matched_within_50ms": matched,
                "low_attack_f1": round(f1, 4) if f1 is not None else None,
            })
    candidates = [row for row in passages if row["end_s"] - row["start_s"] >= 8
                  and row["reference_rms_vs_track_db"] >= -25]
    worst = max(candidates, key=lambda row: row["spectral_error_db"]) if candidates else None
    return {"span_s": PASSAGE_SECONDS, "largest_spectral_error_passage": worst, "passages": passages}


def run(work, results):
    all_rows = []
    own_signature = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    for item in json.loads((work / "manifest.json").read_text()):
        folder = work / item["case_id"]
        receipt = folder / "completed.json"
        if not receipt.exists():
            continue
        folder = selected_rendition(folder)
        signature = json.loads(receipt.read_text())["signature"] + "/" + own_signature
        output = folder / "passages.json"
        data = json.loads(output.read_text()) if output.exists() else {}
        if data.get("signature") != signature:
            data = analyze_passages(folder)
            data["signature"] = signature
            write_json(output, data)
        all_rows.extend(dict(case_id=item["case_id"], song=item["song"], **row) for row in data["passages"])
    if all_rows:
        write_rows(results / "passages.csv", all_rows)
    print(f"{len(all_rows)} time-coded passages across {len(set(r['case_id'] for r in all_rows))} recordings", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    run(args.work, args.results)
