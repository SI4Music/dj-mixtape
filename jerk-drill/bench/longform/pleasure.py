"""Predict two independent cohorts' *within-progression* ratings on an unseen progression."""

import csv
import sys
from collections import defaultdict

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.stats import rankdata

# isort: split
from common import interval, verify, write


def load(folder, target):
    rows = defaultdict(list)
    with verify(folder, f"data_{target}_2023.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if int(r["chordnumber"]) > 1:
                rows[int(r["song"]), int(r["chordnumber"])].append(r)
    keys = sorted(rows)
    ids = sorted(r["VPID"] for r in rows[keys[0]])
    for k in keys:
        rows[k].sort(key=lambda r: r["VPID"])
        assert [r["VPID"] for r in rows[k]] == ids
    ratings = np.array([[float(r["rating"]) for r in rows[k]] for k in keys])

    def feature(name):
        return np.array([np.mean([float(r[name]) for r in rows[k]]) for k in keys])

    return keys, ratings, feature


def rho(x, y):
    a, b = rankdata(x), rankdata(y)
    if not np.std(a) or not np.std(b):
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def features(keys, f):
    ic, h, pp = f("IC"), f("ENTROPY"), -f("Leman6")
    groups = np.array([k[0] for k in keys])
    pos = np.array([k[1] for k in keys])

    def lag(x, steps):
        # The first available chord carries no history. Pad later short histories with the first.
        return x[np.arange(len(x)) - np.minimum(pos - 2, steps)]

    sound = [pp, f("dissonance"), f("spectralcentroid"), f("spectralcomplexity")]
    joint = [ic, h, ic * h, ic**2, h**2]
    now = joint + sound
    past = [lag(v, j) for j in (1, 2, 3) for v in (ic, h, pp)]
    context = [pos, np.log(pos)]
    return groups, {
        name: np.column_stack(context + columns)
        for name, columns in {
            "position": [],
            "IC": [ic],
            "linear": [ic, h],
            "joint": joint,
            "sensory": sound,
            "combined": now,
            "history": now + past,
            "change": now
            + past
            + [
                np.maximum(lag(ic, 1) - ic, 0),
                lag(ic, 1) * ic,
                lag(h, 1) * ic,
                lag(ic, 1) * pp,
            ],
        }.items()
    }


def predict(X, y, test):
    # Center and scale training predictors only. No other responses in the held-out song are observed.
    train = X[~test]
    z = (X - train.mean(0)) / np.maximum(train.std(0), 1e-8)
    w = z[~test]
    return (
        z[test]
        @ np.linalg.solve(
            w.T @ w + 10 * np.eye(w.shape[1]), w.T @ (y[~test] - y[~test].mean())
        )
        + y[~test].mean()
    )


def run(folder):
    keys, P, f = load(folder, "pleasure")
    keys2, S, f2 = load(folder, "surprise")
    assert keys == keys2 and np.allclose(f("IC"), f2("IC1"), atol=0.001)
    groups, X = features(keys, f)
    songs = np.unique(groups)
    report = {"songs": len(songs), "chords": len(groups)}
    masks = [groups == i for i in songs]
    for i, m in zip(songs, masks):
        assert [p for k, p in keys if k == i] == list(range(2, 2 + m.sum()))
    for name, Y in [("surprise", S), ("pleasure", P)]:
        y = Y.mean(1)
        scores = {
            k: np.array([rho(y[m], predict(x, y, m)) for m in masks])
            for k, x in X.items()
        }
        pairs = [
            ("joint", "linear"),
            ("combined", "IC"),
            ("combined", "sensory"),
            ("history", "combined"),
            ("change", "history"),
        ]
        report[name] = {
            "listeners": Y.shape[1],
            "mean_spearman": {k: interval(v) for k, v in scores.items()},
            "paired_changes": {
                a + " minus " + b: interval(scores[a] - scores[b]) for a, b in pairs
            },
            "odd_even_listeners": interval(
                [rho(Y[m, ::2].mean(1), Y[m, 1::2].mean(1)) for m in masks]
            ),
            "by_song": {k: v.round(6).tolist() for k, v in scores.items()},
        }
    report["human_surprise_vs_pleasure"] = interval(
        [rho(P[m].mean(1), S[m].mean(1)) for m in masks]
    )
    # Ear A defines high/low surprise. Ear B independently rates pleasantness.
    # Compare how far the slider climbs with the absolute height it reaches.
    rows = []
    pairs = []
    for m in masks:
        u = S[m].mean(1)
        high = u > np.median(u)
        v = P[m].mean(1)
        drop = high[:-1] & ~high[1:]
        stable = ~high[:-1] & ~high[1:]
        if not (np.any(drop) and np.any(stable)):
            continue
        left = np.flatnonzero(drop)
        right = np.flatnonzero(stable)
        dist = np.abs(u[1:][left, None] - u[1:][right])
        # Match within song, with no reuse and a five percent slider caliper.
        i, j = linear_sum_assignment(np.where(dist <= 51.15, dist, 1e6))
        keep = dist[i, j] <= 51.15
        if keep.any():
            l = left[i[keep]]
            r = right[j[keep]]
            pairs.append(
                [
                    len(l),
                    (np.diff(v)[l] - np.diff(v)[r]).mean(),
                    (v[1:][l] - v[1:][r]).mean(),
                    (u[1:][l] - u[1:][r]).mean(),
                ]
            )
        rows.append(
            [
                int(drop.sum()),
                int(stable.sum()),
                np.diff(v)[drop].mean(),
                np.diff(v)[stable].mean(),
                v[1:][drop].mean() - v[1:][stable].mean(),
                u[1:][drop].mean() - u[1:][stable].mean(),
            ]
        )
    a, b, c, d, e, g = np.array(rows).T
    report["after_surprise"] = {
        "songs": len(rows),
        "high_low": int(a.sum()),
        "low_low": int(b.sum()),
        "rise_high_low": interval(c),
        "rise_low_low": interval(d),
        "difference_of_rises": interval(c - d),
        "endpoint_difference": interval(e),
        "remaining_surprise_difference": interval(g),
    }
    n, delta, level, balance = np.array(pairs).T
    report["matched"] = {
        "songs": len(pairs),
        "pairs": int(n.sum()),
        "difference_of_rises": interval(delta),
        "endpoint_difference": interval(level),
        "remaining_surprise_difference": interval(balance),
    }
    # Descriptive cross-classification, without selecting on ratings.
    h = f("ENTROPY")
    ic = f("IC")
    cells = {}
    for ent in [0, 1]:
        for unexpected in [0, 1]:
            subset = ((h > np.median(h)) == ent) & ((ic > np.median(ic)) == unexpected)
            d = {
                "chords": int(subset.sum()),
                "songs": sum(int(np.any(subset & m)) for m in masks),
            }
            for key, Y in [("surprise", S), ("pleasure", P)]:
                d[key] = interval(
                    [
                        (Y[m & subset].mean() - Y[m].mean())
                        for m in masks
                        if np.any(m & subset)
                    ]
                )
            cells[str(ent) + str(unexpected)] = d
    report["descriptive_cells"] = {
        "entropy_cut": float(np.median(h)),
        "bits_cut": float(np.median(ic)),
        **cells,
    }
    return report


if __name__ == "__main__":
    write(sys.argv[2], run(sys.argv[1]))
