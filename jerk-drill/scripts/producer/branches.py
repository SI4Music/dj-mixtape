"""Retrieve two real continuations after a common opening. Use only previously heard notes."""

import math

from . import context
from .source import digest, load, save


def support(prefix, history):
    """All prior statements that matched this opening after a constant transposition."""
    if len(prefix) < 3:
        return []
    n = len(prefix)
    hits = []
    for index, r in enumerate(history):
        x = r["keys"]
        if len(x) <= n:
            continue
        shift = prefix[0] - x[0]
        if all(x[i] + shift == y for i, y in enumerate(prefix)):
            hits.append((index, x[n] + shift))
    return hits


def surroundings(previous, reference, component="both"):
    """Compare the last eight earlier pitches and their relative onsets, aligned to phrase starts."""
    aligned = list(zip(reversed(previous), reversed(reference)))
    if not aligned:
        return 0.0
    return sum(
        math.exp(
            -(abs(a - b) / 3 if component != "time" else 0)
            - (abs(t - u) / 8 if component != "pitch" else 0)
        )
        for (a, t), (b, u) in aligned
    ) / max(len(previous), len(reference))


def lead(history, key, tick, length=8):
    past = []
    for s in reversed(history):
        for x, t in zip(reversed(s["keys"]), reversed(s["ticks"]), strict=True):
            if t >= tick:
                raise ValueError("Require completed, sequential statements")
            past.append((x - key, t - tick))
            if len(past) == length:
                return past[::-1]
    return past[::-1]


def alternatives(prefix, opening_tick, history, length=8, component="both"):
    """Return diagnostic suggestions. Never use the upcoming note to select candidates."""
    hits = support(prefix, history)
    options = sorted({x for _, x in hits})
    if len(options) != 2:
        return None
    before = lead(history, prefix[0], opening_tick, length)
    evidence = []
    for i, x in hits:
        r = history[i]
        earlier = lead(history[:i], r["keys"][0], r["ticks"][0], length)
        evidence.append(
            {
                "index": i,
                "bar": r["bar"],
                "pitch": x,
                "similarity": round(surroundings(before, earlier, component), 6),
            }
        )
    top = max(x["similarity"] for x in evidence)
    favored = {x["pitch"] for x in evidence if x["similarity"] == top}
    recent = hits[-1][1]
    return {
        "options": options,
        "repeat": recent,
        "alternate": sum(options) - recent,
        "two_back": hits[-2][1],
        "lead_match": next(iter(favored)) if len(favored) == 1 and top > 0 else None,
        "earlier": evidence,
    }


def first(keys, tick, history):
    for n in range(3, min(len(keys), 17)):
        found = alternatives(keys[:n], tick, history)
        if found:
            return dict(prefix=n, **found)
    return None


def inspect(score):
    lines = context.encoded(score)
    report = []
    for r in lines:
        past = [x for x in lines if x["end"] <= r["start"]]
        trial = first(r["keys"], r["ticks"][0], past)
        if not trial:
            continue
        note = r["keys"][trial["prefix"]]
        trial["by_depth"] = {
            str(q): alternatives(r["keys"][: trial["prefix"]], r["ticks"][0], past, q)[
                "lead_match"
            ]
            for q in (1, 8, 32, 128)
        }
        trial["context_sensitive"] = len(set(trial["by_depth"].values())) > 1
        report.append(
            dict(
                statement=r["id"],
                start=r["start"],
                bar=r["bar"],
                **trial,
                written=note,
                unseen=note not in trial["options"],
            )
        )
    return {"statements": len(lines), "returns": report, "judgment": None}


def audit(brief, printed, out):
    if out.exists():
        raise FileExistsError("Use a new report path")
    score = load(printed / "composition.json")
    receipt = load(printed / "receipt.json")
    if (
        digest(brief) != score["brief"]
        or digest(printed / "composition.json") != receipt["score"]
        or digest(printed / "mix.flac") != receipt["levels"]["mix"]["sha256"]
    ):
        raise ValueError("Supply a matching composition print and brief")
    result = inspect(score)
    save(out, dict(score=receipt["score"], **result))
    return {
        "statements": result["statements"],
        "two_earlier_options": len(result["returns"]),
        "judgment": None,
    }
