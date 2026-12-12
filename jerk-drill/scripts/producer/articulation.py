"""Play a written chart with linked dynamics, note lengths and bounded timing."""

from collections import defaultdict
from copy import deepcopy
from pathlib import Path

import numpy as np

from .source import digest, load

PROFILE = (
    Path(__file__).resolve().parents[2]
    / "bench"
    / "expression"
    / "results"
    / "profile.json"
)


def context(table, lane, slot, partners, quick):
    metric = round(slot) % 4
    phase = metric if metric % 2 == 0 else 1
    linked = bool((partners - {lane}) & {"kick", "snare"})
    group = f"{lane}{phase}"
    return table.get(
        f"{group}{int(linked)}{int(quick)}", table.get(group, table[lane])
    )[:2]


def play(chart, bars, strength=1.0):
    """Strength zero is an exact bypass. Slot is notation, time is the actual attack."""
    if not 0 <= strength <= 1:
        raise ValueError("Choose a strength from zero to one")
    if chart.get("performance"):
        raise ValueError("Start with an unplayed score")
    score = deepcopy(chart)
    if not strength:
        return score
    table = load(PROFILE)["table"]
    hits = defaultdict(set)
    for e in score["events"]:
        hits[e["bar"], e["slot"]].add(e["lane"])
    last = {}
    shifts = {}
    # One gesture for the kit. The kick leads a paired sub, and a clap follows its snare.
    for e in sorted(score["events"], key=lambda v: (v["time"], v["lane"] == "sub")):
        lane = e["lane"]
        if lane == "strings":
            continue
        i, k = e["bar"], e["slot"]
        b = bars[i]
        u = (b["end"] - b["start"]) / 16
        slot = 16 * i + k
        v = b["voice"]
        j = int(k)
        pressure = float(np.mean(v[max(0, j - 1) : j + 2]))
        attack = max(0, pressure - float(np.mean(v[max(0, j - 3) : max(j - 1, 1)])))
        lift = pressure - float(np.mean(v))
        tail = score["form"][i]["position"] % 4 == 3 and k >= 9
        # Pull a response into an opening, soften a stroke next to a new syllable.
        lean = 2.6 * lift - 1.5 * attack + 1.4 * tail
        quick = slot - last.get(lane, -10) <= 1.05
        last[lane] = slot
        delta = 0.0
        level = 0.0
        t = e["time"]
        if lane in ("kick", "hat", "snare"):
            off, accent = context(table, lane, k, hits[i, k], quick)
            lag = (t - b["start"] - u * k) * 1000
            delta = lean + 0.64 * (np.clip(off, -5, 5) - lag)
            level = accent * 0.009
            if lane == "hat":
                level += (
                    0.12 * (k % 4 == 0)
                    - 0.25 * attack
                    - 0.085 * pressure
                    - 0.13 * quick
                )
                e["damping"] = round(
                    strength * (0.22 + 0.65 * pressure + 0.85 * quick + 0.22 * tail), 4
                )
            if lane == "snare":
                level -= 0.09 * attack
            if lane == "kick":
                level += 0.045 * (k == 0) - 0.055 * attack
        elif lane == "clap":
            delta = shifts.get((i, k, "snare"), lean)
            level = -0.13 * attack
        elif lane == "sub":
            delta = shifts.get((i, k, "kick"), lean)
            level = 0.025 * (k == 0) - 0.055 * attack
            # Let the following hit breathe. Keep pitched answers and glides legible.
            end = e["duration"]
            trim = 0.06 + 0.16 * attack + 0.10 * tail + 0.055 * (k % 4 != 0)
            if e["glide"] != e["key"] or "statement" in e:
                trim *= 0.35
            e["duration"] = round(
                end - min(max(0, end - 0.060), end * trim * strength), 6
            )
        elif lane == "pluck":
            delta = 2.8 + lean - 2.4 * quick
            level = 0.08 * (not quick) - 0.18 * attack
        amount = np.clip(delta, -min(8, u * 85), min(8, u * 85))
        cut = b["start"] + u * score["form"][i].get("cut", 16)
        latest = (
            min(b["end"], cut)
            if lane in ("hat", "snare", "clap", "kick", "sub") and "statement" not in e
            else b["end"]
        )
        if k == 0 and lane == "kick":
            amount = 0
        e["time"] = round(
            min(max(t + amount * strength / 1000, b["start"]), latest - 0.00001), 6
        )
        if e["duration"] and e["time"] > t:
            e["duration"] = round(e["duration"] - (e["time"] - t), 6)
        shifts[i, k, lane] = (e["time"] - t) * 1000 / strength
        e["gain"] = round(
            np.clip(
                e["gain"] * (1 + strength * np.clip(level, -0.36, 0.19)), 0.001, 1.4
            ),
            5,
        )
    score["events"].sort(key=lambda e: e["time"])
    prev = None
    for e in score["events"]:
        if e["lane"] != "sub":
            continue
        if prev is not None:
            prev["duration"] = round(
                min(prev["duration"], e["time"] - prev["time"] - 0.0001), 6
            )
        prev = e
    score["performance"] = {"profile_sha256": digest(PROFILE), "strength": float(strength)}
    return score


def anchor(chart, bars, amount):
    """Offer a stronger root sustain without moving attacks or occupying a rest."""
    if not 0 <= amount <= 1:
        raise ValueError("Choose a bass amount from zero to one")
    if chart.get("bass_anchor"):
        raise ValueError("Start from the unanchored score")
    out = deepcopy(chart)
    if not amount:
        return out
    notes = sorted(
        (e for e in out["events"] if e["lane"] == "sub"), key=lambda e: e["time"]
    )
    for j, e in enumerate(notes):
        i = e["bar"]
        bar = bars[i]
        form = out["form"][i]
        u = (bar["end"] - bar["start"]) / 16
        end = bar["start"] + u * min(15.7, form.get("cut", 16))
        if j + 1 < len(notes):
            end = min(end, notes[j + 1]["time"] - 0.032)
        root = bar["root"] is not None and e["key"] % 12 == bar["root"]
        response = "statement" in e or e["key"] != e["glide"]
        support = root and not response and form["role"] not in ("rise", "rest", "air")
        if support:
            length = min(
                e["duration"] * 0.43, 2.5 * u, max(0, end - e["time"] - e["duration"])
            )
            e["duration"] = round(e["duration"] + length * amount, 6)
        e["gain"] = round(
            min(1.34, e["gain"] * (1 + amount * (0.43 if support else 0.24))), 5
        )
    out["bass_anchor"] = 1 if amount == 1 else float(amount)
    return out
