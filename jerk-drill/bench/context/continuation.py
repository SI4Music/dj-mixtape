"""Compare pitch familiarity with choices on research prompts. No probe identity enters the scorer."""

import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.stats import spearmanr

# isort: split
from audience import ci, prediction
from sources import HERE, checked, write

sys.path.insert(0, str(HERE.parents[1] / "scripts"))
# isort: split
from producer.context import compare, echo, pitches


def features(path):
    y, sr = sf.read(path, dtype="float32")
    return pitches(y, sr), len(y) / sr


def scores(root, choices):
    catalog = {x[0]: x[2] for x in json.loads((HERE / "stimuli.json").read_text())}
    items = []
    for key, v in sorted(choices.items()):

        def get(suffix, key=key):
            n = "stim/" + key + suffix + ".mp3"
            return features(checked(root / n, catalog[n]))

        a, _ = get("")
        b, lb = get("_correct")
        c, lc = get("_incorrect")
        first, second = v["target_first"], v["target_second"]
        votes = np.array(first) + np.array(second)
        m = compare(a, b, c)
        m["duration"] = lb - lc
        m["ordered"] = echo(a, b) - echo(a, c)
        chunks = np.array_split(a, 7)
        altered = np.concatenate([chunks[i] for i in [0, 1, 3, 2, 5, 4, 6]])
        assert np.isclose(compare(altered, b, c)["all"], m["all"], atol=1e-8)
        m["shifted"] = echo(altered, b) - echo(altered, c)
        items.append(
            {
                "key": key,
                "condition": key.split("_")[1],
                "set": key.split("_")[0],
                "votes": votes.tolist(),
                "balanced": float(
                    np.mean([x[0] / sum(x) for x in (first, second) if sum(x)])
                ),
                "margins": m,
                "context": a,
                "left": b,
                "right": c,
            }
        )
    # Same continuation, with an unrelated prompt from the same set and scrambling condition.
    for r in items:
        pool = [
            other
            for other in items
            if other["condition"] == r["condition"]
            and other["set"] == r["set"]
            and other["key"] != r["key"]
        ]
        r["margins"]["wrong_prompt"] = float(
            np.mean(
                [
                    compare(other["context"], r["left"], r["right"])["all"]
                    for other in pool
                ]
            )
        )
    for r in items:
        for k in ("context", "left", "right"):
            del r[k]
    return items


def summarize(rows):
    v = np.array([x["votes"] for x in rows])
    prop = v[:, 0] / v.sum(1)
    out = {}
    scores = {}
    for key in rows[0]["margins"]:
        pred = np.array([r["margins"][key] for r in rows])
        votes = 0.5 + np.sign(pred) * (prop - 0.5)
        scores[key] = votes
        out[key] = {
            "nominal_target_rate": float(np.mean(0.5 + 0.5 * np.sign(pred))),
            "listener_agreement": ci(votes),
            "order_balanced": round(
                float(
                    np.mean(
                        0.5
                        + np.sign(pred)
                        * (np.array([r["balanced"] for r in rows]) - 0.5)
                    )
                ),
                5,
            ),
            "spearman": round(float(spearmanr(pred, prop).statistic), 5),
        }
    return {
        "items": len(rows),
        "decisions": int(v.sum()),
        "always_target": float(prop.mean()),
        "models": out,
        "all_minus_last": ci(scores["all"] - scores["last"]),
        "all_minus_wrong_prompt": ci(scores["all"] - scores["wrong_prompt"]),
        "order_delta": ci(scores["ordered"] - scores["shifted"]),
    }


def crossed(rows, trials):
    """Resample participants and prompts independently inside each fixed stimulus set."""
    rng = np.random.default_rng(120912)
    terms = ["last", "all", "wrong_prompt", "ordered", "shifted"]
    total = np.zeros((5000, len(terms)))
    for group in "234":
        subset = [r for r in rows if r["set"] == group]
        index = {r["key"]: i for i, r in enumerate(subset)}
        votes = [r for r in trials if r["item"] in index]
        people = {x: i for i, x in enumerate(sorted({v["listener"] for v in votes}))}
        matrix = np.zeros((len(people), len(subset)))
        for v in votes:
            a = people[v["listener"]]
            b = index[v["item"]]
            assert not matrix[a, b]
            matrix[a, b] = 1 if v["assigned"] else -1
        listeners = rng.multinomial(
            len(people), np.ones(len(people)) / len(people), size=5000
        )
        items = rng.multinomial(
            len(subset), np.ones(len(subset)) / len(subset), size=5000
        )
        den = listeners @ abs(matrix)
        if den.min() <= 0:
            raise ValueError("A prompt has no votes")
        centered = (listeners @ matrix) / den
        signs = np.sign([[r["margins"][k] for k in terms] for r in subset])
        total += 0.5 * len(subset) + 0.5 * (items * centered) @ signs
    a, b, c, d, e = (total / len(rows)).T
    return {
        k: np.quantile(v, [0.025, 0.975]).round(5).tolist()
        for k, v in [
            ("all", b),
            ("all_minus_last", b - a),
            ("all_minus_wrong_prompt", b - c),
            ("order_delta", d - e),
        ]
    }


def run(root, choices):
    items = scores(root, choices)
    sub = [r for r in items if r["condition"] != "1B"]
    _, observed, trials = prediction(root, include_trials=True)
    assert observed == choices
    return {
        "crossed_intervals": crossed(sub, trials),
        "intact": summarize([r for r in items if r["condition"] == "8B"]),
        "two": summarize([r for r in items if r["condition"] == "2B"]),
        "null": summarize([r for r in items if r["condition"] == "1B"]),
        "primary": summarize(sub),
        "sets": {s: summarize([r for r in sub if r["set"] == s]) for s in "234"},
        "items": items,
    }


if __name__ == "__main__":
    write(
        Path(sys.argv[2]),
        run(Path(sys.argv[1]), json.loads((HERE / "results/choices.json").read_text())),
    )
