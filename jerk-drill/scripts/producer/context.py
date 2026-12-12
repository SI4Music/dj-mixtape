"""Counterfactual checks on musical context. No model here predicts the listener's liking."""

import math

import numpy as np
from scipy import signal

from . import memory


def pitches(wave, sr):
    """Tuning-aware chroma on active attacks/sustains. Pooling removes overall gain."""
    x = np.asarray(wave, dtype=np.float32)
    if x.ndim == 2:
        x = x.mean(1)
    if x.ndim != 1 or len(x) < sr * 0.35 or not np.isfinite(x).all():
        raise ValueError("Provide at least 350 ms of finite audio")
    g = math.gcd(int(sr), 12000)
    y = signal.resample_poly(x, 12000 // g, int(sr) // g)
    frames = np.lib.stride_tricks.sliding_window_view(y, 3000)[::600]
    spec = np.abs(np.fft.rfft(frames * np.hanning(3000), n=8192))[:, 45:1370]
    peaks = (spec[:, 1:-1] > spec[:, :-2]) & (spec[:, 1:-1] >= spec[:, 2:])
    salience = (spec[:, 1:-1] * peaks) ** 1.3
    midi = 69 + 12 * np.log2(np.arange(46, 1369) * 12000 / 8192 / 440)
    # Soft pitch assignment downweights partials between equal-tempered pitches.
    dist = ((midi[:, None] - np.arange(12) + 6) % 12) - 6
    weights = np.exp(-0.5 * (dist / 0.34) ** 2)
    chroma = salience @ weights
    power = chroma.sum(1)
    if power.max() < 1e-8:
        raise ValueError("Silent excerpt")
    active = power > 0.03 * np.percentile(power, 97)
    if not np.any(active):
        raise ValueError("No audible pitched frames")
    return chroma[active] / power[active, None]


def tone(a, b):
    """Cosine similarity after removing a uniform pitch-class profile."""
    x = a.mean(0) - 1 / 12
    y = b.mean(0) - 1 / 12
    return float(x @ y / max(1e-12, np.linalg.norm(x) * np.linalg.norm(y)))


def compatibility(prefix, target):
    """One score per context scale. Higher means more familiar pitch content."""
    if not len(prefix) or not len(target):
        raise ValueError("Two active passages required")
    last = prefix[-max(1, round(len(prefix) / 7)) :]
    early = prefix[: max(1, len(prefix) - len(last))]
    return {
        "last": tone(last, target),
        "all": tone(prefix, target),
        "early": tone(early, target),
    }


def echo(prefix, target):
    """Try a repeat of an earlier two- or four-part unit. Equal active-time bins approximate bars."""
    if len(prefix) < 14 or len(target) < 2:
        return 0.0
    sections = np.array_split(prefix, 7)
    anchors = []
    for lag in [2, 4]:
        scores = [
            tone(x, y)
            for x, y in zip(
                np.array_split(sections[-lag], 2), np.array_split(target, 2)
            )
        ]
        anchors.append(np.mean(scores))
    return float(np.mean(anchors))


def compare(prefix, left, right):
    a = compatibility(prefix, left)
    b = compatibility(prefix, right)
    return {k: a[k] - b[k] for k in a}


def encoded(chart):
    """Use observed sounding keys. Group only completed chart statements."""
    lines = []
    for i in range(len(chart["statements"])):
        notes = sorted(
            (e for e in chart["events"] if e.get("statement") == i),
            key=lambda e: e["time"],
        )
        if not notes:
            continue
        lines.append(
            {
                "id": i,
                "start": notes[0]["time"],
                "end": max(e["time"] + e["duration"] for e in notes),
                "bar": notes[0]["bar"],
                "keys": [n["key"] for n in notes],
                "ticks": [16 * n["bar"] + n["slot"] for n in notes],
            }
        )
    return sorted(lines, key=lambda x: x["start"])


def cost(before, ending, history, counts=None):
    """Log loss of the changed continuation. Omit the shared prefix from the score."""
    if not before or not ending:
        raise ValueError("Require a common call and a later answer")
    logp = 0.0
    prefix = list(before)
    for y in ending:
        jump = int(np.clip(y - prefix[-1], -12, 12))
        p = memory.predict(prefix, history, counts)
        logp -= math.log2(float(p[jump + 12]))
        prefix.append(y)
    return logp


def interaction(matrix):
    """Mean change under crossed histories. Rows are cues. Columns are replies."""
    a = np.array(matrix, float)
    if a.shape != (2, 2) or not np.isfinite(a).all():
        raise ValueError("A finite 2 x 2 table is required")
    return float((a[0, 1] + a[1, 0] - a[0, 0] - a[1, 1]) / 2)


def trace(charts):
    """Force identical events outside the manipulated plucks. Ignore any subsequent music."""
    if len(charts) != 4:
        raise ValueError("Supply four validated charts")
    table = {}
    for chart in charts:
        design = chart["development"]
        cell = design["cue_order"], design["reply_order"]
        table[cell] = (encoded(chart), design)
    if set(table) != {(0, 0), (0, 1), (1, 0), (1, 1)}:
        raise ValueError("Check crossed cells")
    ref = table[0, 0][1]
    cues = ref["statement_ids"][:-1]
    target = ref["statement_ids"][-1]
    length = len(ref["plan"]["reply_slots"])
    windows = {
        "prior": (),
        "last_eight_bars": (),
        "all_statements": (),
        "without_cues": (),
        "cue_only": (),
    }
    costs = {k: np.zeros((2, 2)) for k in windows}
    decisions = []
    records = {}
    for (i, j), (lines, design) in sorted(table.items()):
        if (
            design["plan"] != ref["plan"]
            or design["statement_ids"] != ref["statement_ids"]
        ):
            raise ValueError("Different plans")
        by = {r["id"]: r for r in lines}
        t = by[target]
        if any(by[c]["end"] > t["start"] for c in cues):
            raise ValueError("Cue must be completely heard")
        heard = [r for r in lines if r["end"] <= t["start"]]
        seq = t["keys"]
        call = seq[:-length]
        change = seq[-length:]
        records[i, j] = (call, change, [(r["id"], r["keys"]) for r in heard])
        for k, subset in {
            "prior": [],
            "last_eight_bars": [r for r in heard if t["bar"] - r["bar"] <= 8],
            "all_statements": heard,
            "without_cues": [r for r in heard if r["id"] not in cues],
            "cue_only": [by[c] for c in cues],
        }.items():
            costs[k][i, j] = cost(call, change, [r["keys"] for r in subset])
        decisions.append(
            {
                "cue": i,
                "reply": j,
                "previous_statements": len(heard),
                "bar": t["bar"],
                "last_cue_s": by[cues[-1]]["start"],
                "cadence": change[-1],
            }
        )
    for (i, j), (a, b, c) in records.items():
        if (
            a != records[0, 0][0]
            or b != records[0, j][1]
            or c != records[i, 0][2]
            or sorted(b) != sorted(records[0, 0][1])
        ):
            raise ValueError("Unmatched cues or targets")
    for k in ("prior", "last_eight_bars", "without_cues"):
        if not np.allclose(costs[k][0], costs[k][1], atol=1e-9, rtol=0):
            raise ValueError("Negative control varies across cues")
    mixed = None
    if len(cues) == 2:
        other = dict(records[1, 0][2])
        costs_order = []
        for flipped in [cues[1], cues[0]]:
            history = [
                other[idx] if idx == flipped else x for idx, x in records[0, 0][2]
            ]
            costs_order.append(
                [
                    round(cost(records[0, j][0], records[0, j][1], history), 5)
                    for j in (0, 1)
                ]
            )
        mixed = {
            "histories": ["AB", "BA"],
            "bits": costs_order,
            "order_effect": round(interaction(costs_order), 5),
        }
    return {
        "mixed_order": mixed,
        "conditions": decisions,
        "windows": {
            k: {"bits": a.round(5).tolist(), "mismatch_cost": round(interaction(a), 5)}
            for k, a in costs.items()
        },
        "judgment": None,
    }
