"""Locate recurrent vocal calls on a local musical clock and recover their pitch contour."""

import itertools

import numpy as np
from scipy import signal

from .source import NOTES, SR, digest, load, read, save


def name(k):
    return NOTES[k % 12] + str(k // 12 - 1)


def pitch_track(v):
    """20 ms samples of normalized autocorrelation. Reject noisy and very quiet frames."""
    rate = SR // 4
    x = signal.resample_poly(v, 1, 4)
    x = signal.sosfilt(
        signal.butter(2, [78, 1500], fs=rate, btype="bandpass", output="sos"), x
    )
    step = round(rate * 0.02)
    size = round(0.060 * rate)
    z = np.lib.stride_tricks.sliding_window_view(x, size)[::step]
    freq = []
    weights = []
    edge = np.hanning(size) ** 0.5
    lag = np.arange(round(rate / 710), round(rate / 76))
    for a in range(0, len(z), 1024):
        block = z[a : a + 1024]
        y = (block - block.mean(1, keepdims=True)) * edge
        c = np.fft.irfft(np.abs(np.fft.rfft(y, n=2048)) ** 2)
        power = c[:, 0].copy()
        c /= np.maximum(power[:, None], 1.0e-9)
        v = c[:, lag]
        peaks = (v >= c[:, lag - 1]) & (v > c[:, lag + 1])
        k = lag[np.argmax(np.where(peaks, v, -2), axis=1)]
        i = np.arange(len(y))
        r = c[i, k]
        off = (
            0.5
            * (c[i, k + 1] - c[i, k - 1])
            / np.maximum(2 * r - c[i, k + 1] - c[i, k - 1], 1.0e-8)
        )
        f = rate / (k + np.clip(off, -0.5, 0.5))
        w = np.clip((r - 0.55) / 0.33, 0, 1) ** 0.65 * np.clip(
            (np.sqrt(power / size) - 0.007) / 0.032, 0, 1
        )
        freq.extend(69 + 12 * np.log2(f / 440))
        weights.extend(w)
    return (
        (np.arange(len(freq)) * step + size * 0.5) / rate,
        np.asarray(freq),
        np.asarray(weights),
    )


def cells(v, bars):
    ts, notes, w = pitch_track(v)
    edges = np.concatenate(
        [np.linspace(b["start"], b["end"], 9)[:-1] for b in bars] + [[bars[-1]["end"]]]
    )
    pos = np.searchsorted(ts, edges)
    chroma = np.zeros((len(edges) - 1, 12))
    keys = []
    for i, (a, b) in enumerate(itertools.pairwise(pos)):
        k = notes[a:b]
        score = w[a:b]
        if len(k) == 0 or score.mean() < 0.22:
            keys.append(None)
            continue
        cents = ((np.arange(12)[:, None] - k[None, :] + 6) % 12) - 6
        vec = np.exp(-0.5 * (cents / 0.52) ** 2) @ score
        p = int(np.argmax(vec))
        support = np.abs(cents[p]) < 0.90
        if not support.any():
            keys.append(None)
            continue
        key = p + 12 * round((np.median(k[support]) - p) / 12)
        keys.append(key)
        chroma[i] = (
            vec / max(1.0e-7, np.linalg.norm(vec)) * min(score.mean() * 1.7, 1.0)
        )
    return chroma, keys


def recurring(chroma, span=4, anchor=None):
    """Score entire call windows for melodic recurrence, retaining the sign of key changes."""
    n = len(chroma) // 8 - span + 1
    if n < 1:
        raise ValueError("Need at least four complete bars")
    if anchor is not None and not 0 <= anchor < n:
        raise ValueError("Select the first bar of a full call")
    width = span * 8
    windows = np.stack([chroma[8 * i : 8 * i + width] for i in range(n)])
    flat = windows.reshape(n, -1)
    strengths = np.linalg.norm(flat, axis=1)
    candidates = range(n) if anchor is None else [anchor]
    best = np.zeros((len(candidates), n))
    trans = np.zeros_like(best, dtype=int)
    for shift in [0, 1, -1, 2, -2, 3, -3, 4, -4, 5, -5, 6]:
        alt = np.roll(windows[list(candidates)], shift, axis=2).reshape(
            len(candidates), -1
        )
        sim = (alt @ flat.T) / np.maximum(
            strengths[list(candidates), None] * strengths[None, :], 1.0e-10
        )
        valid = sim > best
        best[valid] = sim[valid]
        trans[valid] = shift
    matches = []
    for ri, idx in enumerate(candidates):
        if strengths[idx] ** 2 < width * 0.29:
            continue
        hits = []
        for k in np.argsort(-best[ri]):
            value = best[ri, k]
            if value < 0.57:
                break
            if strengths[k] ** 2 < width * 0.26 or any(
                abs(k - r["bar"]) < span for r in hits
            ):
                continue
            hits.append(
                {
                    "bar": int(k),
                    "shift": int(trans[ri, k]),
                    "similarity": round(float(value), 5),
                }
            )
        diversity = len(
            {np.argmax(frame) for frame in windows[idx] if frame.max() > 0.3}
        )
        if diversity < 3:
            continue
        priority = sum(
            max(0, v["similarity"] - 0.54) ** 1.2 for v in hits[1:]
        ) + 0.015 * min(7, diversity)
        matches.append(
            {
                "anchor": int(idx),
                "instances": sorted(hits, key=lambda x: x["bar"]),
                "priority": round(priority, 5),
            }
        )
    return sorted(matches, key=lambda m: -m["priority"])


def consensus(chroma, keys, match):
    parts = [
        np.roll(chroma[8 * hit["bar"] : 8 * hit["bar"] + 32], -hit["shift"], axis=1)
        for hit in match["instances"]
    ]
    out = []
    for i, v in enumerate(np.mean(parts, axis=0)):
        p = int(v.argmax())
        if v[p] < 0.31:
            out.append(None)
            continue
        # Choose register from the measured vocal, then smooth octave slips.
        choices = [
            keys[8 * h["bar"] + i] - h["shift"]
            for h in match["instances"]
            if keys[8 * h["bar"] + i] is not None
        ]
        register = np.median(choices) if choices else 64.0
        key = p + round((register - p) / 12) * 12
        prev = next((n for n in reversed(out) if n is not None), None)
        if prev is not None and abs(key - prev) > 8:
            key += 12 if key < prev else -12
        out.append(int(key))
    return out


def best_cell(seq):
    """Choose an identifiable 3–5 note cell. Reward motion followed by a held tone."""
    options = []
    for i, k in enumerate(seq):
        if k is None or (i and k == seq[i - 1]):
            continue
        notes = []
        for j, v in enumerate(seq[i : i + 12]):
            if v is None:
                if j and seq[i + j - 1] is None:
                    break
                continue
            if notes and v == notes[-1]["key"]:
                continue
            notes.append({"key": v, "eighth": j})
            if len(notes) >= 3:
                intervals = np.diff([p["key"] for p in notes])
                if max(abs(intervals)) > 7 or len({n["key"] for n in notes}) < 3:
                    continue
                held = i + j + 1 < len(seq) and seq[i + j + 1] == v
                rank = (
                    0.18 * len(notes)
                    + 0.17 * len({n["key"] for n in notes})
                    + 0.26 * held
                    - 0.11 * np.sum(abs(intervals) > 4)
                    - 0.025 * j
                    - 0.012 * i
                )
                options.append((rank, i, notes.copy()))
            if len(notes) == 5:
                break
    if not options:
        return None
    _, start, notes = max(options, key=lambda v: v[0])
    return {
        "offset_eighth": start,
        "notes": notes,
        "names": [name(p["key"]) for p in notes],
    }


def analyze(doc, voice, anchor=None):
    chroma, keys = cells(voice, doc["bars"])
    choices = recurring(chroma, anchor=anchor)
    if not choices:
        if anchor is not None:
            raise ValueError("No stable melodic contour at that anchor")
        return {
            "status": "insufficient pitch evidence",
            "instances": [],
            "motif": None,
            "alternatives": [],
            "bar_pitches": [keys[i : i + 8] for i in range(0, len(keys), 8)],
        }
    top = choices[0]
    contour = consensus(chroma, keys, top)
    motif = best_cell(contour)
    hits = top["instances"]
    status = "repeated" if len(hits) >= 2 and motif else "single or ambiguous"
    return {
        "status": status,
        "anchor": top["anchor"],
        "instances": hits,
        "consensus": contour,
        "motif": motif,
        "alternatives": [
            {"anchor": r["anchor"], "rank": r["priority"], "hits": len(r["instances"])}
            for r in choices[:8]
        ],
        "bar_pitches": [keys[i : i + 8] for i in range(0, len(keys), 8)],
    }


def inspect(brief, session, out, anchor=None):
    if out.exists():
        raise FileExistsError("Use a new map path")
    if digest(brief) != load(session / "receipt.json")["brief_sha256"]:
        raise ValueError("Wrong session brief")
    p = load(brief)
    v = read(session / "lead.wav", True)
    if len(v) != p["frames"]:
        raise ValueError("Check the vocal timebase")
    record = analyze(p, v, anchor)
    record.update(
        schema="vocal-map-1",
        brief=digest(brief),
        lead=digest(session / "lead.wav"),
        clock_flags=p["clock"]["flags"],
    )
    save(out, record)
    return {k: record[k] for k in ("status", "instances", "motif")}
