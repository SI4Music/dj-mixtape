"""Develop drum and monophonic bass phrases on a variable four-beat clock."""

from collections import defaultdict

import numpy as np

from .score import sub_key

# The snare is allowed to anticipate the implied backbeat. Bass gates and grace notes
# are composed after the kick positions are known, independently of velocity.
CELLS = {
    "lift": [
        ([0, 3, 7.5, 11], [4.25, 12], [0, 2, 3, 6, 8, 10, 11, 14]),
        ([0, 6, 9.5, 14], [4, 11.5], [0, 2, 5, 7, 8, 10, 13, 15]),
        ([0, 2.5, 7, 10.5], [4, 12.25], [0, 3, 4, 6, 8, 9, 12, 14]),
        ([2, 5.5, 10, 14.5], [3.75, 12], [0, 2, 6, 7, 9, 11, 14]),
    ],
    "drift": [
        ([0, 5.5, 10, 13.5], [4.75, 12], [0, 3, 5, 8, 10, 12, 15]),
        ([1, 4.5, 7, 11.5], [3.5, 12.5], [0, 2, 4, 7, 9, 11, 13, 14]),
        ([0, 6.5, 10.5, 15], [4, 11.5], [0, 3, 4, 7, 8, 11, 14]),
        ([0, 3.5, 9, 12.5], [5, 11.5], [1, 3, 6, 8, 11, 13, 15]),
    ],
}
LEVEL = {
    "intro": 0.58,
    "space": 0.54,
    "air": 0.48,
    "sustain": 0.68,
    "verse": 0.84,
    "drive": 0.93,
    "call": 0.99,
    "answer": 1.0,
    "crest": 1.0,
    "rise": 0.74,
    "rest": 0.0,
    "coda": 0.63,
}
FULL = {"call", "answer", "crest"}


