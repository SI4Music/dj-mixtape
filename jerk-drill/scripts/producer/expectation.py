"""Assess rhythm changes relative to the preceding bars. No pleasantness inference."""

import numpy as np

LANES = ("kick", "snare", "hat")


def matrix(events, n):
    out = np.zeros((n, len(LANES), 16))
    for e in events:
        k = "snare" if e["lane"] == "clap" else e["lane"]
        if k in LANES:
            out[e["bar"], LANES.index(k), min(15, round(e["slot"]))] = 1
    return out


def likelihood(history):
    # A Beta prior keeps an entirely new onset finite. Use past bars only.
    return (0.5 + history.sum(0)) / (1 + len(history))


def measure(prob, bars):
    # Includes omitted attacks as well as new ones.
    return -(bars * np.log2(prob) + (1 - bars) * np.log2(1 - prob)).mean(axis=(-1, -2))


def entropy(p):
    return float(measure(p, p))


def response(grid, b):
    # Exclude preparation and release from the evidence used to predict them.
    past = grid[max(0, b - 10) : b - 2]
    if len(past) < 4 or b + 4 > len(grid) or np.sum(past) < 12:
        return None
    p = likelihood(past)
    q = measure(p, grid[b - 2 : b + 4])
    return {
        "uncertainty": round(entropy(p), 5),
        "setup_bits": round(float(q[:2].mean()), 5),
        "landing_bits": round(float(q[2]), 5),
        "following_bits": round(float(q[3:].mean()), 5),
        "excess": round(float(q[2] - entropy(p)), 5),
    }
