"""Parallel returns from the selected performance. All coordinates are samples on its clock."""

import numpy as np
from scipy import ndimage, signal
from scipy.fft import irfft, rfft

from .sound import add, window
from .source import SR, F, filt, rms

SOURCES = {
    "double": "lead",
    "echo": "lead",
    "bloom": "lead",
    "glass": "bed",
    "room": "snare",
    "brush": "snare",
    "grit": "sub",
}
WET = tuple(SOURCES)


def n(t):
    return round(t * SR)


def amp(d):
    return 10 ** (d / 20)


def band(x, lo, hi):
    return filt(filt(x, lo, "highpass"), hi)


def follow(lead):
    """Look a few ms ahead. Hold through brief consonant gaps, then release."""
    x = band(lead.mean(1), 1250, 4900)
    block = 441
    env = np.sqrt(np.mean(np.pad(x, (0, (-len(x)) % block)).reshape(-1, block) ** 2, 1))
    ref = max(np.percentile(env, 89), 0.006)
    env = np.clip((env / ref - 0.085) / 0.70, 0, 1)
    delayed = ndimage.maximum_filter1d(env, 7, origin=2)
    release = signal.lfilter([0.145], [1, -0.855], delayed)
    env = ndimage.gaussian_filter1d(np.maximum(delayed, release), 1.25)
    return np.interp(np.arange(len(x)), np.arange(len(env)) * block, env).astype(F)


def diffuse(x, decay, rng):
    """Different early reflections and late fields in each ear."""
    field = []
    t = np.arange(n(decay), dtype=F) / SR
    for ch in range(2):
        h = band(rng.standard_normal(len(t), dtype=F), 280, 6800)
        h *= np.exp(-6.91 * t / decay) * np.clip((t - 0.013) * 70, 0, 1)
        h *= 0.82 / np.linalg.norm(h)
        for d, g in ((0.009, 0.37), (0.016, -0.26), (0.033, 0.23), (0.046, 0.20)):
            h[n(d + ch * 0.002 + rng.uniform(0, 0.002))] += g
        field.append(signal.fftconvolve(x, h))
    return np.column_stack(field).astype(F)


def freeze(x, size, rng):
    """Hold the magnitude of the donor, decorating upper partials an octave up."""
    length = len(x)
    mag = abs(rfft(x * np.hanning(length)))
    mag[::2] += 0.34 * mag[: len(mag[::2])]
    frame = np.hanning(length)
    held = np.zeros((size + length * 2, 2), F)
    for ch in range(2):
        for i in range(0, size + length, length // 4):
            z = irfft(mag * np.exp(2j * np.pi * rng.random(len(mag))), n=length)
            held[i : i + length, ch] += z * frame
    return band(held[length : length + size], 300, 8900)


def double(x):
    """Simulated ADT. Varying delay moves each read head by about six cents."""
    idx = np.arange(len(x))
    wet = []
    for delay, rate, phase in [(0.017, 0.61, 0.8), (0.026, 0.51, 3.4)]:
        pos = idx - SR * (
            delay + 0.00092 * np.sin((2 * np.pi * rate / SR) * idx + phase)
        )
        wet.append(np.interp(pos, idx, x, left=0))
    return np.array(wet, F).T


def grit(x):
    """Asymmetric parallel distortion. Remove linear feed and reject deep bass."""
    up = signal.resample_poly(x, 3, 1)
    shaped = np.tanh(6 * up + 0.32) - np.tanh(0.32) - 2.1 * up
    return filt(band(signal.resample_poly(shaped, 1, 3), 116, 1400), 116, "highpass", 4)


def make(e, source, beat):
    kind = e["bus"]
    size = n(e["end"]) - n(e["start"])
    rng = np.random.default_rng(e["seed"])
    donor = kind in ("bloom", "glass", "echo", "brush")
    j = n(e["source_at"]) if donor else n(e["start"])
    length = n(e["take"]) if donor else size
    x = source[j : j + length]
    if x.ndim == 2:
        x = x.mean(1)
    x = x * window(len(x), 0.007 if donor else 0.022, 0.028 if donor else 0.046)
    y = np.zeros((size, 2), F)
    if rms(x) < 0.00035:
        return y
    if kind == "double":
        y = double(band(x, 240, 6500))
    elif kind == "echo":
        z = band(x, 290, 5300)
        for k in range(4):
            idx = np.arange(len(z))
            z = filt(np.tanh(3.1 * z) / 3.1, 4800 - 790 * k)
            z = np.interp(
                idx + 0.0007 * SR * np.sin(idx * 4.7 / SR + k), idx, z, right=0, left=0
            ).astype(F)
            add(y, n(k * beat * 0.75), z, 0.61**k, (-1) ** k * e["pan"])
    elif kind == "bloom":
        z = diffuse(band(x, 270, 6100)[::-1], min(3.5, size / SR * 1.8), rng)[::-1]
        y[-min(size, len(z)) :] = z[-size:]
    elif kind == "glass":
        y = freeze(band(x, 235, 6500), size, rng)
        t = np.arange(size, dtype=F) / SR
        y *= (0.76 - 0.24 * np.cos(2 * np.pi * t / beat))[:, None]
    elif kind == "room":
        z = diffuse(band(np.tanh(7 * x), 460, 8100), 0.39, rng)[:size]
        gate = ndimage.maximum_filter1d(abs(x), n(0.114), origin=n(0.052))
        y = z * np.clip(ndimage.uniform_filter1d(gate, n(0.021)) * 35, 0, 1)[:, None]
    elif kind == "grit":
        y[:] = grit(x)[:, None]
    elif kind == "brush":
        z = band(x, 2200, 11100)
        # A pickup scraped backwards and three pitched flams around a dotted rest.
        for slot, div, gain, pan in [
            (0, 17, 0.68, -0.6),
            (0.46, 13, 0.84, 0.45),
            (0.72, 10, 0.51, 0.11),
            (0.87, 8, 0.31, -0.4),
        ]:
            hit = signal.resample_poly(z, 10, div)
            if not slot:
                hit = hit[::-1]
            add(y, round(slot * size), hit * window(len(hit), 0.002, 0.026), gain, pan)
    else:
        raise ValueError("Unknown return")
    if kind == "glass":
        edge = (0.21, 0.34)
    elif kind == "bloom":
        edge = (0.12, 0.035)
    else:
        edge = (0.007, 0.034)
    y *= window(size, *edge)[:, None]
    # Match each donor's amplitude, with bounded gain on faint bleed and transients.
    ref = min(0.11, float(rms(x)))
    if kind in ["echo", "brush"]:
        ref *= np.sqrt(length / size)
    if kind == "room":
        ref *= 1.8
    peak = float(abs(y).max())
    y *= min(ref / max(0.0001, float(rms(y))), 8, 0.44 / max(0.001, peak))
    return y * amp(e["db"])


def returns(bus, events, signals, control, starts, beats, depth):
    result = np.zeros_like(signals["lead"])
    silent = []
    for e in events:
        if e["bus"] != bus:
            continue
        i, j = n(e["start"]), n(e["end"])
        beat = beats[max(0, np.searchsorted(starts, e["start"], side="right") - 1)]
        audio = make(e, signals[e["source"]], beat)
        if not audio.any():
            silent.append(e["start"])
        result[i:j] += audio
    if depth:
        result *= np.power(10.0, control * (-depth / 20))[:, None]
    return result, silent
