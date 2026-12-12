"""Compare blind-to-reference prints to distributional cues from same-work released editions."""

import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import rfft

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "multimix"))
from acoustic import dump, measure


def motion(p):
    # Use temporal controls in seconds because editions differ in tempo, key and structure.
    x, sr = sf.read(p, always_2d=True, dtype="float32")
    step = round(sr * 0.05)
    frames = x[: len(x) // step * step].reshape(-1, step, 2)
    spec = (
        np.abs(rfft(frames * np.hanning(step).astype("float32")[None, :, None], axis=1))
        ** 2
    )
    freqs = np.fft.rfftfreq(step, 1 / sr)

    def curve(low, high):
        return spec[:, (freqs >= low) & (freqs < high)].sum(
            axis=(1, 2), dtype="float64"
        )

    full = curve(35, 10000)
    a = curve(35, 120)
    b = curve(4000, 10000)

    # Two seconds per block. Difference between neighbours where both have audible backing.
    def blocks(v):
        return v[: len(v) // 40 * 40].reshape(-1, 40).mean(axis=1)

    def db(v):
        return 10 * np.log10(np.maximum(v, 1e-10))

    base = db(blocks(full))
    active = base > np.median(base) - 14
    mask = active[:-1] & active[1:]

    def change(v):
        relative = np.maximum(-50, db(blocks(v)) - base)
        return round(float(np.percentile(abs(np.diff(relative))[mask], 90)), 5)

    return {
        "bass_motion": change(a),
        "top_motion": change(b),
        "active_transitions": int(mask.sum()),
    }


def run(work, media, out):
    refs = list(csv.DictReader((ROOT.parent / "multimix/results/editions.csv").open()))
    songs = list(csv.DictReader((ROOT / "results/songs.csv").open()))
    comparisons = []
    sources = []
    attrs = [
        "low_db",
        "mud_db",
        "presence_db",
        "high_db",
        "mid_pct",
        "crest_db",
        "dyn_db",
        "bass_motion",
        "top_motion",
    ]
    for song in songs:
        case = song["case_id"]
        pool = [r for r in refs if r["case_id"] == case]
        if not pool:
            continue
        measured = []

        def add(name, meta, location, case=case, song=song):
            import hashlib

            if hashlib.sha256(location.read_bytes()).hexdigest() != meta["sha256"]:
                raise ValueError("Changed audio")
            row = dict(
                case_id=case,
                song=song["song"],
                edition=name,
                sha256=meta["sha256"],
                duration_s=meta["duration_s"],
                **{k: float(meta[k]) for k in attrs[:-2]},
                **motion(location),
            )
            sources.append(row)
            return row

        for ref in pool:
            measured.append(add(ref["edition"], ref, media / (ref["edition"] + ".mp3")))
        alt = {}
        for version in ["before", "mix", "authored"]:
            if version == "authored" and case != "db-6bbc63b179":
                continue
            p = (
                work / "authored/mix.flac"
                if version == "authored"
                else work / "prints" / case / (version + ".flac")
            )
            alt[version] = add(version, measure(p), p)
        for k in attrs:
            values = [r[k] for r in measured]
            median = float(np.median(values))
            a, b = alt["before"][k], alt["mix"][k]
            comparisons.append(
                {
                    "case_id": case,
                    "song": song["song"],
                    "versions": len(pool),
                    "feature": k,
                    "lo": min(values),
                    "median": round(median, 6),
                    "hi": max(values),
                    "before": a,
                    "revised": b,
                    "gap": round(b - median, 6),
                    "change_in_distance": round(abs(b - median) - abs(a - median), 6),
                    "authored": alt.get("authored", {}).get(k, ""),
                }
            )
        print(case, len(pool), flush=True)
    dump(out / "relative.csv", comparisons)
    dump(out / "references.csv", sources)
    for k in attrs:
        rows = [r for r in comparisons if r["feature"] == k]
        print(
            k,
            "signed gap",
            np.median([r["gap"] for r in rows]),
            "median absolute change",
            np.median([abs(r["before"] - r["revised"]) for r in rows]),
            "outside",
            sum(not r["lo"] <= r["revised"] <= r["hi"] for r in rows),
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for param in ["work", "media", "out"]:
        p.add_argument(param, type=Path)
    a = p.parse_args()
    run(a.work, a.media, a.out)
