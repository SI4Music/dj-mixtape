"""Signal evidence from a decoded print, independent of names, vote totals and MIDI notes."""

import numpy as np
from scipy import signal

from .source import SR, db, energies


def centres(doc):
    n = doc["frames"] / SR
    if n < 30:
        raise ValueError("A full music-model window needs 30 seconds")
    if n < 162:
        return list(np.linspace(15, n - 15, 3))
    return [
        0.17 * n,
        float(np.clip(doc["bars"][doc["hook"]]["start"] + 5, 0.36 * n, 0.62 * n)),
        0.80 * n,
    ]


def pulses(doc, x):
    bars = doc["bars"]
    # Inspect the sub contour and bright transients on the same local sixteenth clock.
    edges = np.rint(
        np.r_[
            np.concatenate([np.linspace(b["start"], b["end"], 17)[:-1] for b in bars]),
            bars[-1]["end"],
        ]
        * SR
    ).astype(int)

    def band(lo, hi):
        sos = signal.butter(2, [lo, hi], "bandpass", fs=SR, output="sos")
        y = signal.sosfilt(sos.astype("float32"), x)
        v = energies(y, edges).reshape(-1, 16)
        return v / max(np.quantile(v, 0.90), 1e-6)

    bass = band(35, 115)
    top = band(4800, 10300)

    def rises(z):
        return np.maximum(0, z - 0.75 * np.roll(z, 1, 1))

    pulse = rises(bass) + 0.4 * rises(top)
    pat = np.concatenate([bass, rises(top)], axis=1)
    pat -= pat.mean(1, keepdims=True)
    pat /= np.maximum(np.linalg.norm(pat, axis=1, keepdims=True), 1e-6)
    sim = np.r_[0.0, 0.0, (pat[2:] * pat[:-2]).sum(1)]
    low = db(bass.mean(1))
    dynamic = np.percentile(pulse, 90, axis=1) - np.percentile(pulse, 25, axis=1)
    return sim, low, dynamic


def vocal(x, lead):
    # Estimate the common dry vocal in the master by a robust per-song transfer gain.
    # Effects and non-linear master processing remain in the residual.
    sr = 11025

    def speech(y):
        z = signal.resample_poly(y, 1, 4)
        sos = signal.butter(2, [950, 4400], fs=sr, output="sos", btype="bandpass")
        return signal.sosfilt(sos.astype("float32"), z)

    y, v = map(speech, (x, lead))
    hop = round(0.05 * sr)

    def frames(a):
        return a[: len(a) // hop * hop].reshape(-1, hop)

    v, y = map(frames, (v, y))
    p = np.mean(v * v, 1)
    active = p > max(np.percentile(p, 65), 1e-7)
    if active.sum() < 20:
        raise ValueError("Not enough audible vocal")
    coef = np.mean(v * y, 1) / (1e-10 + p)
    gain = float(np.median(coef[active]))
    residual = y - gain * v
    ratio = 10 * np.log10((gain**2 * p + 1e-11) / (np.mean(residual**2, 1) + 1e-11))
    time = (np.arange(len(p)) + 0.5) * hop / sr
    return gain, time[active], ratio[active]


def longest(samples):
    if not len(samples):
        return 0
    points = np.flatnonzero(np.diff(np.r_[False, samples, False]))
    return int(max(points[1::2] - points[::2], default=0))


def scan(doc, music, lead):
    if (
        music.shape != (doc["frames"], 2)
        or lead.shape != (doc["frames"],)
        or not np.isfinite(music).all()
    ):
        raise ValueError("Wrong audio format or nonfinite samples")
    x = music.mean(1)
    gain, times, vcr = vocal(x, lead)
    sim, low, dynamic = pulses(doc, x)
    bars = doc["bars"]
    regions = []
    bt = np.array([b["start"] for b in bars])
    for start in range(0, len(bars), 4):
        stop = min(len(bars), start + 4)
        a, z = bt[start], bars[stop - 1]["end"]
        v = vcr[(times >= a) & (times < z)]
        regions.append(
            {
                "bar": start,
                "stop": stop,
                "time": float(a),
                "voice_db": None if len(v) < 6 else round(float(np.median(v)), 3),
                "pulse": round(float(np.mean(dynamic[start:stop])), 4),
                "repeat": round(float(np.median(sim[start:stop])), 4),
                "low_db": round(float(np.median(low[start:stop])), 2),
            }
        )
    windows = []
    for c in centres(doc):
        local = (bt >= c - 15) & (bt < c + 15)
        v = vcr[(times >= c - 15) & (times < c + 15)]
        windows.append(
            {
                "centre": c,
                "voice_db": round(float(np.median(v)), 3) if len(v) > 6 else None,
                "pulse": round(float(np.median(dynamic[local])), 4),
                "repeat": round(float(np.median(sim[local])), 4),
                "low_db": round(float(np.median(low[local])), 3),
            }
        )
    # Screen several lags for a sustained return of the same contour. Single hits are not proof of a loop.
    loops = []
    for i in range(0, len(bars) - 11, 2):
        value = float(np.median(sim[i + 2 : i + 12]))
        if np.median(low[i : i + 12]) > -18 and value > 0.55:
            loops.append(
                {"bar": i, "second": float(bt[i]), "similarity": round(value, 4)}
            )
    return {
        "lead_gain": round(gain, 5),
        "vocal_db": round(float(np.median(vcr)), 3),
        "voice_floor_db": round(float(np.percentile(vcr, 15)), 3),
        "mono_loss_db": round(
            float(
                db(np.linalg.norm(music) / max(1e-7, np.linalg.norm(x) * np.sqrt(2)))
            ),
            3,
        ),
        "bass_gap_bars": longest(low < -22),
        "repeat_risks": sorted(loops, key=lambda x: -x["similarity"])[:5],
        "windows": windows,
        "regions": regions,
    }
