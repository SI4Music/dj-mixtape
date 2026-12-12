"""Gain-invariant, short-window descriptions for paired musical judgments."""

from functools import lru_cache

import numpy as np
from scipy.fft import irfft, rfft
from scipy.signal import resample_poly

RATE = 12000
SECONDS = 5
RHYTHM = ("pulse", "cycle", "bass_loop", "top_loop", "accent", "spacing", "lock")
PITCH = (
    "pitch_focus",
    "scale_focus",
    "note_turn",
    "pitch_return",
    "tonal_contrast",
    "semitone",
)
TEXTURE = (
    "timbre_turn",
    "timbre_return",
    "envelope",
    "body",
    "presence",
    "air",
    "flatness",
)
FIELDS = RHYTHM + PITCH + TEXTURE


def mono5(samples, sr):
    x = np.asarray(samples, dtype=np.float32)
    if x.ndim == 2:
        x = x.mean(1)
    if x.ndim != 1 or sr < RATE or len(x) < sr * SECONDS or not np.isfinite(x).all():
        raise ValueError(
            "Supply at least five seconds of finite audio at 12 kHz or above"
        )
    start = (len(x) - sr * SECONDS) // 2
    y = resample_poly(x[start : start + sr * SECONDS], RATE, sr)
    y -= y.mean()
    rms = float(np.sqrt(np.mean(y * y)))
    if rms < 1e-7:
        raise ValueError("Silent excerpt")
    return y / rms


def _period(v):
    # Integration over 100 ms frames every 12.5 ms. Normalize once at lag zero.
    v = v - v.mean()
    auto = irfft(abs(rfft(v, 2 * len(v))) ** 2)
    return auto[: len(v)] / max(auto[0], 1e-8)


def _recurrence(x):
    # Cosine recurrence of the spectrum after removing persistent components.
    z = x / (np.linalg.norm(x, axis=1, keepdims=True) + 1e-8)
    change = 1 - (z[4:] * z[:-4]).sum(1).mean()
    z = z - z.mean(0)
    a = irfft((abs(rfft(z, 2 * len(z), axis=0)) ** 2).sum(1))
    return change, a[10:71].max() / max(a[0], 1e-8)


@lru_cache(None)
def _filters():
    f = np.arange(601) * 10
    use = (f >= 100) & (f < 2600)
    pitch = np.log2(np.maximum(f, 1) / 440) * 12
    chroma = np.eye(12)[np.rint(pitch).astype(int) % 12] * use[:, None]
    band = np.eye(25)[np.digitize(f, np.geomspace(55, 5450, 24))]
    return (
        np.hanning(1200).astype("float32"),
        chroma.astype("float32"),
        band.astype("float32"),
    )


def describe(samples, sr):
    y = mono5(samples, sr)
    win, chroma, band = _filters()
    spec = abs(rfft(np.lib.stride_tricks.sliding_window_view(y, 1200)[::150] * win))
    # Aggregate logarithmic bands before detecting positive spectral flux.
    bands = np.sqrt((spec * spec) @ band)
    normalized = np.log1p(8 * bands / (bands.mean(0) + 1.0))
    attack = np.maximum(np.diff(normalized, axis=0), 0)
    low = attack[:, :7].mean(1)
    top = attack[:, 16:].mean(1)
    envelope = attack.mean(1)
    corr = _period(envelope)
    peaks = (envelope[1:-1] > envelope[2:]) & (envelope[1:-1] >= envelope[:-2])
    peaks &= envelope[1:-1] > envelope.mean() + 0.65 * envelope.std()
    rhythm = [
        corr[23:72].max(),
        corr[72:239].max(),
        _period(low)[23:239].max(),
        _period(top)[23:239].max(),
        envelope.std() / (envelope.mean() + 1e-6),
        peaks.sum() / SECONDS,
        ((low - low.mean()) * (top - top.mean())).mean()
        / (low.std() * top.std() + 1e-6),
    ]
    # Tuning evidence from locally prominent peaks in frames sampled at 20 Hz.
    mag = spec[::4]
    contrast = np.maximum(
        mag - (np.roll(mag, 2, axis=1) + np.roll(mag, -2, axis=1)) * 0.5, 0
    )
    notes = (contrast**1.5) @ chroma
    notes /= notes.sum(1, keepdims=True) + 1e-7
    note_turn, pitch_return = _recurrence(notes)
    pitch = [
        np.linalg.norm(notes, axis=1).mean(),
        np.linalg.norm(notes.mean(0)),
        note_turn,
        pitch_return,
        contrast[:, 10:260].sum() / (mag[:, 10:260].sum() + 1e-7),
        (notes * np.roll(notes, 1, axis=1)).sum(1).mean(),
    ]
    timbre = _recurrence(bands[::4] ** 0.5)
    total = np.linalg.norm(bands, axis=1)
    power = (mag * mag).mean(0)
    power /= power.sum() + 1e-7
    texture = [
        *timbre,
        total.std() / (total.mean() + 1e-6),
        power[3:16].sum(),
        power[80:260].sum(),
        power[260:550].sum(),
        np.exp(np.log(mag + 1e-5).mean(1)).mean() / (mag.mean() + 1e-5),
    ]
    return {k: round(float(v), 7) for k, v in zip(FIELDS, rhythm + pitch + texture)}
