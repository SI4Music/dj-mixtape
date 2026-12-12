"""Two genuine earlier options. The labels used for phrase boundaries are never fed to the predictor."""

import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

# isort: split
from audience import ci
from sources import HERE, write

sys.path.insert(0, str(HERE.parent / "longform"))
# isort: split
from common import verify
from recall import songs, train

# isort: split
from producer import branches, memory


def predictions(song, prior):
    sid, meter, notes, times, analyses = song
    for view, text in enumerate(analyses, 1):
        start = 0
        history = []
        for label, size in re.findall(r"([a-zA-Z])(\d+)", text):
            pos = start
            start += int(size)
            i, j = np.searchsorted(times, [pos * meter, start * meter])
            keys = notes[i:j].tolist()
            if not keys:
                continue
            r = {"bar": pos, "keys": keys, "ticks": times[i:j].tolist()}
            trial = branches.first(keys, r["ticks"][0], history)
            if trial:
                n = trial["prefix"]
                prefix = keys[:n]
                options = trial["options"]
                ref = trial["earlier"]

                def choose(scores, options=options):
                    if abs(scores[0] - scores[1]) < 1e-10:
                        return None
                    return options[int(scores[0] < scores[1])]

                def estimate(history, prefix=prefix, options=options, choose=choose):
                    probs = memory.predict(prefix, [x["keys"] for x in history], prior)
                    return choose(
                        [probs[min(24, max(0, k - prefix[-1] + 12))] for k in options]
                    )

                previous = pos - ref[-1]["bar"]
                span = pos - ref[0]["bar"]
                votes = {
                    k: trial[k]
                    for k in ["repeat", "alternate", "two_back", "lead_match"]
                }
                votes["majority"] = choose(
                    [sum(x["pitch"] == k for x in ref) for k in options]
                )
                for w, kind in [
                    (1, "both"),
                    (32, "both"),
                    (128, "both"),
                    (8, "time"),
                    (8, "pitch"),
                ]:
                    votes[kind + str(w)] = branches.alternatives(
                        prefix, r["ticks"][0], history, w, kind
                    )["lead_match"]
                votes["prior"] = estimate([])
                votes["recent"] = estimate([x for x in history if x["bar"] >= pos - 8])
                votes["all"] = estimate(history)
                real = keys[n]
                if real in options:
                    yield {
                        "view": view,
                        "song": sid,
                        "previous": previous,
                        "span": span,
                        "count": len(ref),
                        "tied": trial["lead_match"] is None,
                        "scores": {
                            k: 0.5 if v is None else float(v == real)
                            for k, v in votes.items()
                        },
                        "disagree": votes["lead_match"] is not None
                        and votes["alternate"] != votes["lead_match"],
                    }
                else:
                    yield {"view": view, "song": sid, "other": True}
            history.append(r)


def summary(rows):
    if not rows:
        return None
    by = defaultdict(list)
    for r in rows:
        by[r["song"]].append(r)
    if len(by) < 2:
        return {"songs": len(by), "questions": len(rows)}
    scores = {
        k: np.array([np.mean([r["scores"][k] for r in rs]) for rs in by.values()])
        for k in rows[0]["scores"]
    }
    return {
        "songs": len(by),
        "questions": len(rows),
        "median_max_lag": float(np.median([r["span"] for r in rows])),
        "median_nearest_lag": float(np.median([r["previous"] for r in rows])),
        "accuracy": {k: ci(x) for k, x in scores.items()},
        "lead_minus_alternate": ci(scores["lead_match"] - scores["alternate"]),
        "eight_minus_one": ci(scores["lead_match"] - scores["both1"]),
        "long_minus_eight": ci(scores["both32"] - scores["lead_match"]),
        "old_minus_eight": ci(scores["both128"] - scores["lead_match"]),
        "lead_minus_all": ci(scores["lead_match"] - scores["all"]),
        "all_minus_recent": ci(scores["all"] - scores["recent"]),
    }


def run(root):
    data = list(songs(verify(root, "pop.zip")))
    counts = train(data[:600])
    questions = [r for s in data[600:] for r in predictions(s, counts)]
    result = {}
    for view in (1, 2):
        all_rows = [r for r in questions if r["view"] == view]
        rows = [r for r in all_rows if not r.get("other")]
        result[str(view)] = {
            "unseen": len(all_rows) - len(rows),
            "available": len(all_rows),
            "all": summary(rows),
            "distant": summary([r for r in rows if r["span"] >= 16]),
            "only_distant": summary([r for r in rows if r["previous"] >= 16]),
            "tied_eight": summary([r for r in rows if r["tied"]]),
            "several": summary([r for r in rows if r["count"] >= 3]),
            "disagree": summary([r for r in rows if r["disagree"]]),
        }
    return result


if __name__ == "__main__":
    write(Path(sys.argv[2]), run(Path(sys.argv[1])))
