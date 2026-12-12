"""Look for earlier audible material over seconds and bars, independently of chart labels."""

import numpy as np
from scipy import fft, signal


def norm(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)


def fingerprints(x, sr, edges):
    """Average short-time chroma and log band shape within each complete time cell."""
    if sr != 12000:
        x = signal.resample_poly(x, 12000, sr)
    if (
        len(x) < 2400
        or np.any(np.diff(edges) < 0.10)
        or edges[0] < 0
        or edges[-1] > len(x) / 12000 + 0.01
    ):
        raise ValueError("Need at least 100 ms per cell on a valid recording")
    frames = np.lib.stride_tricks.sliding_window_view(x, 2400)[::600]
    freq = 5 * np.arange(1, 1201)
    bins = np.rint(69 + 12 * np.log2(freq / 440)).astype(int) % 12
    harmonic = np.eye(12)[bins] * ((freq >= 80) & (freq <= 2600))[:, None]
    band = np.eye(16)[np.digitize(freq, np.geomspace(65, 5500, 15))]
    bank = np.hstack([harmonic, band]).astype("float32")
    taper = np.hanning(2400).astype("float32")
    v = np.vstack(
        [
            np.abs(fft.rfft(frames[j : j + 500] * taper, axis=1)[:, 1:]) @ bank
            for j in range(0, len(frames), 500)
        ]
    )
    boundary = np.searchsorted(0.1 + np.arange(len(v)) * 0.05, edges)
    boundary[0] = max(0, min(boundary[0], len(v) - 1))
    boundary[-1] = min(len(v), max(boundary[-1], boundary[-2] + 1))
    if np.min(np.diff(boundary)) <= 0:
        raise ValueError("Cell outside the frame centers")
    a = (
        np.diff(
            np.vstack([np.zeros(v.shape[1]), v.cumsum(0, dtype=float)])[boundary],
            axis=0,
        )
        / np.diff(boundary)[:, None]
    )
    power = a[:, 12:].sum(1)
    if power.max() <= 1e-6:
        raise ValueError("Silent recording")
    floor = power.max() * 1e-5
    parts = []
    for y in [a[:, :12], a[:, 12:]]:
        z = np.log(y + floor)
        z -= z.mean(1, keepdims=True)
        parts.append(norm(z - np.median(z, axis=0)))
    features = np.hstack(parts) / np.sqrt(2)
    features[power < power.max() * 0.003] = 0
    return features


def trace(features, span, separation):
    """Best completed distant predecessor for every full window. Compare ordered and pooled views."""
    if len(features) < span + separation or separation < span:
        return []
    sim = features @ features.T
    length = len(features) - span + 1
    diag = sum(sim[j : j + length, j : j + length] for j in range(span)) / span
    pool = np.lib.stride_tricks.sliding_window_view(features, span, axis=0).mean(-1)
    pooled = norm(pool) @ norm(pool).T
    support = (
        np.convolve(
            (np.linalg.norm(features, axis=1) > 0.01).astype(int),
            np.ones(span),
            "valid",
        )
        >= span * 0.75
    )
    rows = []
    for j in range(separation, length):
        ix = np.flatnonzero(support[: j - separation + 1])
        if not support[j] or not len(ix):
            continue
        best = ix[np.argmax(diag[j, ix])]
        rows.append(
            {
                "start": j,
                "source": int(best),
                "ordered": float(diag[j, best]),
                "pooled": float(np.max(pooled[j, ix])),
                "background": float(np.median(diag[j, ix])),
            }
        )
    return rows


def landmarks(bars, mix, sr):
    if len(bars) < 24:
        return []
    edges = np.r_[[b["start"] for b in bars], bars[-1]["end"]]
    # This retrospective audio comparison uses the complete recording's spectral center.
    edges = np.interp(np.arange(0, len(bars) + 0.01, 0.5), np.arange(len(edges)), edges)
    feat = fingerprints(mix, sr, edges)
    output = []
    for span in (4, 8, 16):
        rows = trace(feat, 2 * span, 2 * max(16, span))
        kept = []
        for r in sorted(rows, key=lambda r: -r["ordered"]):
            j = r["start"]
            if any(abs(j - i) < 2 * span for i in kept):
                continue
            kept.append(j)
            output.append(
                {
                    "bars": span,
                    "start_s": round(float(edges[j]), 3),
                    "previous_s": round(float(edges[r["source"]]), 3),
                    "similarity": round(r["ordered"], 4),
                    "typical": round(r["background"], 4),
                }
            )
            if len(kept) == 4:
                break
    return output
