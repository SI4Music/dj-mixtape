"""Measure chronology sensitivity separately from agreement with human structure ratings."""

import csv
import hashlib
import sys
from itertools import combinations
from pathlib import Path

import numpy as np
import soundfile as sf

# isort: split
from common import interval, write

# isort: split
from producer import recurrence as rec


def evaluate(features):
    rows = rec.trace(features, 16, 48)
    if not rows:
        raise ValueError("Need at least 32 seconds")
    return np.array([np.mean([r[k] for r in rows]) for k in ("ordered", "pooled")])


def run(folder, ratings):
    if (
        hashlib.sha256(Path(ratings).read_bytes()).hexdigest()
        != "4f7b20c4063cf2222016e8eecab66e06aafb59bbbb9c90a31265bc78148d8a74"
    ):
        raise ValueError("Use Same-Brief v1 ratings")
    with open(ratings) as f:
        labels = list(csv.DictReader(f))
    data = {}
    for key in sorted({r["sample_id"] for r in labels}):
        x, sr = sf.read(Path(folder) / (key + ".flac"), dtype="float32")
        assert x.ndim == 1 and sr == 12000
        # Whole 4-second units. Only internal blocks move. Do not synthesize audio cuts.
        n = len(x) // (sr * 4)
        feats = rec.fingerprints(x, sr, np.arange(n * 8 + 1) / 2)
        real = evaluate(feats)
        rng = np.random.default_rng(int(key[1:]))
        alternatives = []
        for j in range(16):
            seq = np.r_[0, rng.permutation(np.arange(1, n - 1)), n - 1]
            altered = feats.reshape(n, 8, -1)[seq].reshape(feats.shape)
            assert np.allclose(altered.mean(0), feats.mean(0))
            alternatives.append(evaluate(altered))
        data[key] = {
            "seconds": n * 4,
            "trace": real.tolist(),
            "vs_reorders": (0.5 + 0.5 * np.sign(real - np.stack(alternatives)))
            .mean(0)
            .tolist(),
        }
    result = {}
    for col in ["T", "O"]:
        lookup = {}
        for group in sorted({r["brief"] for r in labels}):
            workers = []
            for rater in ("R1", "R2", "R3"):
                rows = [
                    r for r in labels if r["brief"] == group and r["rater"] == rater
                ]
                votes = [
                    0.5
                    + 0.5
                    * np.sign(
                        (float(x[col]) - float(y[col]))
                        * (
                            np.array(data[x["sample_id"]]["trace"])
                            - data[y["sample_id"]]["trace"]
                        )
                    )
                    for x, y in combinations(rows, 2)
                    if x[col] != y[col]
                ]
                workers.append(np.mean(votes, 0))
            lookup[group] = np.mean(workers, 0).round(6).tolist()
        result[col] = {
            "groups": lookup,
            "mean": np.mean(list(lookup.values()), 0).round(6).tolist(),
        }
    return {
        "names": ["ordered", "pooled"],
        "shuffle": [
            interval(v) for v in np.array([r["vs_reorders"] for r in data.values()]).T
        ],
        "human_pairs": result,
        "songs": data,
    }


if __name__ == "__main__":
    write(sys.argv[3], run(sys.argv[1], sys.argv[2]))
