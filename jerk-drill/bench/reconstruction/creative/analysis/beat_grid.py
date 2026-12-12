"""Estimate an independent full-song beat grid with the official Beat This! small0 checkpoint."""
import argparse
import csv
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import torch
from beat_this.inference import Audio2Beats

SMALL0_SHA = "6074be2c4d490c5f6101fcc374a1ec72ae93456e23bb6019783b849f5dc7d47b"


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--recording", action="append", nargs=2, metavar=("LABEL", "PATH"), required=True)
    p.add_argument("--threads", type=int, default=1)
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    checkpoint_hash = hashlib.sha256(args.model.read_bytes()).hexdigest()
    if checkpoint_hash != SMALL0_SHA:
        raise ValueError("This comparison requires the authors' small0 checkpoint")
    torch.set_num_threads(args.threads)
    torch.set_num_interop_threads(1)
    net = Audio2Beats(str(args.model), device="cpu", float16=False, dbn=False)
    summary = {"model": "Beat This! small0", "checkpoint_sha256": checkpoint_hash,
               "upstream": "https://github.com/CPJKU/beat_this", "runtime": torch.__version__, "tracks": {}}
    tracks = {}
    for label, path in args.recording:
        data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", path, "-ar", "44100", "-ac", "2",
                                        "-f", "f32le", "pipe:1"])
        signal = np.frombuffer(data, np.float32).reshape(-1, 2)
        with torch.inference_mode():
            beats, down = net(signal, 44100)
        with (args.out / (label + "-beats.csv")).open("w") as table:
            writer = csv.writer(table)
            writer.writerow(["seconds", "downbeat"])
            positions = set(np.round(down, 5))
            writer.writerows([(f"{t:.2f}", int(round(t, 5) in positions)) for t in beats])
        tracks[label] = (beats, down)
        period = float(np.median(np.diff(beats))) if len(beats) > 1 else None
        summary["tracks"][label] = {
            "samples": signal.shape[0], "source_sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(),
            "beat_count": len(beats), "downbeat_count": len(down),
            "median_interval_s": round(period, 5) if period else None,
            "median_interval_bpm": round(60 / period, 2) if period else None}
        print(label, summary["tracks"][label], flush=True)
    if {"release", "revised"} <= tracks.keys():
        for i, kind in enumerate(["beat", "downbeat"]):
            left, right = tracks["release"][i], tracks["revised"][i]
            l, r, n = 0, 0, 0
            errors = []
            while l < len(left) and r < len(right):
                dt = right[r] - left[l]
                if dt < -.070:
                    r += 1
                elif dt > .070:
                    l += 1
                else:
                    n += 1
                    errors.append(abs(dt))
                    l += 1
                    r += 1
            summary[kind + "_release_vs_revised"] = {
                "tolerance_seconds": .070, "matches": n,
                "pairwise_f1": round(2 * n / (len(left) + len(right)), 4) if len(left) + len(right) else None,
                "median_abs_matched_seconds": round(float(np.median(errors)), 3) if n else None}
    (args.out / "beat-receipt.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
