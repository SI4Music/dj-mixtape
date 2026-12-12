"""Compose a bar-level performance, with separately editable notes and articulations."""

import numpy as np

# Two bars each. Kick, clap and metal have independent rhythmic roles.
POCKETS = {
    "skip": (
        ((0, 3, 7, 11.5), (0, 6, 10, 14)),
        ((4.5, 12), (4, 11.5)),
        (0, 2, 5, 7, 8, 10, 13, 15),
    ),
    "lean": (
        ((0, 5.5, 10, 13), (2, 7, 9.5, 15)),
        ((3.5, 12), (4, 10.5, 13)),
        (0, 3, 4, 6, 8, 11, 14),
    ),
    "cut": (
        ((0, 3, 10), (0, 2.5, 7, 14.5)),
        ((4, 9.5, 12), (5, 12)),
        (0, 2, 4, 7, 10, 12, 15),
    ),
    "swing": (
        ((0, 6, 9, 11), (0, 4.5, 7.5, 13)),
        ((5, 12), (3, 11.5)),
        (0, 2, 3, 6, 8, 10, 11, 14),
    ),
    "drag": (
        ((0, 2, 7.5, 14), (0, 6, 10)),
        ((4, 12.5), (4, 7, 12)),
        (0, 3, 5, 7, 8, 11, 13, 14),
    ),
    "space": (
        ((0, 7, 10.5), (3, 5.5, 11, 14.5)),
        ((4, 11), (4.5, 12)),
        (0, 2, 6, 8, 9, 12, 14),
    ),
    "straight": (((0, 4, 8, 12),) * 2, ((4, 12),) * 2, tuple(range(0, 16, 2))),
}
BASS = ("punch", "slide", "late", "tie")


def sub_key(root):
    return 26 + (root - 2) % 12


def notes(plan, pocket, style, first=0, count=None):
    """Do not depend on audio from a released drill version."""
    bars = plan["bars"]
    end = len(bars) if count is None else min(len(bars), first + count)
    kseq, sseq, hat = POCKETS[pocket]
    events = []
    plain = pocket == "straight"
    for i in range(first, end):
        b = bars[i]
        u = (b["end"] - b["start"]) / 16
        pos = b["phrase"]
        role = b["section"]
        voice = b["voice"]
        visit = b["visit"]
        if role in ("tail", "intro") or b["energy"] < 0.045:
            continue

        def put(lane, slot, gain, length=0, lag=0, pan=0, **kw):
            # Guard offsets at the very start of a trial and never cross the next note.
            at = b["start"] + slot * u + lag
            events.append(
                dict(
                    bar=i,
                    lane=lane,
                    slot=float(slot),
                    time=round(at, 6),
                    duration=round(length * u, 6),
                    gain=round(gain, 4),
                    pan=round(pan, 3),
                    **kw,
                )
            )

        if role in ("strip", "lift"):
            if role == "lift":
                for tick in (4.0, 6.0, 7.0, 7.5, 9.0, 9.667, 10.333):
                    put("hat", tick, 0.22 + 0.018 * tick, pan=0.21 * np.sin(tick))
                put("snare", 4, 0.51, lag=0.01)
                put("swell", 0.5, 0.84, 15.5)
            continue
        unit = pos % 2
        kicks = list(kseq[unit])
        claps = list(sseq[unit])
        hats = list(hat)
        if not plain:
            if role == "verse":
                kicks = kicks[: 2 + (pos % 3 == 2)]
                if pos % 4 == 0:
                    hats = hats[::2]
            if role == "break":
                kicks = [0.0, 10.0] if pos % 2 == 0 else [5.5, 13.0]
                claps = [8.0] if pos % 2 else [4, 12]
                hats = hats[1::2]
            if role == "hook" and visit >= 2 and pos == 4:
                kicks = [k for k in kicks if k >= 4] + [8.5]
                kicks = sorted(
                    kick
                    for j, kick in enumerate(sorted(kicks))
                    if not j or kick - sorted(kicks)[j - 1] > 0.8
                )
            if pos in (3, 7):
                # Leave a hole before the next entrance, or let a pickup carry across it.
                hats = [t for t in hats if t < 12] + [13.0, 13.667, 14.333]
                if pos == 7:
                    kicks = [k for k in kicks if k < 11]
                    if role == "hook" and visit % 2 == 1:
                        kicks += [14.5]
                else:
                    put("snare", 14.75, 0.24, lag=0.004, pan=-0.19)
        amount = {"hook": 1.0, "verse": 0.88, "break": 0.73}[role]
        for j, k in enumerate(kicks):
            put(
                "kick",
                k,
                amount * (1 if k == 0 else 0.88 + 0.06 * (j % 2)),
                lag=0.003 if k % 1 else 0,
            )
        for j, s in enumerate(claps):
            gain = (
                amount
                * (0.60 if len(claps) > 2 and j == 1 else 1.0)
                * (1 - 0.12 * voice[int(s)])
            )
            put("snare", s, gain, lag=0 if plain else 0.007 + 0.003 * (pos % 2))
            if role == "hook" and j == len(claps) - 1 and not plain:
                put("clap", s, 0.29 * amount, lag=0.021, pan=0.23 * (-1) ** i)
        for j, t in enumerate(hats):
            vel = (0.78 if t % 4 == 0 else 0.46 + 0.17 * (j % 2)) * (
                1 - 0.25 * voice[int(t)]
            )
            put(
                "hat",
                t,
                amount * vel,
                lag=0 if plain else 0.012 * (int(t) % 2) - 0.002 * (t > 0),
                pan=(-1) ** j * 0.22,
            )
        if b["root"] is None:
            continue
        root = sub_key(b["root"])
        up = bars[min(len(bars) - 1, i + 1)]["root"]
        next_key = sub_key(up) if up is not None else root
        if style == "punch":
            hit = [(k, 2.55) for k in kicks]
        elif style == "slide":
            hit = [(k, 5.8) for k in kicks[::2]]
            if pos % 2:
                hit = [(k, d) for k, d in hit if k < 11] + [(12.5, 3.4)]
        elif style == "late":
            hit = [(k + 0.75, 3.6) for k in kicks if k < 14.8]
        elif style == "tie":
            hit = (
                [(k, 8.0) for k in kicks if k == kicks[0] or k >= 9][:2]
                if kicks
                else []
            )
        else:
            raise ValueError(style)
        for j, (start, gate) in enumerate(hit):
            d = min((hit[j + 1][0] if j + 1 < len(hit) else 16) - start - 0.10, gate)
            if d < 0.5:
                continue
            note = root
            goal = note
            if j and pos in (3, 7) and not plain:
                note += 7
                goal = next_key
            elif style == "slide" and j == len(hit) - 1 and pos % 2:
                goal = next_key if next_key != root else root + 7
            elif style == "late" and j == 1:
                goal = note + 12
            elif style == "tie" and start + d >= 14:
                goal = next_key
            put(
                "sub",
                start,
                amount * (1 if j == 0 else 0.89),
                d,
                lag=0.008,
                key=note,
                glide=goal,
            )
    return sorted(events, key=lambda x: x["time"])


