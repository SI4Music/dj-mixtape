"""Compare recognized Vietnamese syllable tokens at three corresponding passages per release."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import subprocess
import unicodedata

import numpy as np
import soundfile as sf
from faster_whisper import WhisperModel
from scipy.signal import butter, sosfilt

from refine_kick import selected_rendition

def edit_distance(a, b):
    row = list(range(len(b) + 1))
    for i, word in enumerate(a, 1):
        prev, row = row, [i]
        for j, other in enumerate(b, 1):
            row.append(min(prev[j] + 1, row[j-1] + 1, prev[j-1] + (word != other)))
    return row[-1]


def decode(model, source, start):
    result = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-ss", str(start), "-i", str(source),
                             "-t", "12", "-vn", "-ar", "16000", "-ac", "1", "-f", "f32le", "-"],
                            check=True, capture_output=True)
    sound = np.frombuffer(result.stdout, dtype="<f4")
    rms = np.sqrt(np.mean(sound ** 2))
    if rms < .002:
        return []
    segments, _ = model.transcribe(sound * (.10 / rms), language="vi", beam_size=3, temperature=0,
                                   condition_on_previous_text=False, vad_filter=False, without_timestamps=True)
    text = " ".join(part.text for part in segments)
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFC", text).casefold(), re.UNICODE)


def examine(model, revision, work, item):
    base = work / item["case_id"]
    rendition = selected_rendition(base)
    listening = json.loads((rendition / "listening.json").read_text())
    sources = {"target": base / "target/source.wav", "target_vocal": base / "target/separated/vocals.wav",
               "render": rendition / "render/reconstruction.wav", "render_vocal": rendition / "render/stems/vocal.wav"}
    latest = max(path.stat().st_mtime_ns for path in sources.values())
    cache = rendition / "word-probe.json"
    if cache.is_file():
        previous = json.loads(cache.read_text())
        if previous["model_revision"] == revision and previous["latest_input_ns"] == latest:
            return previous["rows"]
    duration = listening["duration_s"]
    starts = [listening["cue_s"], round((duration - 12) / 2, 2), round(.85 * (duration - 12), 2)]
    words = [{key: decode(model, path, t) for key, path in sources.items()} for t in starts]
    rows = []
    for i, group in enumerate(words):
        target = group["target"]
        length = len(target)
        agreement = edit_distance(target, group["target_vocal"])
        stable = length >= 5 and len(group["target_vocal"]) >= 5 and agreement / length <= .40
        rows.append({
            "case_id": item["case_id"], "song": item["song"], "start_s": starts[i], "end_s": round(starts[i] + 12, 3),
            "model_revision": revision, "reference_master_tokens": length, "reference_vocal_tokens": len(group["target_vocal"]),
            "reference_master_vs_vocal_edits": agreement, "reference_readable_by_model": stable,
            "render_master_tokens": len(group["render"]), "render_master_edits": edit_distance(target, group["render"]),
            "render_vocal_edits": edit_distance(target, group["render_vocal"]),
            "other_passage_render_master_edits": edit_distance(target, words[(i+1) % len(words)]["render"]),
        })
    cache.write_text(json.dumps({"model_revision": revision, "latest_input_ns": latest, "rows": rows},
                                ensure_ascii=False, indent=2) + "\n")
    return rows


def vocal_context(base, rendition, row):
    rate = 44100
    def clip(path):
        with sf.SoundFile(path) as audio:
            if audio.samplerate != rate:
                raise ValueError("Unexpected rate in the word probe")
            audio.seek(round(row["start_s"] * rate))
            return audio.read(12 * rate, dtype="float32", always_2d=True)
    target = clip(base / "target/separated/vocals.wav")
    reference_bed = clip(base / "target/source.wav") - target
    stems = rendition / "render/stems"
    candidate = clip(stems / "vocal.wav")
    candidate_bed = sum(clip(stems / (role + ".wav")) for role in ("drums", "music", "bass"))
    sos = butter(3, [1000, 4000], btype="bandpass", fs=rate, output="sos")
    def energy(stereo):
        filtered = sosfilt(sos, stereo, axis=0)
        hop = rate // 10
        return np.mean(filtered[:len(filtered)//hop*hop].reshape(-1, hop, 2)**2, axis=(1, 2))
    for name, lead, bed in (("reference", target, reference_bed), ("render", candidate, candidate_bed)):
        voice = energy(lead)
        active = voice > max(np.percentile(voice, 90) * .02, 1e-10)
        margin = 10 * np.log10((voice + 1e-12) / (energy(bed) + 1e-12))
        for percentile in (10, 50):
            row[f"{name}_1k_4k_vocal_over_bed_p{percentile}_db"] = (
                round(float(np.percentile(margin[active], percentile)), 2) if active.any() else None)
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "results", "model"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    with (args.results / "coverage.csv").open() as f:
        vpop = {r["case_id"] for r in csv.DictReader(f) if r["source_genre"] == "V-pop"}
    items = json.loads((args.work / "manifest.json").read_text())
    model = WhisperModel(str(args.model), device="cpu", compute_type="int8", cpu_threads=1, local_files_only=True)
    with (args.model / "model.bin").open("rb") as stream:
        revision = hashlib.file_digest(stream, "sha256").hexdigest()
    rows = []
    for item in items:
        base = args.work / item["case_id"]
        if item["case_id"] in vpop and (base / "completed.json").exists():
            rendition = selected_rendition(base)
            rows.extend(vocal_context(base, rendition, row) for row in examine(model, revision, args.work, item))
            print(item["song"], flush=True)
    if rows:
        path = args.results / "vietnamese-word-probe.csv"
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)
        tmp.replace(path)


if __name__ == "__main__":
    main()
