"""Compare two aligned mix prints with one or more separately supplied release editions."""

import sys
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from producer.source import save
from reference import measure, motion


def compare_prints(before, candidate, references, out):
    if out.exists():
        raise FileExistsError(
            "Keep the prior comparison and choose another report path"
        )
    if not references:
        raise ValueError("Supply at least one edition of the same song")

    def clock(path):
        i = sf.info(path)
        return i.frames, i.samplerate

    if clock(before) != clock(candidate):
        raise ValueError("The two candidate mixes need the same timeline")

    def readout(path):
        return dict(**measure(path), **motion(path))

    versions = [readout(x) for x in [before, candidate, *references]]
    if len({r["sha256"] for r in versions}) != len(versions):
        raise ValueError("Duplicate file in the comparison")
    a, b, *pool = versions
    if abs(a["lufs_i"] - b["lufs_i"]) > 0.201:
        raise ValueError("Match both candidate prints within 0.2 LU")
    fields = [
        "low_db",
        "mud_db",
        "presence_db",
        "high_db",
        "mid_pct",
        "dyn_db",
        "crest_db",
        "bass_motion",
        "top_motion",
    ]
    gaps = {}
    for k in fields:
        population = [row[k] for row in pool]
        m = float(np.median(population))
        gaps[k] = {
            "minimum": min(population),
            "median": m,
            "maximum": max(population),
            "prior_gap": round(a[k] - m, 6),
            "new_gap": round(b[k] - m, 6),
            "error_change": round(abs(b[k] - m) - abs(a[k] - m), 6),
        }
    report = {
        "before": a,
        "candidate": b,
        "editions": pool,
        "comparison": gaps,
        "listener_status": "unrated",
        "scope": "Whole-record descriptors only. Confirm work identity, arrangement and phrasing separately. Negative error change indicates a smaller absolute distance to the edition median.",
    }
    save(out, report)
    return {
        "editions": len(pool),
        "error_change": {k: x["error_change"] for k, x in gaps.items()},
        "listener_status": "unrated",
    }