def replies(plan):
    """A call and response contour inherited from the last roots of the sung hook."""
    h = plan["hook"]
    roots = [b["root"] for b in plan["bars"][h : h + 8] if b["root"] is not None]
    if len(roots) < 2:
        return []
    direction = 1 if (roots[-1] - roots[-2]) % 12 > 6 else -1
    events = []
    for i, b in enumerate(plan["bars"]):
        if (
            b["root"] is None
            or b["section"] not in ("hook", "break", "verse")
            or b["energy"] < 0.04
        ):
            continue
        section = b["section"]
        if section != "break" and b["phrase"] % 2 == 0:
            continue
        if section == "verse" and b["phrase"] != 7:
            continue
        busy = np.array(b["voice"])
        # Find a contiguous gap rather than adding a fixed ostinato over the singer.
        gaps = [
            (np.mean(busy[k : k + 5]), k)
            for k in range(3, 12)
            if max(busy[k : k + 5]) < 0.34
        ]
        if not gaps:
            continue
        _, slot = min(gaps)
        root = 57 + (b["root"] - 9) % 12
        phrase = [root, root + b["third"], root + 7]
        if direction * (-1) ** (b["visit"] // 2) < 0:
            phrase.reverse()
        if b["phrase"] % 4 == 1:
            phrase = phrase[:2]
        u = (b["end"] - b["start"]) / 16
        for j, (key, offset, gate) in enumerate(
            zip(phrase, [0, 1.5, 3.0], [1.4, 1.2, 1.92])
        ):
            lane = "vowel" if j == 0 and section != "verse" else "keys"
            events.append(
                dict(
                    bar=i,
                    slot=slot + offset,
                    lane=lane,
                    key=key,
                    pan=[-0.2, 0.26, -0.09][j],
                    gain=[0.83, 0.65, 0.71][j] * (1 if section == "break" else 0.77),
                    time=round(b["start"] + (slot + offset) * u, 6),
                    duration=round(gate * u, 6),
                )
            )
    return events
