"""Generate pitched instruments from notes. Keep a separate, editable bus for each line."""

import numpy as np

from .sound import add, contour, window
from .source import SR, F, filt


def strike(e):
    # Pick location shapes the partials. Dispersive tuning and damping shorten the bright attack.
    t = np.arange(round(SR * e["duration"])) / SR
    f = 440 * 2 ** ((e["key"] - 69) / 12)
    tilt = 0.18 + 0.05 * np.cos(e["time"] * 2)
    phase = (
        2 * np.pi * f * (t + 0.00051 * (1 - np.exp(-38 * t)) + 0.00008 * np.sin(28 * t))
    )
    y = np.zeros(len(t))
    for h in range(1, 15):
        if h * f > 9400:
            break
        level = np.sin(np.pi * tilt * h) * np.sin(np.pi * 0.41 * h) / (h**1.18)
        y += (
            level
            * np.sin(phase * h * np.sqrt(1 + 0.00032 * h * h))
            * np.exp(-t * (2.75 + 1.18 * h))
        )
    rng = np.random.default_rng(round(e["time"] * SR))
    y += (
        0.042
        * filt(rng.normal(size=len(t)).astype(F), [1500, 6000], "bandpass")
        * np.exp(-t * 160)
    )
    return (0.115 * y * window(len(t), 0.0025, 0.046)).astype(F)


def sustain(e):
    t = np.arange(round(SR * e["duration"])) / SR
    f = 440 * 2 ** ((e["key"] - 69) / 12)
    phi = e["time"] * 0.72 + e["part"] * 0.6
    vibrato = (
        0.00013
        * np.sin(2 * np.pi * (4.69 + e["part"] * 0.25) * t + phi)
        * np.clip(t / 0.47, 0, 1)
    )
    voice = np.zeros_like(t)
    for detune, g in [(-0.0027, 0.34), (0.0, 0.61), (0.0034, 0.33)]:
        phase = 2 * np.pi * f * ((1 + detune) * t + vibrato) + phi + detune * 280
        for h in range(1, 10):
            if h * f < 6500:
                voice += (
                    g
                    * np.sin(h * phase + 0.13 * h)
                    * (0.65 + 0.35 * np.sin(h * 0.9 + phi) ** 2)
                    / (h**1.35)
                )
    return (
        0.043
        * voice
        * (0.89 + 0.11 * np.cos(4 * t + phi))
        * window(len(t), min(t[-1] * 0.27, 0.26), min(t[-1] * 0.32, 0.34))
    ).astype(F)


def parts(events, lead):
    pluck = np.zeros_like(lead)
    bow = np.zeros_like(lead)
    for e in events:
        if e["lane"] == "pluck":
            y = strike(e)
            k = round(e["time"] * SR)
            add(pluck, k, y, e["gain"], e["pan"])
            add(pluck, k + round(0.016 * SR), y, 0.19 * e["gain"], -e["pan"])
        elif e["lane"] == "strings":
            add(bow, round(e["time"] * SR), sustain(e), e["gain"], e["pan"])
    # Leave room for a busy sung line without changing the singer.
    busy = np.clip(contour(lead.mean(1), 0.084) / 0.108, 0, 1)
    pluck *= (1 - 0.34 * busy)[:, None]
    bow *= (1 - 0.24 * busy)[:, None]
    return pluck, bow
