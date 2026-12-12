"""Can a pair model choose one mix worth keeping? Evaluate on full menus."""

import csv
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np
from learn import FIELDS, ROOT, fit, stats

sys.path.insert(0, str(ROOT.parent / "multimix"))
from acoustic import read_med
from human import fold, pairs, person, weights
from producer.source import digest
from producer.verdict import learned

NEURAL = (
    "CE",
    "PQ",
    "CU",
    "PC",
    "Musicality",
    "Naturalness",
    "Coherence",
    "Memorability",
    "Clarity",
)
BOTH = NEURAL + FIELDS


def delta(a, b):
    return np.array([float(a[k]) - float(b[k]) for k in BOTH])


def prior(x):
    audible, song = learned(lambda k: x[BOTH.index(k)])
    return 0.36 * audible + 0.34 * song


def menu(ratings, items, functions):
    keys = sorted(ratings)
    contests = list(combinations(keys, 2))
    x = np.stack([delta(items[i], items[j]) for i, j in contests])
    diff = np.array([ratings[i] - ratings[j] for i, j in contests])
    decisive = abs(diff) > 1e-9
    if not decisive.any():
        return {}
    votes = np.sign(diff) * decisive
    matrix = np.zeros((len(keys), len(x)))
    for n, (a, b) in enumerate(contests):
        matrix[keys.index(a), n] = 1
        matrix[keys.index(b), n] = -1
    rank = 0.5 + 0.5 * (matrix @ votes) / (len(keys) - 1)
    levels = np.array([ratings[k] for k in keys])
    result = {}
    orders = {}
    for name, pred in functions.items():
        d = pred(x)
        score = matrix @ d
        orders[name] = np.argsort(-score, kind="stable")
        winners = np.flatnonzero(np.isclose(score, score.max(), atol=1e-9, rtol=0))
        acc = 0.5 + 0.5 * np.mean((np.sign(d) * votes)[decisive])
        result[name] = {
            "pair": acc,
            "value": rank[winners].mean(),
            "regret": levels.max() - levels[winners].mean(),
            "below": float(np.all(rank[winners] < 0.5)),
            "hit": (rank[winners] == rank.max()).mean(),
            "chosen": [keys[i] for i in winners],
        }
    winner = orders["previous"][0]
    # Only for menus without a model tie at the top. Retain the primary pick.
    if len(result["previous"]["chosen"]) == 1:
        peers = [i for i in range(len(keys)) if i != winner]
        for method in ("previous", "trained_mix", "musicality", "random"):
            backup = (
                [next(i for i in orders[method] if i != winner)]
                if method != "random"
                else peers
            )
            better = np.maximum(rank[winner], rank[backup])
            result[method]["shortlist"] = {
                "hit": float(np.mean(better == rank.max())),
                "value": float(better.mean()),
                "regret": float(
                    levels.max() - np.maximum(levels[winner], levels[backup]).mean()
                ),
                "rescued": float(np.mean((rank[winner] < 0.5) & (rank[backup] >= 0.5))),
                "alternate_better": float(np.mean(rank[backup] > rank[winner])),
            }
    return result


def shortlist(menus):
    return {
        m: {
            k: round(
                float(
                    np.mean(
                        [r[m]["shortlist"][k] for r in menus if "shortlist" in r[m]]
                    )
                ),
                7,
            )
            for k in ["hit", "value", "regret", "rescued", "alternate_better"]
        }
        for m in ("previous", "trained_mix", "musicality", "random")
    }


def aggregate(menus):
    return {
        m: {
            k: round(float(np.mean([r[m][k] for r in menus])), 7)
            for k in ["pair", "value", "regret", "below", "hit"]
        }
        for m in menus[0]
    }


def overview(by_work):
    groups = [r["artist"] for r in by_work]
    labels = list(by_work[0]["methods"])
    values = {
        m: {
            k: np.array([r["methods"][m][k] for r in by_work])
            for k in by_work[0]["methods"][m]
        }
        for m in labels
    }
    return {
        m: {
            **{k: stats(v, groups) for k, v in d.items()},
            **{k + "_change": stats(d[k] - values["previous"][k], groups) for k in d},
        }
        for m, d in values.items()
    }


def scorers(beta, music):
    return {
        "previous": lambda x: np.array([prior(z) for z in x]),
        "trained_mix": lambda x: x @ beta,
        "content": lambda x: x[:, 0],
        "musicality": lambda x: x[:, len(NEURAL) :] @ music,
        "random": lambda x: np.zeros(len(x)),
    }