def rhythm(bars, form, direction):
    out = []
    for i, (b, row) in enumerate(zip(bars, form)):
        role = row["role"]
        pos = row["position"] % 8
        level = LEVEL[role]
        variant = (row["visit"] + row["position"] // 8) % 4
        u = (b["end"] - b["start"]) / 16
        if role == "rest" or b["energy"] < 0.028:
            continue
        cut = row.get("cut", 16)

        def put(
            lane,
            slot,
            gain,
            length=0,
            lag=0.0,
            pan=0.0,
            *,
            b=b,
            i=i,
            u=u,
            cut=cut,
            **pitch,
        ):
            if slot + lag / u >= cut:
                return
            if lane == "sub":
                length = min(length, cut - slot - lag / u - 0.04)
                if length < 0.45:
                    return
                # A slide across the register boundary lands on the closer octave of the same pitch class.
                if pitch["key"] - pitch["glide"] > 12:
                    pitch["glide"] += 12
            at = b["start"] + slot * u + lag
            out.append(
                dict(
                    lane=lane,
                    bar=i,
                    slot=round(float(slot), 4),
                    time=round(at, 6),
                    duration=round(u * length, 6),
                    gain=round(float(gain), 5),
                    pan=round(float(pan), 3),
                    **pitch,
                )
            )

        if role == "rise":
            # An accelerating pickup, then a hole for the incoming voice.
            if b["root"] is not None and pos % 2 == 0:
                root = sub_key(b["root"])
                put("sub", 0, 0.62, 9.5, 0.008, key=root, glide=root)
            if pos % 2 == 0:
                put("snare", 4, 0.47, lag=0.01)
                put("kick", 0, 0.69)
                for j, slot in enumerate((1, 5, 7, 9, 10.5, 12, 13.5)):
                    put("hat", slot, 0.22 + j * 0.042, pan=0.28 * (-1) ** j)
            else:
                for j, slot in enumerate((0, 2, 4, 5.333, 6.667, 8, 9, 10, 10.5)):
                    put("hat", slot, 0.21 + 0.04 * j, pan=-0.34 + 0.078 * j)
                for slot, g in [(4, 0.47), (8, 0.34), (9.5, 0.41), (11, 0.56)]:
                    put("snare", slot, g)
            continue
        if role == "sustain":
            # Imply the meter under a quiet singer. Hold the root across the skipped kicks.
            when = (0, 1.5, 0, 2)[pos % 4]
            if b["root"] is not None:
                key = sub_key(b["root"])
                put(
                    "sub",
                    when,
                    0.75 if pos % 2 == 0 else 0.66,
                    11.5 if pos % 2 == 0 else 9.25,
                    0.009,
                    key=key,
                    glide=key,
                )
            if pos % 2 == 0:
                put("kick", when, 0.69)
            else:
                put("snare", 8, 0.45, lag=0.009)
            for k in [2, 7.5, 10] if pos % 2 == 0 else [0, 5, 11.5, 13]:
                put(
                    "hat",
                    k,
                    0.24 * (1 - 0.32 * b["voice"][int(k)]),
                    pan=0.16 if k < 8 else -0.16,
                )
            continue
        if role in ("intro", "space", "air", "coda"):
            if role == "intro" and pos < 4:
                continue
            if role == "coda" and pos > 3:
                continue
            if pos % 2 == 1:
                put("snare", 8, 0.41, lag=0.012)
            for j, k in enumerate([2, 7, 10] if pos % 2 == 0 else [0, 5, 13]):
                put("hat", k, 0.20 + 0.12 * (not j), pan=0.33 * (-1) ** j)
            if role not in ("air", "coda"):
                if pos % 2 == 0:
                    put("kick", 0, 0.61)
                if b["root"] is not None:
                    root = sub_key(b["root"])
                    put(
                        "sub",
                        0 if pos % 2 == 0 else 2.0,
                        0.60 if not pos % 2 else 0.51,
                        11.75 if not pos % 2 else 8.0,
                        0.009,
                        key=root,
                        glide=root,
                    )
            continue

        index = (
            [0, 1, 0, 3, 2, 1, 2, 3][pos]
            if variant % 2 == 0
            else [0, 3, 2, 1, 0, 2, 1, 3][pos]
        )
        kicks, snares, hats = [list(k) for k in CELLS[direction][index]]
        # Look for a hole between sung accents for the weaker interior kick.
        options = [
            s
            for s in (kicks[1] - 0.5, kicks[1], kicks[1] + 0.5)
            if min(abs(s - t) for t in snares + kicks[:1] + kicks[2:]) >= 0.95
        ]
        if options:
            target = kicks[1]
            kicks[1] = min(
                options,
                key=lambda s: (
                    float(np.mean(b["voice"][int(s) : int(s) + 2]))
                    + 0.24 * abs(s - target)
                ),
            )
        if role == "verse":
            kicks = kicks[: 2 + (pos in [2, 5, 6])]
            if pos in (0, 3, 6):
                hats = hats[::2]
            if pos == 4:
                kicks = [3, 7.5]
        if role == "drive" and pos % 4 == 1:
            kicks = kicks[:3]
        if role in ("answer", "crest") and pos in (1, 5):
            hats = [s for s in hats if not 7 <= s < 11] + [7, 8, 8.667, 9.333, 10]
            hats.sort()
        if role == "answer" and pos == 4:
            kicks = [5.5, 8, 11.5]
            hats = [5, 7, 10, 13, 15]
            snares = [4.5, 12]
        if role == "crest" and pos % 4 == 2:
            kicks = [0, 3, 6.5, 10.5, 14]
            snares = [4, 12]
        if pos in (3, 7):
            kicks = [k for k in kicks if k < 11]
            if pos == 3 and role in FULL:
                kicks += [14.5]
            hats = [k for k in hats if k < 11]
            if pos == 3:
                hats += [11.5, 13, 13.667, 14.333]
                # At fast tempi turn the ghost into an earlier pickup, leaving the kick attack clear.
                ghost = 13.0 if role in FULL and 0.5 * u - 0.003 < 0.040 else 15.0
                put("snare", ghost, 0.25, pan=-0.25)
            elif role in FULL and variant % 2:
                hats += [11, 12.5, 13.25]
            else:
                hats += [11]
        if row.get("cut") is not None:
            cut = row["cut"]
            kicks = [s for s in kicks if s < cut]
            snares = [s for s in snares if s < cut]
            hats = [s for s in hats if s < cut]
        for j, k in enumerate(kicks):
            put(
                "kick",
                k,
                level * (1.0 if k == 0 else (0.82 if j % 2 else 0.935)),
                lag=0.003 if k % 1 else 0.0,
            )
        for j, k in enumerate(snares):
            put(
                "snare",
                k,
                level * (1 - 0.11 * b["voice"][int(k)]),
                lag=0.007 + (0.003 if pos % 2 else 0.0),
            )
            if role in FULL and j == 1 and (pos % 2 or role == "crest"):
                put("clap", k, 0.31 * level, lag=0.020, pan=0.24 * (-1) ** pos)
        for j, k in enumerate(hats):
            accent = 0.80 if k % 4 == 0 else 0.37 + 0.19 * (j % 2) + 0.09 * (k % 2 == 0)
            if j and k - hats[j - 1] < 0.85:
                accent *= 0.72
            put(
                "hat",
                k,
                level * accent * (1 - 0.24 * b["voice"][int(k)]),
                lag=min(0.014, u * 0.14) if k % 2 == 1 else 0.0,
                pan=(-1) ** j * (0.29 if k % 1 else 0.19),
            )
        if b["root"] is None or not kicks:
            continue
        key = sub_key(b["root"])
        nxt = bars[min(len(bars) - 1, i + 1)]["root"]
        target = sub_key(nxt) if nxt is not None else key
        # Sustains across skipped kicks, short replies and phrase-ending portamento.
        cut = min(15.85, row.get("cut", 16))
        if len(kicks) == 1:
            line = [(kicks[0], 5.4, key, key)]
        elif role == "verse":
            line = [(kicks[0], 6.4, key, key)]
            if pos in (1, 2, 5, 6):
                line.append((kicks[-1] + 0.5, 3.4, key, key))
        elif pos == 7:
            line = [(kicks[0], 5.6, key, key), (8.5, 4.4, key + 7, target)]
        elif pos == 3:
            line = [
                (kicks[0], 4.8, key, key),
                (7, 2.35, key, key),
                (11.5, 3.9, key + 7, target),
            ]
        elif pos in (2, 6):
            upper = key + 12 if key <= 31 else key + 7
            line = [
                (kicks[0], 3.2, key, key),
                (kicks[1] + 0.5, 3.25, key, key),
                (10, 5.3, upper, key),
            ]
        elif pos in (1, 5):
            line = [(kicks[0], 7.6, key, key), (kicks[-2] + 0.5, 2.3, key, key)]
            if role in ("answer", "crest"):
                line.append((12.75, 2.8, key, target))
        else:
            line = [(kicks[0], 6.3, key, key), (kicks[-2], 4.9, key, key)]
            if role == "crest":
                line += [(13.25, 2.4, key + 7, key)]
        # Delay the response in the looser version. Never shorten a note past its attack.
        for j, (k, length, p, g) in enumerate(line):
            offset = 0.50 if direction == "drift" and j else 0.0
            limit = min(cut, line[j + 1][0] - 0.25 if j + 1 < len(line) else 16)
            gate = min(length, limit - k - offset)
            if gate >= 0.85:
                put(
                    "sub",
                    k + offset,
                    level * (0.98 if j == 0 else 0.9),
                    gate,
                    0.008,
                    key=p,
                    glide=g,
                )
    return sorted(out, key=lambda x: x["time"])


def stats(events):
    bybar = defaultdict(list)
    for e in events:
        if e["lane"] in ("kick", "snare", "sub"):
            bybar[e["bar"]].append((e["lane"], round(e["slot"], 2)))
    patterns = [tuple(sorted(a)) for a in bybar.values()]
    return {
        "occupied_bars": len(patterns),
        "unique_patterns": len(set(patterns)),
        "bass_notes": sum(e["lane"] == "sub" for e in events),
        "glides": sum(e["lane"] == "sub" and e["key"] != e["glide"] for e in events),
    }
