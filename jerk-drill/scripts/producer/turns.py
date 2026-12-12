"""Compose a recurring answer and two distinct approaches to the same hook entries."""

from copy import deepcopy
from itertools import combinations

import numpy as np

from . import direction, performance, songwriting
from .source import digest, load, read, save

KINDS = ("lift", "suspension")
EMPHASIS = ("call", "answer", "crest")
RHYTHM = ("snare", "hat", "clap", "kick", "sub")


def sites(doc, chart):
    """Prefer separated returns already present in the score. Never relocate a lyric."""
    bars = doc["bars"]
    form = chart["form"]
    events = chart["events"]
    starts = [
        i
        for i in range(10, len(form) - 6)
        if form[i]["role"] in EMPHASIS and form[i - 1]["role"] not in EMPHASIS
    ]

    def suitable(i):
        core = [e for e in events if i <= e["bar"] < i + 2]
        return (
            bars[i]["start"] >= 16
            and bars[-1]["end"] - bars[i]["start"] >= 17
            and all(any(e["lane"] == k for e in core) for k in ("kick", "sub"))
            and not any(
                e["lane"] == "sub" and "statement" in e and i - 4 <= e["bar"] < i + 4
                for e in events
            )
        )

    def choose(pool):
        options = []
        for a, m, z in combinations(sorted({i for i in pool if suitable(i)}), 3):
            x, y, t = [bars[i]["start"] for i in (a, m, z)]
            if min(y - x, t - y) < 31 or min(m - a, z - m) < 12:
                continue
            # Cover the performance. Reward an active rather than a silent run-up.
            before = sum(
                any(e["bar"] == b and e["lane"] == "kick" for e in events)
                for j in (a, m, z)
                for b in range(j - 3, j)
            )
            value = t - x - 0.38 * abs(t + x - 2 * y) + 3 * before
            options.append((value, [a, m, z]))
        return max(options, default=(0, None))[1]

    return choose(starts) or choose(
        starts + [i for i in doc["returns"] if 10 <= i < len(form) - 6]
    )


def protected(session, fx_score, chart):
    answer = load(session / "answer.json")
    vocal, taken = direction.register(
        read(session / "lead.wav", True),
        answer["events"],
        load(fx_score) if fx_score else None,
    )
    for e in chart["events"]:
        if e["lane"] in ("strings", "pluck") or "statement" in e:
            taken[
                max(0, int(100 * (e["time"] - 0.1))) : int(
                    100 * (e["time"] + e["duration"] + 0.14)
                )
            ] = True
    return vocal, taken


def add_reply(doc, chart, j, visit, kind, vocal, taken):
    """Quote the vocal in a gap. Compress or invert the order on a later visit."""
    motif = (chart.get("motif") or {}).get("notes", [])
    if len(motif) < 3:
        return None
    bars = doc["bars"]
    if kind == "lift":
        order, offsets = (
            ([0, 1], [0, 3]),
            ([0, 1, 2], [0, 2.5, 4]),
            ([0, 1, 2, 0], [0, 2.5, 4, 6]),
        )[visit]
    else:
        order, offsets = (
            ([0, 1], [0, 3]),
            ([2, 1, 0], [0, 2, 5]),
            ([2, 1, 0, 0], [0, 2, 5, 6.5]),
        )[visit]
    choices = []
    for i in (j + 1, j + 2, j + 3, j - 1, j - 2, j - 3):
        b = bars[i]
        if b.get("root") is None or b.get("third") not in (3, 4):
            continue
        triad = {(b["root"] + q) % 12 for q in (0, b["third"], 7)}
        for pos in np.arange(0.5, 15 - offsets[-1] - 1, 1.0):
            slots = [float(pos + k) for k in offsets]
            left = int(100 * songwriting.at(bars, i, pos))
            right = int(100 * songwriting.at(bars, i, slots[-1] + 1.9))
            if right > len(vocal) or taken[left:right].any():
                continue
            occupancy = float(vocal[left:right].mean())
            if occupancy > 0.36:
                continue
            for shift in (0, -1, 1, -2, 2):
                notes = [(motif[q]["key"] + shift) % 12 for q in order]
                if notes[-1] not in triad:
                    continue
                foreign = sum(p not in triad for p in notes)
                cost = (
                    2 * occupancy
                    + 0.22 * foreign
                    + 0.12 * abs(shift)
                    + 0.12 * (i < j)
                    + 0.05 * abs((i - j) - 1)
                )
                choices.append((cost, i, slots, shift, occupancy))
    if not choices:
        return None
    _, i, slots, shift, occupancy = min(choices)
    line = {
        "bar": i,
        "order": order,
        "slots": slots,
        "lane": "pluck",
        "shift": shift,
        "octave": 1 if kind == "lift" or visit == 0 else 0,
        "gain": 0.64 + 0.08 * visit,
        "gate": 2.0,
        "end": 1.8,
        "reason": "Quote the opening vocal intervals and resolve onto the local chord in an exposed gap",
    }
    songwriting.statement(bars, motif, line, chart["events"], len(chart["statements"]))
    chart["statements"].append(line)
    return {
        "bar": i,
        "slots": slots,
        "order": order,
        "shift": shift,
        "lead_activity": round(occupancy, 3),
    }


