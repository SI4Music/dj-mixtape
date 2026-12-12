"""Compare untrained decision rules against existing listening sessions, one work or worker at a time."""

import argparse
import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "multimix"))
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from acoustic import dump, read_med
from human import pairs, weights
from producer.source import digest
from producer.verdict import learned

FIELDS = ["CE", "PQ", "PC", "CU"]


def aggregate(values, groups):
    groups = np.array(groups)
    unit = np.array([groups == k for k in sorted(set(groups))], float)
    counts = unit.sum(1)
    draw = np.random.default_rng(336).integers(len(unit), size=(5000, len(unit)))
    a = np.array(values)
    replicates = (unit @ a)[draw].sum(1) / counts[draw].sum(1)
    return {
        "accuracy": round(float(a.mean()), 5),
        "interval": np.percentile(replicates, [2.5, 97.5]).round(5).tolist(),
    }


def med(archive, features, out):
    raw = read_med(archive)
    observations, _ = pairs(raw)
    song, artist, panel, _, a, b, diff = map(np.asarray, zip(*observations))
    answers = np.sign(diff)
    table = {r["recording"]: r for r in csv.DictReader(features.open())}
    assert len(table) == 205 and set(a) | set(b) <= set(table)
    votes = {
        k: np.sign([float(table[i][k]) - float(table[j][k]) for i, j in zip(a, b)])
        for k in FIELDS
    }
    # Apply the two learned components without vocal stems or a beat grid.
    from functools import lru_cache

    @lru_cache(None)
    def compare(i, j):
        e, m = learned(lambda k: float(table[i][k]) - float(table[j][k]))
        return e, m, 0.36 * e + 0.34 * m

    ev = np.array([compare(i, j) for i, j in zip(a, b)])
    for i, axis in enumerate(("meta", "laion", "joint")):
        votes[axis] = np.sign(ev[:, i])
    # One center only. Keep the actual song selector's leave-one-out check out of this task.
    keep = (np.abs(ev[:, 2]) >= 0.085) & (
        np.min(ev[:, :2] * votes["joint"][:, None], axis=1) >= -0.10
    )
    scores = []
    for name in sorted(set(song)):
        mask = song == name
        w = weights(song, panel, mask)
        kept = mask & keep
        selective = (
            round(
                float(
                    weights(song, panel, kept)
                    @ (0.5 + 0.5 * answers[kept] * votes["joint"][kept])
                ),
                7,
            )
            if kept.any()
            else None
        )
        scores.append(
            dict(
                song=name,
                artist=artist[mask][0],
                n=mask.sum(),
                kept=int(kept.sum()),
                coverage=round(float(w @ keep[mask]), 7),
                selective=selective,
                **{
                    k: round(float(w @ (0.5 + 0.5 * answers[mask] * v[mask])), 7)
                    for k, v in votes.items()
                },
            )
        )
    dump(out / "med-songs.csv", scores)
    covered = [s for s in scores if s["selective"] is not None]
    subset = dict(
        n=int(keep.sum()),
        songs=len(covered),
        coverage=round(float(np.mean([s["coverage"] for s in scores])), 5),
        **aggregate([s["selective"] for s in covered], [s["artist"] for s in covered]),
    )
    return dict(
        selective=subset,
        n=len(observations),
        songs=len(scores),
        artists=len(set(artist)),
        **{
            k: aggregate([s[k] for s in scores], [s["artist"] for s in scores])
            for k in votes
        },
    )


def prefs(ratings, features, out):
    if (
        digest(ratings)
        != "2c55d7240a5fd7c66de0f04912b044061d19db3fd32600fb8581d47835883a4c"
    ):
        raise ValueError("Use the pinned MusicPrefs human_preference.csv")
    table = {r["name"]: r for r in csv.DictReader(features.open())}
    rows = []
    for obs in csv.DictReader(ratings.open()):
        if not {obs["audio_a"], obs["audio_b"]} <= set(table):
            continue
        l, r = [table[obs[k]] for k in ("audio_a", "audio_b")]
        assert (
            l["prompt_hash"]
            == r["prompt_hash"]
            == hashlib.sha256(obs["prompt"].encode()).hexdigest()
        )
        assert l["system"] == obs["system_a"] and r["system"] == obs["system_b"]
        rows.append(
            dict(
                worker=obs["worker_id"],
                **{k: round(float(l[k]) - float(r[k]), 6) for k in FIELDS},
                **{
                    k: {"a_wins": 1, "b_wins": -1, "tie": 0}[obs[k]]
                    for k in ("musicality", "fidelity")
                },
            )
        )
    assert len(rows) == 208 and len(table) == 420
    report = {"matched": len(rows), "audio": len(table)}
    for t in ("musicality", "fidelity", "opposed"):
        sample = [
            s
            for s in rows
            if (s[t] if t != "opposed" else s["musicality"] * s["fidelity"] == -1)
        ]
        target = "musicality" if t == "opposed" else t
        y = np.array([s[target] for s in sample])
        group = [s["worker"] for s in sample]
        report[t] = dict(
            n=len(y),
            workers=len(set(group)),
            **{
                k: aggregate(0.5 + 0.5 * y * np.sign([s[k] for s in sample]), group)
                for k in FIELDS
            },
        )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["med", "prefs"])
    parser.add_argument("annotations", type=Path)
    parser.add_argument("output", type=Path)
    a = parser.parse_args()
    f = med if a.mode == "med" else prefs
    d = f(a.annotations, a.output / (a.mode + "-features.csv"), a.output)
    (a.output / (a.mode + "-results.json")).write_text(json.dumps(d, indent=2) + "\n")
    print(d)
