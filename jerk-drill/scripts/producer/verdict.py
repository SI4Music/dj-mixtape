"""Pairwise comparisons of anonymous audio evidence. Estimates are never listener votes."""

from itertools import combinations

import numpy as np

# The five outputs of one shared encoder constitute one opinion.
WEIGHTS = {
    "balanced": (0.36, 0.34, 0.15, 0.15),
    "vocal": (0.27, 0.28, 0.35, 0.10),
    "movement": (0.27, 0.28, 0.10, 0.35),
}


def bounded(x):
    return float(np.clip(x, -1, 1))


def learned(delta):
    """Family-level contrasts shared by external controls and production."""
    enjoyment = bounded((0.8 * delta("CE") + 0.2 * delta("PQ")) / 0.24)
    musical = bounded(
        (
            0.4 * delta("Musicality")
            + 0.25 * delta("Naturalness")
            + 0.2 * delta("Coherence")
            + 0.15 * delta("Memorability")
        )
        / 0.20
    )
    return enjoyment, musical


def contrast(a, b, aim="balanced"):
    weights = WEIGHTS[aim]
    rows = []
    if len(a["windows"]) != 3 or len(b["windows"]) != 3:
        raise ValueError("Supply three co-timed passages")
    for x, y in zip(a["windows"], b["windows"]):
        if abs(x["centre"] - y["centre"]) > 1e-5:
            raise ValueError("Different excerpts")

        def delta(k, x=x, y=y):
            return x[k] - y[k]

        # Treat content enjoyment as one judge. Use fidelity as a small cross-check.
        enjoyment, musical = learned(delta)
        voice = (
            0
            if x["voice_db"] is None or y["voice_db"] is None
            else bounded(delta("voice_db") / 1.8)
        )

        # Moderate pulse contrast. A repeated two-bar contour only matters when very persistent.
        def movement(r):
            return -abs(r["pulse"] - 0.5) - 0.52 * max(0, r["repeat"] - 0.76)

        groove = bounded((movement(x) - movement(y)) / 0.2)
        value = float(np.dot(weights, [enjoyment, musical, voice, groove]))
        rows.append(
            {
                "time": x["centre"],
                "enjoyment": round(enjoyment, 5),
                "song": round(musical, 5),
                "voice": round(voice, 5),
                "movement": round(groove, 5),
                "net": round(value, 6),
            }
        )

    def mean(name):
        return round(float(np.mean([r[name] for r in rows])), 6)

    score = mean("net")
    direction = np.sign(score)
    support = sum(r["net"] * direction > 0.025 for r in rows)
    # A large win at one instant cannot compensate for two losses or opposite model evidence.
    robust = all((3 * score - r["net"]) * direction > 0 for r in rows)
    dissent = min(mean("enjoyment") * direction, mean("song") * direction) < -0.10
    stable = abs(score) >= 0.085 and support >= 2 and robust and not dissent
    reasons = []
    if abs(score) < 0.085:
        reasons.append("Small average difference")
    if support < 2:
        reasons.append("Fewer than two supporting excerpts")
    if not robust:
        reasons.append("Removing one excerpt can erase the lead")
    if dissent:
        reasons.append("A model family argues against this ordering")
    return {
        "reservations": reasons,
        "margin": score,
        "stable": bool(stable),
        "support": support,
        "opposing_model": bool(dissent),
        "leave_one_out": bool(robust),
        "passages": rows,
    }


def risk(row, base):
    issues = []
    if abs(row["lufs"] - base["lufs"]) > 0.201:
        issues.append("Match playback level before comparing")
    if row["peak"] > -1:
        issues.append("Restore peak headroom")
    if row["mono_loss_db"] > 3:
        issues.append("Large mono fold loss")
    if row["lead_gain"] < 0.08 or row["lead_gain"] < 0.60 * base["lead_gain"]:
        issues.append("Weak or displaced lead")
    if row["voice_floor_db"] < base["voice_floor_db"] - 1.5:
        issues.append("Voice exposure fell on vulnerable syllables")
    return issues


def decide(items, anchor, aim="balanced", local=False):
    if anchor not in items or len(items) < 2:
        raise ValueError("Include the previous take and at least one alternative")
    if aim not in WEIGHTS:
        raise ValueError("Choose a supported listening priority")
    base = items[anchor]
    flags = {k: risk(v, base) for k, v in items.items()}
    if flags[anchor]:
        raise ValueError("Restore a valid incumbent before judging")
    active = sorted(k for k, v in flags.items() if not v)
    votes = []
    totals = {k: 0.0 for k in active}
    wins = {k: 0 for k in active}
    for i, j in combinations(active, 2):
        result = contrast(items[i], items[j], aim)
        votes.append(dict(left=i, right=j, **result))
        totals[i] += result["margin"]
        totals[j] -= result["margin"]
        if result["stable"]:
            wins[i if result["margin"] > 0 else j] += 1
    ordered = sorted(
        active, key=lambda k: (-wins[k], -round(totals[k], 6), k != anchor, k)
    )
    candidate = ordered[0]
    supported = len(active) > 1 and wins[candidate] == len(active) - 1
    overlaps = not local and min(np.diff([x["centre"] for x in base["windows"]])) < 30
    if overlaps:
        supported = False
    decision = "hold"
    if supported:
        decision = "retain" if candidate == anchor else "switch"
    reasons = []
    if len(active) < 2:
        reasons.append("No eligible challenger")
    if overlaps:
        reasons.append("Overlapping song excerpts")
    if len(active) > 1 and wins[candidate] != len(active) - 1:
        reasons.append("No take clearly beats every eligible rival")
    return {
        "reasons": reasons,
        "status": decision,
        "selection": candidate if supported else anchor,
        "front_runner": candidate,
        "order": ordered,
        "vetoes": flags,
        "comparisons": votes,
        "aim": aim,
        "scope": "one passage with shifted boundaries"
        if local
        else "three song passages",
        "listener_votes": 0,
    }
