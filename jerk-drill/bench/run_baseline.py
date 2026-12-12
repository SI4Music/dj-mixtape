"""Run the frozen source-only eight-bar arrangement through the installed renderer."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import numpy as np
import soundfile as sf
from scipy.signal import correlate, stft, welch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
from render import render, write_json, GROOVES

RATE = 11025
BASE_BPM = 148
BARS = 8


def decode(path, rate=RATE, channels=1, start=None, length=None):
    args = ["ffmpeg", "-nostdin", "-hide_banner", "-loglevel", "error"]
    if start is not None:
        args.extend(["-ss", str(start)])
    args.extend(["-i", str(path), "-vn"])
    if length is not None:
        args.extend(["-t", str(length)])
    args.extend(["-ar", str(rate), "-ac", str(channels), "-f", "f32le", "-"])
    return np.frombuffer(subprocess.check_output(args), dtype="<f4").reshape(-1, channels)


def pulse(audio):
    hop = 110
    _, _, levels = stft(audio, RATE, nperseg=1024, noverlap=1024-hop)
    log_mag = np.log1p(500 * np.abs(levels))
    change = np.maximum(0, np.diff(log_mag, axis=1)).mean(0)
    centered = change - change.mean()
    corr = correlate(centered, centered, method="fft")[len(change)-1:]
    lags = np.arange(32, 61)
    strength = corr[lags] / np.maximum(1, len(change) - lags)
    lag = lags[int(np.argmax(strength))]
    y0, y1, y2 = corr[lag-1:lag+2]
    denom = 2 * (2 * y1 - y0 - y2)
    offset = float(np.clip((y2-y0)/denom, -0.5, 0.5)) if abs(denom) > 1e-8 else 0
    period = (lag + offset) * hop / RATE
    times = np.arange(len(change)) * hop / RATE
    phases = np.arange(48) * period / 48
    energy = [np.interp(np.arange(phase, times[-1], period), times, change).mean() for phase in phases]
    return 60 / period, float(phases[np.argmax(energy)])


def roots(path, bpm):
    audio, rate = sf.read(path, dtype="float32")
    mono = audio.mean(axis=1)
    names = "C C# D D# E F F# G G# A A# B".split()
    notes = []
    for bar in range(BARS):
        left, right = [round(x * 240 * rate / bpm) for x in (bar, bar+1)]
        section = mono[left:right]
        if len(section) < 512 or np.max(np.abs(section)) < 0.001:
            notes.append(None)
            continue
        freq, power = welch(section, rate, nperseg=min(16384, len(section)))
        band = (freq >= 34) & (freq <= 180)
        hz = freq[band][np.argmax(power[band])]
        midi = int(round(69 + 12 * np.log2(hz/440)))
        notes.append(names[midi % 12] + "1")
    return notes


def prepare(row, media, output):
    key = row["original_media_page"].rsplit("/", 1)[-1]
    path = media / (key + ".mp3")
    if not row["original_media_page"] or not path.is_file():
        return None
    receipt = json.loads((media / (key + ".json")).read_text())
    folder = output / row["case_id"]
    folder.mkdir(exist_ok=True)
    start = min(0.28 * receipt["duration_s"], max(0, receipt["duration_s"] - 34))
    inspection = decode(path, start=start, length=32)[:, 0]
    bpm, phase = pulse(inspection)
    cue = start + phase + 4 * 60 / bpm
    duration = BARS * 240 / bpm
    source = decode(path, rate=44100, channels=2, start=cue, length=duration)
    if len(source) < 44100*(duration-0.025):
        raise ValueError("Source ends inside the excerpt")
    signature = {"id": row["case_id"], "file_sha256": receipt["sha256"], "source_start_s": cue,
                 "source_duration_s": duration, "source_bpm_estimate": bpm}
    prior = folder / "source.json"
    if prior.exists() and json.loads(prior.read_text()) != signature:
        raise ValueError("Existing output contains a different source or cue")
    sf.write(folder / "source.wav", source, 44100, subtype="FLOAT")
    write_json(prior, signature)
    return {"id": row["case_id"], "folder": str(folder.resolve()), **signature}


def produce(job, adaptive=False):
    folder = Path(job["folder"])
    dest = folder / ("source-tempo" if adaptive else "baseline")
    if dest.exists():
        return json.loads((dest / "audit.json").read_text())
    bpm = job["source_bpm_estimate"]
    # The optional development experiment only changes the destination tempo.
    target = round(float(np.clip(bpm, 134, 156)), 2) if adaptive else BASE_BPM
    parts = folder / "separated"
    plan = {"bpm": target, "seed": 313, "target_lufs": -14, "true_peak_dbtp": -1.35,
            "kick_duck_db": 1.5, "sections": [{"name": "Interior phrase", "bars": BARS,
            "patterns": ["bounce-a", "bounce-b", "bounce-a", "turnaround"],
            "roots": roots(parts / "bass.wav", bpm)}], "clips": []}
    for track, stem, gain in (("vocal", "vocals", 0), ("music", "other", -4)):
        plan["clips"].append({"track": track, "file": str(parts / (stem+".wav")), "start_s": 0,
                              "end_s": job["source_duration_s"], "at_beat": 0,
                              "length_beats": 4*BARS, "gain_db": gain})
    plan_path = folder / (dest.name + "-input.json")
    write_json(plan_path, plan)
    return render(plan_path, dest)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus", type=Path, default=HERE/"corpus.csv")
    p.add_argument("--media", required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--separator-python", required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    with args.corpus.open() as f:
        rows = list(csv.DictReader(f))
    stamp = {str(p.name): hashlib.sha256(p.read_bytes()).hexdigest()
             for p in [args.corpus, HERE.parent/"scripts/render.py", GROOVES, Path(__file__), HERE/"separate.py"]}
    lock = args.out / "run-inputs.json"
    if lock.exists() and stamp != json.loads(lock.read_text()):
        p.error("Use a new output directory for a different corpus or implementation.")
    write_json(lock, stamp)
    jobs = {}
    results = {}
    for row in sorted(rows, key=lambda r: not bool(r['drill_media_page'])):
        key = row["case_id"]
        try:
            job = prepare(row, args.media, args.out)
            if job:
                jobs[key] = job
            else:
                results[key] = "original audio unavailable"
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            results[key] = str(exc)
    queue = args.out / "queue.json"
    write_json(queue, list(jobs.values()))
    print(f"Prepared {len(jobs)} of {len(rows)} source recordings.", flush=True)
    def work(key):
        try:
            produce(jobs[key])
            return "rendered"
        except (ValueError, OSError, subprocess.SubprocessError) as exc:
            return "render error: " + str(exc)
    command = [args.separator_python, str(HERE/"separate.py"), str(queue)]
    with subprocess.Popen(command, stdout=subprocess.PIPE, text=True) as process, ThreadPoolExecutor(1) as pool:
        futures = {}
        for line in process.stdout:
            event = json.loads(line)
            if event.get("ok"):
                futures[event["id"]] = pool.submit(work, event["id"])
            else:
                results[event["id"]] = event["error"]
        for key, task in futures.items():
            results[key] = task.result()
        code = process.wait()
    for key in jobs:
        results.setdefault(key, f"separator exited {code}")
    write_json(args.out/"results.json", results)
    print(f"Rendered {sum(v == 'rendered' for v in results.values())} of {len(rows)} cases.", flush=True)


if __name__ == "__main__":
    main()
