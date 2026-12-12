"""Phrase memory. All next-note distributions condition on a completed past and a prefix."""

import json
from functools import lru_cache
from pathlib import Path

import numpy as np

PRIOR = Path(__file__).resolve().parents[2] / "assets" / "intervals.json"


def steps(keys):
    return np.clip(np.diff(keys), -12, 12).astype(int)


@lru_cache(maxsize=1)
def corpus():
    return json.loads(PRIOR.read_text())["counts"]


def prior(prefix, counts=None):
    """Back off rare interval contexts and keep every outcome possible."""
    counts = corpus() if counts is None else counts
    p = np.full(25, 1 / 25)
    tail = steps(prefix)
    for k in range(min(2, len(tail)) + 1):
        key = ",".join(map(str, tail[len(tail) - k :]))
        if key in counts:
            hits = np.array(counts[key], float)
            p = (hits + 40 * p) / (hits.sum() + 40)
    return p


def predict(prefix, earlier, counts=None):
    """Adapt a generic step prior to repeated *within-statement* contexts, across registers."""
    p = prior(prefix, counts)
    if not len(prefix):
        raise ValueError("Need a first pitch")
    sequences = [tuple(steps(phrase)) for phrase in earlier]
    for order in range(1, min(4, len(prefix)) + 1):
        # Match relative pitches and phrase phase. Never count a transition across a gap.
        tail = tuple(steps(prefix[-order:]))
        evidence = np.zeros(25)
        for seq in sequences:
            for j in range(order, len(seq) + 1):
                if tail == seq[j - order : j - 1]:
                    weight = 1.0 if j == len(prefix) else 0.3
                    evidence[seq[j - 1] + 12] += weight
        mass = 10 if order == 1 else 2
        p = (evidence + mass * p) / (evidence.sum() + mass)
    return p


def describe(p, interval):
    if abs(interval) > 12:
        raise ValueError("Choose one of the interval bins")
    return {
        "mode_step": int(np.argmax(p)) - 12,
        "uncertainty_bits": round(float(-p @ np.log2(p)), 4),
        "step": int(interval),
        "surprise_bits": round(float(-np.log2(p[interval + 12])), 4),
    }


def signature(keys, onsets):
    """Comparable dimensions for a fixed count of melodic attacks, with tempo-normalized IOIs."""
    pitch = np.asarray(keys, float)
    time = np.asarray(onsets, float)
    gaps = np.diff(time)
    if len(pitch) < 2 or len(time) != len(pitch) or np.any(gaps <= 0):
        raise ValueError("Need ordered pitches and attacks")
    return np.concatenate(
        [pitch, np.diff(pitch), np.log2(gaps / np.median(gaps)), time - time[0]]
    )


def similarities(q, prior_phrases):
    """Query one fixed-size prefix against earlier fingerprints. Return one score per candidate."""
    n = (len(q) + 2) // 4
    d = np.abs(np.asarray(prior_phrases) - q)
    if d.ndim != 2 or d.shape[1] != 4 * n - 2:
        raise ValueError("Use equally sized prefixes")
    pitch, interval, gaps, grid = np.split(d, [n, 2 * n - 1, 3 * n - 2], axis=1)
    literal = np.mean((pitch == 0) & (grid < 1e-5), axis=1)
    rhythm = np.exp(-gaps).mean(1)
    contour = np.exp(-interval / 2).mean(1)
    relative = 0.68 * contour + 0.32 * rhythm
    hybrid = 0.75 * relative + 0.25 * np.exp(-pitch / 3).mean(1)
    return {
        "literal": literal,
        "rhythm": rhythm,
        "interval": contour,
        "relative": relative,
        "hybrid": hybrid,
    }


def relation(keys, onsets, other, times):
    """Describe the change after finding a match. Labels are compositional hypotheses."""
    a = np.array(keys)
    b = np.array(other)
    result = []
    if np.array_equal(a, b):
        result.append("same pitches")
    elif np.all(np.diff(a) == np.diff(b)):
        result.append("transposition")
    elif np.all(np.diff(a) == -np.diff(b)):
        result.append("inverted intervals")
    elif np.all(np.diff(a) == np.diff(b[::-1])):
        result.append("retrograde")
    elif np.array_equal(a[:-1], b[:-1]):
        result.append("new last note")
    else:
        result.append("varied contour")
    ratio = np.diff(times) / np.diff(onsets)
    if np.ptp(ratio) < 0.08:
        result.append(
            "compression"
            if ratio.mean() < 0.9
            else "expansion"
            if ratio.mean() > 1.1
            else "same rhythm"
        )
    else:
        result.append("rhythm varied")
    return result


def recall(current, history):
    """Read only the first shared notes of a return. Expose the closest source and the change."""
    keys, times = current
    eligible = [
        (i, a, b) for i, (a, b) in enumerate(history) if min(len(a), len(keys)) >= 3
    ]
    if not eligible:
        return None
    # Prefer longer comparisons if available. Shorter quotes remain in the anticipation model.
    n = min(len(keys), 8, max(len(a) for _, a, _ in eligible))
    pool = [(i, a, b) for i, a, b in eligible if len(a) >= n]
    scores = similarities(
        signature(keys[:n], times[:n]), [signature(a[:n], b[:n]) for _, a, b in pool]
    )
    best = int(np.argmax(scores["hybrid"]))
    i, a, b = pool[best]
    return {
        "earlier_index": i,
        "notes_compared": n,
        "candidates": len(pool),
        "similarity": {k: round(float(v[best]), 4) for k, v in scores.items()},
        "change": relation(a[:n], b[:n], keys[:n], times[:n]),
        "extra_notes": len(keys) - n,
    }


def recognized(keys, ticks, past):
    """Require a previously heard opening. Only the observed prefix and completed history may vote."""
    n = len(keys)
    if n < 3:
        return False
    for pitches, attacks in past:
        if len(pitches) <= n:
            continue
        if not np.array_equal(np.diff(keys), np.diff(pitches[:n])):
            continue
        ratio = np.diff(ticks) / np.diff(attacks[:n])
        if np.all(ratio > 0) and ratio.max() / ratio.min() <= 1.25:
            return True
    return False
