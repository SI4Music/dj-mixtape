"""Compose a controlled cross of a learned response and the ending that follows it."""

from copy import deepcopy
from itertools import product

from . import performance, songwriting


def develop(chart, doc, plan):
    """Keep the first statement. Introduce alternatives only in named pluck gaps."""
    performance.validate(chart, doc)
    orders = plan["orders"]
    motif = chart["motif"]["notes"]
    bars = doc["bars"]
    gain = plan["gain"]
    cues = plan["cues"]
    target = plan["return"]
    if (
        not cues
        or len(cues) != len(plan["cue_slots"])
        or sorted(set(cues + [target])) != cues + [target]
        or target - cues[-1] < 12
    ):
        raise ValueError(
            "Give ascending cue bars and a return at least twelve bars later"
        )
    if (
        len(orders) != 2
        or not all(orders)
        or sorted(orders[0]) != sorted(orders[1])
        or any(not 0 <= i < len(motif) for o in orders for i in o)
        or motif[orders[0][-1]]["key"] == motif[orders[1][-1]]["key"]
    ):
        raise ValueError(
            "Use the same source indices in two orders with distinct endings"
        )

    def find(i):
        picks = [
            j
            for j, s in enumerate(chart["statements"])
            if s["bar"] == i and s.get("lane", "pluck") == "pluck"
        ]
        if len(picks) != 1:
            raise ValueError(
                "Choose exactly one existing pluck statement per specified bar"
            )
        return picks[0]

    ids = [find(i) for i in cues + [target]]
    call = chart["statements"][ids[-1]]["order"]
    if len(call) != len(plan["call_slots"]):
        raise ValueError("Keep the source call intact")
    versions = {}
    for setup, finish in product(range(2), repeat=2):
        score = deepcopy(chart)
        events = [e for e in score["events"] if e.get("statement") not in ids]
        for n, j in enumerate(ids):
            line = score["statements"][j]
            final = j == ids[-1]
            order = call + orders[finish] if final else orders[setup]
            slots = (
                plan["call_slots"] + plan["reply_slots"]
                if final
                else plan["cue_slots"][n]
            )
            if not slots or max(slots) + 1.55 > 16:
                raise ValueError("Keep the reply within the selected bar")
            line.update(
                order=order,
                slots=slots,
                gain=gain,
                gate=1.9,
                end=1.55,
                reason="Revisit the response after a delay"
                if final
                else "Establish the response in an earlier gap",
            )
            songwriting.statement(bars, motif, line, events, j)
        score["events"] = sorted(events, key=lambda e: e["time"])
        score["development"] = {
            "plan": plan,
            "cue_order": setup,
            "reply_order": finish,
            "statement_ids": ids,
        }
        performance.validate(score, doc)
        versions[f"cue{setup}-reply{finish}"] = score
    return versions
