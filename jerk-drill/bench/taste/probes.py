"""Stress a learned music score with stationary EQ, gain, reversal and copied audio."""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.source import digest, load
from producer.taste import MODEL, contrasts, sample


def probe(src, centre, mode):
    with sf.SoundFile(src) as f:
        sr = f.samplerate
        f.seek(round((centre - 2.5) * sr))
        x = f.read(sr * 5, dtype="float32")
    effects = {"half": x * 0.5, "reverse": x[::-1]}
    periods = (1,) if mode == "discovery" else (0.5, 1.25, 2)
    cutoffs = (1400,) if mode == "discovery" else (1000, 2400, 3600)
    for t in periods:
        n = round(t * sr)
        start = (len(x) - n) // 2
        effects["loop_" + str(t)] = x[start : start + n][np.arange(len(x)) % n]
    for f in cutoffs:
        effects["lowpass_" + str(f)] = sosfilt(
            butter(4, f, fs=sr, output="sos"), x, axis=0
        )
    baseline = sample(x, sr)
    model = load(MODEL)
    return {k: contrasts(model, sample(z, sr), baseline) for k, z in effects.items()}


def run(src, entry, mode):
    if digest(src) != entry["sha256"]:
        raise ValueError("Check the print")
    return [
        {"centre": r["centre"], "probes": probe(src, r["centre"], mode)}
        for r in entry["windows"]
    ]


def summarize(rows):
    result = {}
    for r in rows:
        for k, v in r["probes"].items():
            rec = result.setdefault(
                k,
                {
                    "n": 0,
                    "higher_music": 0,
                    "higher_sound": 0,
                    "held": 0,
                    "survives": 0,
                },
            )
            rec["n"] += 1
            rec["higher_music"] += int(v["music"] > 0)
            rec["higher_sound"] += int(v["sound"] > 0)
            rec["held"] += int(bool(v["flags"]))
            rec["survives"] += int(v["music"] > 0 and not v["flags"])
    return result