def run(archive, measure, out):
    med = read_med(archive)
    rows, _ = pairs(med)
    song, artist, panel, folds, left, right, diff = map(np.asarray, zip(*rows))
    table = {}
    acoustic = json.loads(measure.read_text())
    for r in csv.DictReader((ROOT.parent / "listener/results/med-features.csv").open()):
        t = r["recording"]
        table[t] = {**r, **{k: np.mean([w[k] for w in acoustic[t]]) for k in FIELDS}}
    assert len(table) == len(acoustic) == 205
    labels = np.sign(diff)
    design = np.stack([delta(table[a], table[b]) for a, b in zip(left, right)])
    music = json.loads((out / "pair_model.json").read_text())["musicality"]["beta"]
    folds_fit = {}
    for art, k in sorted(set(zip(artist, folds))):
        train = (artist != art) & (folds != k)
        test = (artist == art) & (folds == k)
        assert set(map(person, panel[train])).isdisjoint(map(person, panel[test]))
        assert not set(song[train]) & set(song[test])
        beta, _, _ = fit(
            design[train], labels[train], weights(song, panel, train), ties=False
        )
        folds_fit[art, k] = beta
    by_work = []
    for work in med["songs"]:
        art = work["artist"] or "anon"
        people = defaultdict(lambda: defaultdict(list))
        for mix in work["mixes"]:
            for record in mix["evaluations"]:
                ident = record["participant_id"]
                if (
                    person(ident).casefold() == mix["mix_code"].casefold()
                    or record["rating"] is None
                ):
                    continue
                people[ident][mix["mix_id"]].append(record["rating"])
        menus = []
        for ident, r in people.items():
            if len(r) < 2:
                continue
            scores = {k: np.mean(v) for k, v in r.items()}
            fns = scorers(folds_fit[art, fold(ident)], music)
            res = menu(scores, table, fns)
            if res:
                menus.append(res)
        by_work.append(
            {
                "song": work["song_id"],
                "artist": art,
                "panels": len(menus),
                "methods": aggregate(menus),
                "two": shortlist(menus),
            }
        )
    report = {
        "folds": len(folds_fit),
        "panels": sum(r["panels"] for r in by_work),
        "pairs": len(rows),
        "methods": overview(by_work),
        "two": overview(
            [{"artist": w["artist"], "methods": w["two"]} for w in by_work]
        ),
        "works": by_work,
    }
    assert abs(report["methods"]["previous"]["pair"]["mean"] - 0.588) < 0.001
    beta, _, scale = fit(design, labels, weights(song, panel, labels != 0), ties=False)
    model = {
        "fields": BOTH,
        "beta": beta.tolist(),
        "scale": scale.tolist(),
        "domain": "Recovered MED, multitrack mixes",
    }
    (out / "mix_model.json").write_text(json.dumps(model, indent=2) + "\n")
    (out / "mixes.json").write_text(json.dumps(report, indent=2) + "\n")
    for m, r in report["methods"].items():
        print(
            m,
            {k: v["mean"] for k, v in r.items() if "change" not in k},
            r["value_change"],
        )


def same_brief(annotation, folder, out):
    if (
        digest(annotation)
        != "4f7b20c4063cf2222016e8eecab66e06aafb59bbbb9c90a31265bc78148d8a74"
    ):
        raise ValueError("Expected pinned Same-Brief scores")
    scores = list(csv.DictReader(annotation.open()))
    items = {}
    for k in {r["sample_id"] for r in scores}:
        z = json.loads((folder / (k + ".json")).read_text())
        assert z["id"] == k
        items[k] = {f: np.mean([w[f] for w in z["windows"]]) for f in BOTH}
    assert len(items) == 34 and len(scores) == 102
    beta = json.loads((out / "mix_model.json").read_text())["beta"]
    music = json.loads((out / "pair_model.json").read_text())["musicality"]["beta"]
    fns = scorers(beta, music)
    report = {}
    for test in ["all", "remove_lowest", "structure", "audio"]:
        by_work = []
        for name in sorted({r["brief"] for r in scores}):
            block = [r for r in scores if r["brief"] == name]
            overall = {
                k: np.mean([float(r["O"]) for r in block if r["sample_id"] == k])
                for k in {i["sample_id"] for i in block}
            }
            if test == "remove_lowest":
                block = [
                    r for r in block if overall[r["sample_id"]] > min(overall.values())
                ]
            axis = {"structure": "T", "audio": "A"}.get(test, "O")
            menus = []
            for p in sorted({r["rater"] for r in block}):
                result = menu(
                    {r["sample_id"]: float(r[axis]) for r in block if r["rater"] == p},
                    items,
                    fns,
                )
                if result:
                    menus.append(result)
            if menus:
                by_work.append(
                    {
                        "brief": name,
                        "panels": len(menus),
                        "methods": aggregate(menus),
                        "two": shortlist(menus),
                        "choice": {k: v["chosen"] for k, v in menus[0].items()},
                    }
                )
        report[test] = {
            "mean": aggregate([w["methods"] for w in by_work]),
            "two": {
                m: round(float(np.mean([w["two"][m]["hit"] for w in by_work])), 6)
                for m in by_work[0]["two"]
            },
            "works": by_work,
        }
    (out / "briefs.json").write_text(json.dumps(report, indent=2) + "\n")
    print(report["all"]["mean"])


if __name__ == "__main__":
    {"med": run, "brief": same_brief}[sys.argv[1]](*map(Path, sys.argv[2:]))