def shape(doc, original, points, kind, vocal, taken):
    if kind not in KINDS or len(points) != 3:
        raise ValueError("Choose a valid treatment at three returns")
    bars = doc["bars"]
    if min(np.diff(points)) < 12 or points[0] < 10 or points[-1] + 6 >= len(bars):
        raise ValueError("Overlapping or incomplete returns")
    if any(
        "statement" in e
        and e["lane"] == "sub"
        and any(j - 4 <= e["bar"] < j + 4 for j in points)
        for e in original["events"]
    ):
        raise ValueError("Protect authored bass responses")
    chart = deepcopy(original)
    plan = []
    for v, j in enumerate(points):
        delay = 0 if kind == "lift" else (2, 4, 8)[v]
        if delay:
            # Keep the new root distinct from a surviving snare. Test earlier positions first.
            snare = [
                e["time"]
                for e in chart["events"]
                if e["bar"] == j and e["lane"] in ("snare", "clap")
            ]
            delay = next(
                (
                    d
                    for d in (delay, delay - 1, delay - 1.5)
                    if all(abs(songwriting.at(bars, j, d) - t) >= 0.060 for t in snare)
                ),
                None,
            )
            if delay is None:
                raise ValueError("No room between the delayed kick and the backbeat")
        tension = (0.6, 0.78, 1.0)[v]
        before = (0.82, 0.64, 0.46)[v] if kind == "lift" else (0.92, 0.96, 1.0)[v]
        end = chart["form"][j - 1].get("cut", 16)
        space = min(end, (14, 12, 10)[v] if kind == "lift" else (15, 14, 14)[v])
        chart["form"][j - 1]["cut"] = space
        keep = []
        for e in chart["events"]:
            i = e["bar"]
            slot = e["slot"]
            lane = e["lane"]
            if not j - 4 <= i < j + 4 or lane not in RHYTHM:
                keep.append(e)
                continue
            gain = 1.0
            if i < j:
                gain = 1 - (1 - before) * (i - j + 5) / 4
                if i == j - 1:
                    if slot >= space:
                        continue
                    if lane == "sub":
                        e["duration"] = round(
                            min(
                                e["duration"],
                                songwriting.at(bars, i, space) - e["time"] - 0.025,
                            ),
                            6,
                        )
                        if e["duration"] < 0.035:
                            continue
                    if lane == "hat" and slot >= 6:
                        continue
                if (
                    kind == "lift"
                    and v == 2
                    and i == j - 2
                    and lane in ("kick", "sub")
                    and slot >= 6
                ):
                    continue
            else:
                if i == j and slot < delay:
                    continue
                if (
                    i == j
                    and kind == "suspension"
                    and lane in ("kick", "sub")
                    and slot < delay + 2.25
                ):
                    continue
                if kind == "lift":
                    gain = (
                        (0.75, 0.95, 1.12)[v]
                        if lane in ("kick", "sub")
                        else (0.79, 0.96, 1.04)[v]
                    )
                    if (
                        v == 0
                        and i < j + 2
                        and lane in ("clap", "hat")
                        and slot % 4 > 0
                    ):
                        continue
                elif i < j + 2:
                    gain = 1.06 if lane in ("sub", "kick") else 0.90
            e["gain"] = round(min(e["gain"] * gain, 1.35), 6)
            keep.append(e)
        chart["events"] = keep

        def hit(i, lane, s, gain, pan=0, *, keep=keep, **kw):
            if any(
                e["lane"] == lane and e["bar"] == i and abs(e["slot"] - s) < 0.60
                for e in keep
            ):
                return
            bars[i]
            if s >= chart["form"][i].get("cut", 16):
                return
            keep.append(
                dict(
                    lane=lane,
                    bar=i,
                    slot=s,
                    time=round(songwriting.at(bars, i, s), 6),
                    duration=0.0,
                    gain=round(gain, 5),
                    pan=pan,
                    **kw,
                )
            )

        # Turn two attacks into a brief accelerating pickup on successive visits.
        taps = ([0, 2.5], [0, 2, 3.5], [0, 1.5, 2.75, 3.5])[v]
        if chart["form"][j - 1]["role"] != "rest" and space >= 5:
            for k, t in enumerate(taps):
                hit(
                    j - 1,
                    "hat",
                    space - 4 + t,
                    (0.29 + 0.081 * k) * tension,
                    (-1) ** k * 0.24,
                    damping=1.5 - 0.25 * k,
                )
            if v and space >= 6:
                hit(j - 1, "snare", space - 5.25, 0.32 * tension, -0.11)
        if delay:
            # A late root marks the answer. Keep the original grid and resolve back onto it.
            b = bars[j]
            if delay >= chart["form"][j].get("cut", 16):
                raise ValueError("Delay would cross a protected cut")
            hit(j, "kick", delay, 1.02)
            root = 28 + (b["root"] - 28) % 12 if b["root"] is not None else None
            t = songwriting.at(bars, j, delay) + 0.009
            nxt = min(
                [e["time"] for e in keep if e["lane"] == "sub" and e["time"] > t]
                + [b["end"]]
            )
            stop = min(
                nxt - 0.025,
                songwriting.at(bars, j, min(delay + 6, chart["form"][j].get("cut", 16)))
                - 0.02,
            )
            if root is not None and stop - t > 0.04:
                keep.append(
                    {
                        "lane": "sub",
                        "bar": j,
                        "slot": delay,
                        "time": round(t, 6),
                        "duration": round(stop - t, 6),
                        "key": root,
                        "glide": root,
                        "gain": 1.02,
                        "pan": 0.0,
                    }
                )
        reply = add_reply(doc, chart, j, v, kind, vocal, taken)
        plan.append(
            {
                "bar": j,
                "time": bars[j]["start"],
                "cut": space,
                "delayed_sixteenths": delay,
                "reply": reply,
            }
        )
    chart["events"].sort(key=lambda e: e["time"])
    chart["revision"] = {
        "kind": kind,
        "returns": plan,
        "reason": "Prepare related entrances, then vary the pulse and the answer at the last return",
    }
    performance.validate(chart, doc)
    return chart


def compose(brief, session, folder, out, kit, fx=None):
    score = load(folder / "composition.json")
    doc = performance.verify(brief, session, score, kit)
    pts = sites(doc, score)
    if not pts:
        raise ValueError(
            "Three suitable separated returns were not found. Keep the incumbent."
        )
    vocal, taken = protected(session, fx, score)
    drafts = {k: shape(doc, score, pts, k, vocal, taken) for k in KINDS}
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use an empty folder")
    out.mkdir(exist_ok=True, parents=True)
    for k, v in drafts.items():
        save(out / (k + ".json"), v)
    plan = {
        "incumbent": digest(folder / "composition.json"),
        "returns": pts,
        "ideas": {k: v["revision"] for k, v in drafts.items()},
    }
    save(out / "plan.json", plan)
    return plan
