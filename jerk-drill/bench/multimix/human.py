"""Test fixed audio baselines on within-panel rankings from the recovered MED release."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import expit

from acoustic import ROOT, dump, read_med

FEATURES = [
    "mid_pct",
    "dyn_db",
    "crest_db",
    "low_db",
    "mud_db",
    "presence_db",
    "high_db",
]
FOLDS = 3
SEED = 1249


def person(identifier):
    return re.sub(r"_(?:\d{4}|unknown)$", "", identifier)


def fold(identifier):
    return int(hashlib.sha256(person(identifier).encode()).hexdigest(), 16) % FOLDS


def pairs(archive):
    stats = Counter()
    rows = []
    for s in archive["songs"]:
        panel = defaultdict(lambda: defaultdict(list))
        for m in s["mixes"]:
            for e in m["evaluations"]:
                stats["evaluations"] += 1
                if e["rating"] is None:
                    stats["missing"] += 1
                    continue
                ident = e["participant_id"]
                if person(ident).casefold() == m["mix_code"].casefold():
                    stats["possible_self"] += 1
                    continue
                panel[ident][m["mix_id"]].append(float(e["rating"]))
                stats["eligible_ratings"] += 1
        for ident, obs in panel.items():
            stats["repeated_rows"] += sum(len(x) - 1 for x in obs.values())
            for a, b in combinations(sorted(obs), 2):
                diff = float(np.mean(obs[a]) - np.mean(obs[b]))
                if abs(diff) < 1e-9:
                    stats["tied_pairs"] += 1
                    continue
                rows.append(
                    (
                        s["song_id"],
                        s["artist"] or "anon",
                        ident,
                        fold(ident),
                        a,
                        b,
                        diff,
                    )
                )
    return rows, dict(stats)


def weights(groups, panels, mask):
    # Recompute inside each training fold so test panel sizes never determine train weights.
    active = Counter((g, p) for g, p in zip(groups[mask], panels[mask]))
    counts = Counter(g for g, p in active)
    w = np.array(
        [1 / (active[g, p] * counts[g]) for g, p in zip(groups[mask], panels[mask])]
    )
    return w / np.sum(w)


def predict(x, y, train, test, w):
    scale = np.maximum(np.sqrt(w @ (x[train] ** 2)), 1e-6)
    signed = x[train] / scale * y[train, None]

    def objective(beta):
        z = signed @ beta
        return (
            w @ np.logaddexp(0, -z) + 0.05 * beta @ beta,
            0.1 * beta - signed.T @ (w * expit(-z)),
        )

    fit = minimize(objective, np.zeros(x.shape[1]), jac=True, method="L-BFGS-B")
    if not fit.success:
        raise RuntimeError(fit.message)
    return (x[test] / scale) @ fit.x


def run(archive, source, out):
    rows, stats = pairs(archive)
    song, artist, panel, flds, left, right, delta = map(np.asarray, zip(*rows))
    y = np.sign(delta)
    with source.open(encoding="utf-8") as f:
        features = {r["recording"]: r for r in csv.DictReader(f)}
    assert set(features) == {m["mix_id"] for s in archive["songs"] for m in s["mixes"]}
    xmap = {
        k: np.array([float(v[i]) for i in FEATURES + ["lufs_i"]])
        for k, v in features.items()
    }
    x = np.array([xmap[a] - xmap[b] for a, b in zip(left, right)])
    if not np.isfinite(x).all():
        raise ValueError("Nonfinite audio features")
    preds = {
        "identical": np.zeros_like(y),
        "louder": x[:, -1],
        "more_mid": x[:, 0],
        "more_dynamics": x[:, 1],
    }
    model = np.full(len(y), np.nan)
    checks = 0
    people = np.array([person(v) for v in panel])
    for group in sorted(set(artist)):
        for k in range(FOLDS):
            train = (artist != group) & (flds != k)
            test = (artist == group) & (flds == k)
            if not test.any():
                continue
            assert set(people[test]).isdisjoint(people[train]) and set(
                song[test]
            ).isdisjoint(song[train])
            model[test] = predict(
                x[:, :-1], y, train, test, weights(song, panel, train)
            )
            checks += 1
    assert np.isfinite(model).all()
    preds["linear"] = model
    # Exclude the same base ID in all years from the peer comparison.
    votes = Counter()
    counts = Counter()
    for a, b, u, t in zip(left, right, people, y):
        for key in ((a, b), (a, b, u)):
            votes[key] += int(t)
            counts[key] += 1
    preds["other_raters"] = np.array(
        [
            votes[a, b] - votes[a, b, u] if counts[a, b] > counts[a, b, u] else np.nan
            for a, b, u in zip(left, right, people)
        ]
    )

    def macro(mask, pred):
        ok = mask & np.isfinite(pred)
        if not ok.any():
            return None
        return float(weights(song, panel, ok) @ (0.5 + 0.5 * np.sign(pred[ok]) * y[ok]))

    by_song = []
    for sid in sorted(set(song)):
        mask = song == sid
        by_song.append(
            dict(
                song_id=sid,
                artist_group=artist[mask][0],
                panels=len(set(panel[mask])),
                pair_decisions=int(mask.sum()),
                unique_pairs=len(set(zip(left[mask], right[mask]))),
                **{name: round(macro(mask, v), 7) for name, v in preds.items()},
            )
        )
    dump(out / "med-song.csv", by_song)
    # Resample artist groups, retaining each group's song count, never resample individual pairs.
    rng = np.random.default_rng(SEED)
    groups = sorted(set(artist))
    samples = rng.integers(len(groups), size=(5000, len(groups)))
    g = np.array(
        [[row["artist_group"] == a for row in by_song] for a in groups], dtype=float
    )

    def interval(values):
        boot = (g @ values)[samples].sum(1) / g.sum(1)[samples].sum(1)
        return [round(float(i), 5) for i in np.percentile(boot, [2.5, 97.5])]

    results = {}
    for name, pred in preds.items():
        vals = np.array([r[name] for r in by_song])
        results[name] = {
            "accuracy": round(float(vals.mean()), 5),
            "artist_resample_95": interval(vals),
            "n": int(np.isfinite(pred).sum()),
            "songs_above_half": int((vals > 0.5).sum()),
        }
    diff = np.array([r["linear"] - r["louder"] for r in by_song])
    results["linear_minus_louder"] = {
        "difference": round(float(diff.mean()), 5),
        "artist_resample_95": interval(diff),
    }
    report = dict(
        source=archive["generated"],
        songs=len(by_song),
        mixes=len(features),
        artist_groups=len(groups),
        participant_ids=len(set(panel)),
        base_codes=len(set(people)),
        fold_checks=checks,
        **stats,
        non_tied_decisions=len(rows),
        unique_pairs=sum(v["unique_pairs"] for v in by_song),
        model_features=FEATURES,
        seed=SEED,
        results=results,
    )
    (out / "med.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("ratings", type=Path)
    ap.add_argument("--features", type=Path, default=ROOT / "data/med-features.csv")
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    run(read_med(args.ratings), args.features, args.out)
