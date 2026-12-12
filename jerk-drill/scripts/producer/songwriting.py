"""Turn recurrent sung material into a new instrumental performance and a form map."""

from collections import Counter
from copy import deepcopy
from itertools import combinations, pairwise
from pathlib import Path

import numpy as np

from .bank import DEFAULT, catalog, palettes
from .pocket import LEVEL, rhythm, stats
from .source import digest, load, save


def forms(bars, theme, design):
    # Reserve the long vocal return for a new orchestration, including at least one stripped phrase.
    roles = [
        {
            "tail": "coda",
            "strip": "space",
            "lift": "rise",
            "hook": "call",
            "break": "space",
        }.get(b["section"], b["section"])
        for b in bars
    ]
    strong = [v for v in theme["instances"] if v["similarity"] >= 0.67]
    if len(strong) >= 2:
        for j, v in enumerate(strong):
            role = "crest" if j == len(strong) - 1 else ("answer" if j % 2 else "call")
            i = v["bar"]
            if j and i - strong[j - 1]["bar"] >= 12:
                roles[i - 2 : i] = ["space", "rise"]
            for k in range(i, min(len(bars), i + 8)):
                if roles[k] != "coda":
                    roles[k] = role
    if design.get("sections"):
        seq = design["sections"]
        if seq[0][0] != 0:
            raise ValueError("Begin the form at bar zero")
        for (a, role), (b, _) in zip(seq, seq[1:] + [[len(bars), None]]):
            if role not in LEVEL or not 0 <= a < b <= len(bars):
                raise ValueError("Check section order, role and end")
            roles[a:b] = [role] * (b - a)
    counts = Counter()
    rows = []
    for i, role in enumerate(roles):
        if i == 0 or role != roles[i - 1]:
            start = i
            counts[role] += 1
        rows.append({"role": role, "position": i - start, "visit": counts[role] - 1})
    for i, cut in design.get("cuts", []):
        if not 0 <= i < len(bars) or not 0 <= cut <= 16:
            raise ValueError("Check the cut")
        rows[i]["cut"] = cut
    return rows


def voicings(bars, pitches, start, stop):
    """Choose a continuous pair of voices. Minimize leaps, crossings and friction against the lead."""
    paths = {}
    for i in range(start, stop):
        b = bars[i]
        root = b["root"]
        third = b["third"]
        if root is None:
            raise ValueError("Harmonic support needs a reviewed chord")
        tones = {root, (root + third) % 12, (root + 7) % 12}
        candidates = [
            (a, c)
            for a, c in combinations([x for x in range(55, 79) if x % 12 in tones], 2)
            if 3 <= c - a <= 12 and a % 12 != c % 12
        ]
        stage = {}
        for pair in candidates:
            a, c = pair
            # Penalize persistent semitones, a missing third and an obtrusive high register.
            density = sum(
                1
                for k in pitches[i]
                if k is not None
                for p in pair
                if (p - k) % 12 in (1, 11)
            )
            loss = (
                0.16 * abs(a - 61)
                + 0.12 * abs(c - 69)
                + 0.52 * density
                + 0.9 * ((root + third) % 12 not in [a % 12, c % 12])
            )
            options = []
            for (q, r), (prior, route) in paths.items():
                leap = abs(a - q) + abs(c - r)
                parallel = (c - a) == (r - q) == 7 and a != q
                cost = (
                    prior
                    + 0.44 * leap
                    + 1.2 * parallel
                    + max(0, abs(c - r) - 4)
                    + max(0, abs(a - q) - 4)
                )
                options.append((cost, route))
            cost, route = min(options, default=(0.0, []))
            stage[pair] = (loss + cost, route + [pair])
        paths = stage
    return min(paths.values())[1]


