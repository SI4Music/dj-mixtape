"""Relative, time-varying musical activation from decoded audio. One estimate every 500 ms."""

import itertools
from pathlib import Path

import numpy as np
from scipy import fft, ndimage, signal

from .source import load

MODEL = Path(__file__).resolve().parents[2] / "bench/arc/results/activation.json"
NAMES = [
    "level",
    "sub",
    "bass",
    "low_mid",
    "middle",
    "presence",
    "brilliance",
    "air",
    "centroid",
    "flatness",
    "flux",
    "attack",
    "sustain",
    "chroma_change",
    "third_balance",
    "wideband_spread",
]


def db(z):
    return 10 * np.log10(np.maximum(z, 1e-10))


def standard(y):
    z = np.clip(y, *np.percentile(y, [2, 98], axis=0))
    return np.clip((z - z.mean(axis=0)) / np.maximum(z.std(axis=0), 1e-5), -3, 3)


def features(x, sr):
    if x.ndim == 2:
        x = x.mean(1)
    if len(x) < 8 * sr or not np.isfinite(x).all() or sr < 16000:
        raise ValueError(
            "Use finite audio lasting at least eight seconds at 16 kHz or above"
        )
    y = signal.resample_poly(x.astype("float32", copy=False), 16000, sr)
    # Eight short STFT frames per half-second. Keep the recording clock.
    n = len(y) // 8000
    starts = np.lib.stride_tricks.sliding_window_view(np.pad(y, (524, 524)), 2048)[
        ::1000
    ][: n * 8]
    power = (
        np.abs(fft.rfft(starts * np.hanning(2048).astype("float32"), axis=1)) ** 2
        / 2048**2
    )
    freq = fft.rfftfreq(2048, 1 / 16000)

    def avg(z):
        return z.reshape((n, 8, *z.shape[1:])).mean(1)

    bands = [28, 80, 170, 380, 900, 2200, 4500, 7980]
    total = power.sum(1)
    level = db(avg(total))
    parts = [
        db(avg(power[:, (freq >= a) & (freq < b)].sum(1)))
        for a, b in itertools.pairwise(bands)
    ]
    centre = avg(power @ freq / (total + 1e-10))
    flat = avg(db(power + 1e-11).mean(1) - db(total / power.shape[1]))
    mag = np.sqrt(power)
    norm = mag / (mag.sum(1, keepdims=True) + 1e-7)
    flux = avg(np.maximum(0, np.diff(norm, axis=0, prepend=norm[:1])).sum(1))
    attack = avg(np.maximum(0, np.diff(db(total), prepend=db(total[:1]))))
    sustain = db(np.max(total.reshape(n, 8), 1)) - level
    idx = (freq > 115) & (freq < 2300)
    pitch = np.rint(69 + 12 * np.log2(freq[idx] / 440)).astype(int) % 12
    chroma = avg(mag[:, idx]) @ np.eye(12)[pitch]
    chroma = chroma / (np.linalg.norm(chroma, axis=1, keepdims=True) + 1e-8)
    change = 1 - (chroma * np.vstack((chroma[0], chroma[:-1]))).sum(1)
    # A coarse harmonic descriptor, never a lyric or key decision.
    root = chroma + np.roll(chroma, -7, axis=1)
    third = (root + np.roll(chroma, -4, axis=1)).max(1) - (
        root + np.roll(chroma, -3, axis=1)
    ).max(1)
    spread = avg(
        np.sqrt(
            np.maximum(
                0,
                power @ (freq**2) / (total + 1e-10)
                - (power @ freq / (total + 1e-10)) ** 2,
            )
        )
    )
    return np.stack(
        [level, *parts, centre, flat, flux, attack, sustain, change, third, spread], 1
    )


def design(x):
    # Dynamic range winsorization and normalization are within a complete song.
    fast = ndimage.gaussian_filter1d(standard(x), 3.0, axis=0)
    broad = ndimage.gaussian_filter1d(standard(x), 12.0, axis=0)
    return np.column_stack([fast, broad, fast - broad])


def predict(x, model=None):
    model = load(MODEL) if model is None else model
    if model["features"] != NAMES or model["schema"] != "drill-trajectory-1":
        raise ValueError("Unexpected feature model")
    return design(x) @ np.array(model["arousal"])
