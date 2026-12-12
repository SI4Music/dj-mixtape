"""One local counterproposal at a time. Preserve all notes outside the named phrase."""

import itertools
from copy import deepcopy

import numpy as np

from . import articulation, performance, pocket
from .source import save


def locate(chart, scan):
    choices = []
    protected = {
        e["bar"] for e in chart["events"] if e["lane"] == "sub" and "statement" in e
    }
    regions = scan["regions"]
    for r, s in itertools.pairwise(regions):
        a = r["bar"]
        if (
            a < 8
            or a + 8 > len(chart["form"]) - 2
            or protected.intersection(range(a, a + 8))
        ):
            continue
        form = chart["form"][a : a + 8]
        if any(x.get("cut") for x in form):
            continue
        if len({x["role"] for x in form}) != 1 or form[0]["role"] not in (
            "sustain",
            "space",
            "verse",
            "drive",
        ):
            continue
        similarity = (r["repeat"] + s["repeat"]) / 2
        if similarity < 0.67 or max(r["low_db"], s["low_db"]) < -17:
            continue
        choices.append(
            {
                "bar": a,
                "time": r["time"],
                "repeat": round(similarity, 4),
                "role": form[0]["role"],
            }
        )
    return max(choices, key=lambda r: (r["repeat"], -r["bar"]), default=None)


def rewrite(score, doc, site, action):
    a = site["bar"]
    z = a + 8
    if action not in ("push", "withdraw"):
        raise ValueError("Choose push or withdraw")
    if not 0 <= a < z <= len(doc["bars"]):
        raise ValueError("Phrase outside the song")
    if any(
        e["lane"] == "sub" and "statement" in e and a <= e["bar"] < z
        for e in score["events"]
    ):
        raise ValueError("Protect a written bass statement")
    result = deepcopy(score)
    bars = doc["bars"]
    if action == "push":
        # Enter with a different displacement, then accelerate or thin under dense lyrics.
        roles = ["verse"] * 4 + [
            "drive"
            if np.mean([v["voice"] for v in bars[a + 4 : z]]) < 0.55
            else "space"
        ] * 4
        direction = "drift" if score["direction"] == "lift" else "lift"
    else:
        roles = ["air"] * 2 + ["space"] * 4 + ["rise"] * 2
        direction = score["direction"]
    for i, role in enumerate(roles):
        result["form"][a + i] = {
            "role": role,
            "position": i if role == roles[0] else i - roles.index(role),
            "visit": 1,
        }
    result["form"][z - 1]["cut"] = 11.75
    written = pocket.rhythm(bars, result["form"], direction)
    temp = {"events": [e for e in written if a <= e["bar"] < z], "form": result["form"]}
    strength = score.get("performance", {}).get("strength", 0)
    temp = articulation.play(temp, bars, strength)
    temp = articulation.anchor(temp, bars, score.get("bass_anchor", 0))
    result["events"] = [
        e
        for e in result["events"]
        if not a <= e["bar"] < z or e["lane"] in ("strings", "pluck")
    ] + temp["events"]
    result["events"].sort(key=lambda e: e["time"])
    result["revision"] = {
        "action": action,
        "start": a,
        "stop": z,
        "direction": direction,
        "reason": "Test an alternative to a repeating low and upper rhythm under the same melodic parts",
    }
    performance.validate(result, doc)
    return result


def propose(doc, chart, scan, out):
    site = locate(chart, scan)
    if not site:
        return None
    out.mkdir(exist_ok=True, parents=True)
    for action in ("push", "withdraw"):
        p = out / (action + ".json")
        if p.exists():
            raise FileExistsError(p)
        save(p, rewrite(chart, doc, site, action))
    save(out / "focus.json", site)
    return site