def at(bars, i, slot):
    k = i + int(slot // 16)
    if k == len(bars) and slot % 16 == 0:
        return bars[-1]["end"]
    if not 0 <= k < len(bars):
        raise ValueError("The statement extends past the timeline")
    b = bars[k]
    return b["start"] + (b["end"] - b["start"]) * (slot % 16) / 16


def support(bars, pitches, ranges):
    events = []
    for a, b, g in ranges:
        if not 0 <= a < b <= len(bars) or not 0.05 <= g <= 1.2:
            raise ValueError("Check string ranges")
        route = voicings(bars, pitches, a, b)
        for part in (0, 1):
            i = a
            while i < b:
                key = route[i - a][part]
                j = i + 1
                while j < b and route[j - a][part] == key and j - i < 3:
                    j += 1
                t = bars[i]["start"] + 0.025 * part
                events.append(
                    {
                        "bar": i,
                        "time": round(t, 6),
                        "duration": round(bars[j - 1]["end"] - t - 0.018, 6),
                        "slot": 0,
                        "lane": "strings",
                        "part": part,
                        "key": key,
                        "pan": (-0.43 if part == 0 else 0.43),
                        "gain": g,
                        "reason": "Lead the two notes to the next voicing",
                    }
                )
                i = j
    return events


def automatic(bars, theme, form):
    statements = []
    pads = []
    if theme["status"] != "repeated":
        return statements, pads
    source = theme["motif"]["notes"]
    n = len(source)
    # Play fragments only where the measured singer leaves a hole. A long note also allows a quiet reply.
    strong = [h for h in theme["instances"] if h["similarity"] >= 0.67]
    if len(strong) < 2:
        return statements, pads
    for j, h in enumerate(strong):
        a = h["bar"]
        b = min(
            a + 8, len(bars), strong[j + 1]["bar"] if j + 1 < len(strong) else len(bars)
        )
        if (
            j in (0, len(strong) - 1)
            and b - a >= 4
            and all(x["root"] is not None for x in bars[a:b])
        ):
            pads.append([a, b, 0.48 if not j else 0.77])
        if j == 0:
            continue
        slots = []
        for i in range(a + 2, b):
            bar = bars[i]
            if bar["root"] is None:
                continue
            valid = {
                bar["root"],
                (bar["root"] + bar["third"]) % 12,
                (bar["root"] + 7) % 12,
            }
            for k in range(10):
                busy = bar["voice"][k : k + 7]
                if np.mean(busy) > 0.6:
                    continue
                for contour in [[0, 1, 2], [n - 1, n - 2, n - 3], [2, 1, 0]]:
                    sounds = [(source[q]["key"] + h["shift"]) % 12 for q in contour]
                    if sounds[-1] not in valid:
                        continue
                    friction = sum(
                        min((p - x) % 12 for x in valid) == 1 for p in sounds
                    )
                    value = (
                        -np.mean(busy)
                        - 0.13 * friction
                        + 0.08 * (sounds[0] in valid)
                        + 0.04 * (i == b - 1)
                    )
                    slots.append((value, i, k, contour))
        if slots:
            _, i, k, order = max(slots)
            statements.append(
                {
                    "bar": i,
                    "slots": [k, k + 1.5, k + 3.5],
                    "order": order,
                    "shift": h["shift"],
                    "octave": 1,
                    **(
                        {"end": 16 - k - 3.5}
                        if i == len(bars) - 1 and k + 7.5 > 16
                        else {}
                    ),
                    "gain": 0.72,
                    "reason": "Shape a three-note answer around a vocal opening",
                }
            )
    return statements, pads


def statement(bars, motif, s, events, number):
    i = s["bar"]
    lane = s.get("lane", "pluck")
    level = s["gain"]
    positions = s["slots"]
    order = s["order"]
    if lane not in ("pluck", "sub") or not 0 <= i < len(bars) or not 0 < level <= 1.25:
        raise ValueError("Invalid line")
    if (
        not positions
        or len(order) != len(positions)
        or positions[0] < 0
        or any(b - a < 0.55 for a, b in pairwise(positions))
    ):
        raise ValueError(
            "Use increasing sixteenth positions and one source index per note"
        )

    def pitch(index):
        if not 0 <= index < len(motif):
            raise ValueError("Unknown motif degree")
        key = motif[index]["key"] + s.get("shift", 0) + 12 * s.get("octave", 1)
        lo, hi = (26, 45) if lane == "sub" else (59, 91)
        while key > hi:
            key -= 12
        while key < lo:
            key += 12
        if not isinstance(key, int):
            raise TypeError("Use integer semitones")
        return key

    added = []
    for j, (slot, q) in enumerate(zip(positions, order)):
        k = i + int(slot // 16)
        t = at(bars, i, slot)
        length = min(
            positions[j + 1] - slot - 0.13
            if j + 1 < len(positions)
            else s.get("end", 4.0),
            s.get("gate", 5.8),
        )
        end = at(bars, i, slot + length)
        key = pitch(q)
        pan = (0.27 if number % 2 else -0.27) * (-1) ** j
        e = {
            "bar": k,
            "lane": lane,
            "time": round(t, 6),
            "slot": slot % 16,
            "duration": round(end - t, 6),
            "gain": round(level * [1, 0.81, 0.91, 0.87, 0.96][j % 5], 5),
            "pan": pan,
            "key": key,
            "statement": number,
            "source_index": q,
        }
        if lane == "sub":
            e.update(glide=key, pan=0.0)
            if j == len(order) - 1 and "land" in s:
                e["glide"] = pitch(s["land"])
        added.append(e)
    if lane == "sub":
        left = added[0]["time"] - 0.015
        right = added[-1]["time"] + added[-1]["duration"] + 0.015
        events[:] = [
            e
            for e in events
            if e["lane"] != "sub"
            or e["time"] >= right
            or e["time"] + e["duration"] <= left
        ]
    events.extend(added)


def equipment(session, doc, kit):
    chart = load(session / "edit-score.json")
    library = session / "library.json"
    if library.exists():
        library = load(library)
        names = library["palettes"][chart["kit"]]
        checks = {e["name"]: e["sha256"] for e in library["entries"]}
    else:
        items = catalog(kit)
        names = palettes(items, doc["brightness"])[chart["kit"]]
        checks = {e["name"]: e["sha256"] for e in items}
    if set(names) != {"hat", "kick", "snare"} or any(
        Path(n).name != n or digest(kit / n) != checks[n] for n in names.values()
    ):
        raise ValueError("Restore the original kit files")
    return {"names": names, "sha256": {n: checks[n] for n in names.values()}}


def write(brief, session, mapfile, out, designfile=None, direction="lift", kit=DEFAULT):
    if out.exists():
        raise FileExistsError("Choose a new score path")
    doc = load(brief)
    theme = load(mapfile)
    design = load(designfile) if designfile else {}
    if (
        theme["brief"] != digest(brief)
        or theme["lead"] != digest(session / "lead.wav")
        or theme["schema"] != "vocal-map-1"
    ):
        raise ValueError("The vocal analysis belongs to a different session")
    if design and design.get("brief") != digest(brief):
        raise ValueError("Wrong blueprint for this clock")
    bars = deepcopy(doc["bars"])
    for i, root, third in design.get("chords", []):
        if not 0 <= i < len(bars) or not 0 <= root <= 11 or third not in (3, 4):
            raise ValueError("Check the chord map")
        bars[i].update(root=root, third=third)
    form = forms(bars, theme, design)
    statements, pads = automatic(bars, theme, form)
    statements = design.get("statements", statements)
    pads = design.get("strings", pads)
    events = rhythm(bars, form, direction)
    events += support(bars, theme["bar_pitches"], pads)
    if statements and not theme["motif"]:
        raise ValueError("Choose a stable lead line before writing variations")
    for j, line in enumerate(statements):
        statement(bars, theme["motif"]["notes"], line, events, j)
    events.sort(key=lambda x: x["time"])
    score = {
        "schema": "drill-composition-1",
        "direction": direction,
        "brief": digest(brief),
        "lead": theme["lead"],
        "pitch_map": digest(mapfile),
        "baseline_score": digest(session / "edit-score.json"),
        "kit": equipment(session, doc, kit),
        "blueprint": digest(designfile) if designfile else None,
        "motif": theme["motif"],
        "clock_flags": theme["clock_flags"],
        "form": form,
        "statements": statements,
        "strings": pads,
        "chords": design.get("chords", []),
        "events": events,
    }
    save(out, score)
    return dict(
        direction=direction,
        events=dict(Counter(e["lane"] for e in events)),
        statements=len(statements),
        **stats(events),
    )
