"""Measure complete local files. Keep every edition separate from its online namesakes."""

import argparse
import csv
import hashlib
import json
import re
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import rfft

ROOT = Path(__file__).resolve().parent
MED_SHA = "e2d3690c28084e23ec9028857ccb259b682e549a90cfcbe31390bd5ed35c3a23"


def read_med(path):
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != MED_SHA:
        raise ValueError("Use the pinned MED data.json for this experiment")
    return json.loads(raw)


def dump(path, rows):
    if not rows:
        raise ValueError(f"No observations for {path}")
    path.parent.mkdir(exist_ok=True, parents=True)
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def meter(path):
    log = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stderr.decode()

    def last(pattern):
        return float(re.findall(pattern, log)[-1])

    return {
        "lufs_i": last(r"I:\s+([-\d.]+) LUFS"),
        "true_peak_dbtp": last(r"Peak:\s+([-\d.]+) dBFS"),
        "lra_lu": last(r"LRA:\s+([\d.]+) LU"),
    }


def measure(path):
    x, sr = sf.read(path, always_2d=True, dtype="float32")
    if x.shape[1] != 2 or sr < 22050 or len(x) < sr * 2 or not np.isfinite(x).all():
        raise ValueError(
            f"Expected finite stereo music at 22.05 kHz or higher in {path}"
        )
    energy = (x[:, 0] ** 2 + x[:, 1] ** 2) * 0.5
    power = energy.mean(dtype="float64")
    if power < 1.0e-12:
        raise ValueError(f"Silence in {path}")
    window = int(0.4 * sr)
    env = 10 * np.log10(
        energy[: len(x) // window * window].reshape(-1, window).mean(1) + 1.0e-15
    )
    lo, hi = np.percentile(env[env >= env.max() - 40], [10, 90])
    n = 4096
    taper = np.hanning(n).astype("float32")
    spec = np.zeros(n // 2 + 1)
    for ch in x.T:
        frames = ch[: len(ch) // n * n].reshape(-1, n)
        spec += (np.abs(rfft(frames * taper, axis=-1)) ** 2).sum(0, dtype="float64")
    bins = np.fft.rfftfreq(n, 1 / sr)

    def band(a, b):
        return spec[(bins >= a) & (bins < b)].sum()

    def relative(a, b):
        return 10 * np.log10(max(band(a, b) / band(30, 10000), 1.0e-12))

    values = dict(
        duration_s=len(x) / sr,
        mid_pct=25 * ((x[:, 0] + x[:, 1]) ** 2).mean(dtype="float64") / power,
        dyn_db=hi - lo,
        crest_db=20 * np.log10(np.max(np.abs(x)) / np.sqrt(power)),
        low_db=relative(30, 120),
        mud_db=relative(180, 420),
        presence_db=relative(1500, 4500),
        high_db=relative(6000, 10000),
        **meter(path),
    )
    return dict(
        sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
        **{k: round(float(v), 5) for k, v in values.items()},
    )


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["med", "editions"])
    ap.add_argument("audio", type=Path)
    ap.add_argument("--ratings", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "data")
    args = ap.parse_args()
    if args.mode == "med":
        jobs = [
            (m["mix_id"], args.audio / s["song_id"] / Path(m["audio_path"]).name)
            for s in read_med(args.ratings)["songs"]
            for m in s["mixes"]
        ]
    else:
        with (ROOT / "data/editions.csv").open(encoding="utf-8") as f:
            jobs = [
                (r["edition"], args.audio / (r["edition"] + ".mp3"))
                for r in csv.DictReader(f)
                if r["status"] == "ready"
            ]

    def extract(job):
        key, path = job
        row = dict(recording=key, **measure(path))
        print(key, row["lufs_i"], flush=True)
        return row

    with ThreadPoolExecutor(2) as pool:
        dump(args.out / (args.mode + "-features.csv"), list(pool.map(extract, jobs)))


if __name__ == "__main__":
    main()
