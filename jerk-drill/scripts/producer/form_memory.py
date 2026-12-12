"""Estimate the expectation of a section role before its onset."""

import json
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np

ROLES = (
    "intro",
    "verse",
    "prechorus",
    "chorus",
    "postchorus",
    "bridge",
    "outro",
    "inst",
    "solo",
    "break",
    "other",
)
ASSET = Path(__file__).resolve().parents[2] / "assets" / "section-history.json"


def canon(x):
    x = re.sub(r"\d+$", "", x.lower().strip())
    x = {
        "instrumental": "inst",
        "breakdown": "break",
        "hook": "chorus",
        "tail": "outro",
        "strip": "break",
        "lift": "prechorus",
    }.get(x, x)
    return x if x in ROLES else "other"


def contexts(prefix):
    last = prefix[-1] if prefix else "^"
    visits = min(3, prefix.count(last))
    prev = " ".join(prefix[-2:])
    return [
        "*",
        last,
        "local " + prev,
        "visit " + last + str(visits),
        "both " + prev + str(visits),
    ]


def train(paths):
    counts = defaultdict(Counter)
    for path in paths:
        for j, x in enumerate(path):
            for key in contexts(path[:j]):
                counts[key][x] += 1
    return {k: [v[r] for r in ROLES] for k, v in sorted(counts.items())}


@lru_cache(maxsize=1)
def load_counts():
    return json.loads(ASSET.read_text())["counts"]


def probabilities(prefix, counts=None):
    if counts is None:
        counts = load_counts()

    def smooth(c, backoff, mass):
        h = np.asarray(counts.get(c, np.zeros(len(ROLES))), float)
        return (h + mass * backoff) / (h.sum() + mass)

    base, last, local, visit, both = contexts(prefix)
    unigram = smooth(base, np.full(len(ROLES), 1 / len(ROLES)), 1)
    bigram = smooth(last, unigram, 8)
    triple = smooth(local, bigram, 12)
    seen = smooth(visit, bigram, 12)
    memory = smooth(both, 0.5 * (seen + triple), 16)
    return {"bigram": bigram, "trigram": triple, "visits": seen, "memory": memory}


def timeline(bars):
    sections = []
    history = []
    for i, b in enumerate(bars):
        if i and b["section"] == bars[i - 1]["section"]:
            continue
        role = canon(b["section"])
        p = probabilities(history)["memory"]
        sections.append(
            {
                "bar": i,
                "seconds": b["start"],
                "source": b["section"],
                "mapped": role,
                "visit": 1 + history.count(role),
                "expected": ROLES[int(p.argmax())],
                "uncertainty_bits": round(float(-p @ np.log2(p)), 4),
                "surprise_bits": round(float(-np.log2(p[ROLES.index(role)])), 4),
            }
        )
        history.append(role)
    return sections
