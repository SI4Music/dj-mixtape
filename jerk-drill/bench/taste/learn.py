"""Two separate Davidson models, matched-pair validation and diagnostics."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.musicality import FIELDS, PITCH, RHYTHM
from producer.source import digest

LABELS = "2c55d7240a5fd7c66de0f04912b044061d19db3fd32600fb8581d47835883a4c"


def fit(x, y, weights=None, ties=True):
    # Coefficients on signed differences. No side intercept. Logits A / tie / B.
    x, y = np.asarray(x, float), np.asarray(y)
    if (
        not np.isfinite(x).all()
        or not set(y) <= {-1, 0, 1}
        or (not ties and (y == 0).any())
    ):
        raise ValueError("Check pair features and labels")
    w = np.ones(len(x)) if weights is None else np.array(weights, float)
    w = w / w.sum()
    scale = np.maximum(np.sqrt(w @ (x * x)), 1e-6)
    z = x / scale
    target = np.eye(3)[1 - y.astype(int)]

    def objective(theta):
        a = (z @ theta[:-1]) * 0.5
        logits = np.column_stack([a, np.full_like(a, theta[-1] if ties else -60), -a])
        probs = softmax(logits, axis=1)
        grad = w[:, None] * (probs - target)
        jac = np.r_[
            z.T @ (grad[:, 0] - grad[:, 2]) / 2, grad[:, 1].sum() if ties else 0.0
        ]
        penalty = np.r_[0.10 * theta[:-1], 0.0]
        nll = -w @ (target * np.log(probs + 1e-100)).sum(1)
        return nll + 0.5 * penalty @ theta, jac + penalty

    res = minimize(objective, np.zeros(x.shape[1] + 1), jac=True, method="L-BFGS-B")
    if not res.success:
        raise RuntimeError(res.message)
    return res.x[:-1] / scale, res.x[-1], scale


def davidson(d, theta):
    return softmax(np.column_stack([d / 2, np.full_like(d, theta), -d / 2]), axis=1)


def stats(correct, groups):
    # Resample a block with all its observations. Keep the same draws for paired comparisons.
    ids, inverse = np.unique(groups, return_inverse=True)
    count = np.bincount(inverse)
    score = np.bincount(inverse, weights=correct)
    idx = np.random.default_rng(484).integers(0, len(ids), (4000, len(ids)))
    boots = score[idx].sum(1) / count[idx].sum(1)
    return {
        "mean": round(float(np.mean(correct)), 6),
        "blocks": len(ids),
        "interval": np.quantile(boots, [0.025, 0.975]).round(6).tolist(),
    }


def summary(pred, y, mask, groups):
    decision = mask & (y != 0)
    if not decision.any():
        return {"n": 0}
    ok = 0.5 + 0.5 * y[decision] * np.sign(pred[decision])
    return dict(n=int(decision.sum()), **stats(ok, groups[decision]))


def inputs(folder, ratings):
    if digest(ratings) != LABELS:
        raise ValueError("Expected pinned MusicPrefs ratings")
    rows = list(csv.DictReader(ratings.open()))
    raw = [
        r for i in range(12) for r in csv.DictReader((folder / f"shard{i}.csv").open())
    ]
    tab = {r["name"]: r for r in raw}
    assert len(tab) == len(raw) == 5040 and len(rows) == 2515
    used = set()
    for row in rows:
        for side in "ab":
            name = row["audio_" + side]
            assert name not in used
            used.add(name)
            rec = tab[name]
            assert rec["system"] == row["system_" + side]
            assert (
                rec["prompt_hash"] == hashlib.sha256(row["prompt"].encode()).hexdigest()
            )

    def get(side):
        return np.array(
            [[float(tab[r["audio_" + side]][k]) for k in FIELDS] for r in rows]
        )

    codes = {"tie": 0, "a_wins": 1, "b_wins": -1}
    y = np.array([[codes[r[t]] for r in rows] for t in ("musicality", "fidelity")])
    return rows, tab, get("a") - get("b"), y


def cv(rows, x, y, strict=False):
    worker = np.array([int(i["worker_id"]) for i in rows])
    prompt = np.array(
        [int(hashlib.sha256(i["prompt"].encode()).hexdigest(), 16) % 5 for i in rows]
    )
    systems = np.array([[r["system_a"], r["system_b"]] for r in rows])
    partitions = defaultdict(list)
    for k in range(len(x)):
        key = (worker[k], prompt[k])
        if strict:
            key = (*key, *sorted(systems[k]))
        partitions[key].append(k)
    pred = np.full((3, len(x)), np.nan)
    full = np.full((2, len(x), 3), np.nan)
    null = full.copy()
    size = []
    for (w, p, *exclude), test in partitions.items():
        train = (worker != w) & (prompt != p)
        if strict:
            train &= ~np.isin(systems, exclude).any(1)
            assert not set(systems[train].flatten()) & set(systems[test].flatten())
        assert not train[test].any() and not set(worker[train]) & set(worker[test])
        assert not set(prompt[train]) & set(prompt[test])
        size.append(int(train.sum()))
        for axis in range(3):
            data = x[:, : len(RHYTHM + PITCH)] if axis == 2 else x
            target = y[axis if axis < 2 else 0]
            beta, theta, _ = fit(data[train], target[train])
            pred[axis, test] = data[test] @ beta
            if axis == 2:
                continue
            full[axis, test] = davidson(pred[axis, test], theta)
            tie = np.mean(target[train] == 0)
            null[axis, test] = [(1 - tie) / 2, tie, (1 - tie) / 2]
    assert np.isfinite(pred).all()
    return (
        pred,
        full,
        null,
        {"folds": len(size), "min_train": min(size), "max_train": max(size)},
    )


def analyze(rows, x, y, strict):
    m, f = y
    ids = np.arange(len(m))
    workers = np.array([r["worker_id"] for r in rows])
    prompts = np.array([r["prompt"] for r in rows])
    pred, probs, prior, result = cv(rows, x, y, strict)
    for j, label in enumerate(("music", "fidelity")):

        def nll(a, j=j):
            return round(float(-np.log(a[j, ids, 1 - y[j]]).mean()), 6)

        binary = y[j] != 0
        expected = probs[j, :, 0] / (probs[j, :, 0] + probs[j, :, 2])
        result[label] = {
            "log_loss": nll(probs),
            "prior_loss": nll(prior),
            "ties": int((~binary).sum()),
            "predicted_ties": round(float(probs[j, :, 1].mean()), 5),
            "brier": round(
                float(np.mean((expected[binary] - (y[j, binary] == 1)) ** 2)), 6
            ),
            "choice": summary(pred[j], y[j], binary, prompts),
        }
    result["tests"] = {}
    for name, mask in [
        ("all", np.ones(len(m), bool)),
        ("agreed", m * f == 1),
        ("opposed", m * f == -1),
        ("fidelity_tie", f == 0),
    ]:
        result["tests"][name] = {
            k: summary(z, m, mask, prompts)
            for k, z in zip(
                ("music", "sound", "rhythm_pitch", "difference"),
                (*pred, pred[0] - pred[1]),
            )
        }
        result["tests"][name]["worker_resample"] = summary(pred[0], m, mask, workers)
    result["coverage"] = []
    for cut in (0.0, 0.2, 0.4, 0.6, 0.8):
        call = np.abs(pred[0]) >= cut
        result["coverage"].append(
            {
                "cut": cut,
                "called": int(call.sum()),
                "ties": int(((m == 0) & call).sum()),
                "agreement": summary(pred[0], m, call, prompts),
            }
        )
    return result, pred


def run(folder, ratings, out):
    rows, tab, x, y = inputs(folder, ratings)
    report = {
        "n": len(x),
        "clips": len(tab),
        "workers": len({i["worker_id"] for i in rows}),
        "prompts": len({i["prompt"] for i in rows}),
        "unused": len(tab) - len(rows) * 2,
    }
    scores = []
    for name in ("worker_prompt", "unseen_systems"):
        report[name], pred = analyze(rows, x, y, name == "unseen_systems")
        scores.extend(pred[:2])
        print(
            name,
            report[name]["music"],
            report[name]["tests"]["opposed"]["music"],
            flush=True,
        )
    ref = {
        r["name"]: r
        for r in csv.DictReader(
            (ROOT.parent / "listener/results/prefs-features.csv").open()
        )
    }
    common = np.array([all(r["audio_" + k] in ref for k in "ab") for r in rows])
    ce = np.array(
        [
            float(ref[i["audio_a"]]["CE"]) - float(ref[i["audio_b"]]["CE"])
            if use
            else 0
            for i, use in zip(rows, common)
        ]
    )
    prom = np.array([i["prompt"] for i in rows])
    report["first_shard"] = {
        k: summary(r, y[0], common, prom)
        for k, r in zip(
            ("previous_ce", "our_crossfit", "strict_crossfit"),
            (ce, scores[0], scores[2]),
        )
    }
    model = {
        "fields": FIELDS,
        "domain": "MusicPrefs instrumental excerpts, centered five seconds",
    }
    for t, value in zip(("musicality", "fidelity"), y):
        beta, theta, scale = fit(x, value)
        model[t] = {"beta": beta.tolist(), "log_tie": theta, "scale": scale.tolist()}
    (out / "pair_model.json").write_text(json.dumps(model, indent=2) + "\n")
    (out / "musicprefs.json").write_text(json.dumps(report, indent=2) + "\n")
    with (out / "oof.csv").open("w") as fp:
        wr = csv.writer(fp)
        wr.writerow(["id", "music", "sound", "unseen_music", "unseen_sound"])
        for row, vals in zip(rows, np.array(scores).T):
            wr.writerow([row["audio_a"].split("_")[0], *vals.round(7)])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
