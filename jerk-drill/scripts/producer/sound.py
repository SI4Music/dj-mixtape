"""Stereo production from an original vocal, its backing, an event score and drum hits."""

import numpy as np
from scipy import ndimage, signal

from .source import SR, F, filt, read, rms

TAU = 2 * np.pi


def window(n, attack, release):
    x = np.ones(n, F)
    a = min(n, max(1, round(attack * SR)))
    r = min(n, max(1, round(release * SR)))
    x[:a] *= np.linspace(0, 1, a) ** 2
    x[-r:] *= np.linspace(1, 0, r) ** 2
    return x


def add(bus, at, x, gain, pan=0):
    start = max(0, at)
    stop = min(len(bus), at + len(x))
    if stop <= start:
        return
    y = x[start - at : stop - at]
    if bus.ndim == 1:
        bus[start:stop] += y * gain
    else:
        bus[start:stop] += (
            y[:, None] * np.sqrt(np.array([1 - pan, 1 + pan], F))
        ) * gain


def sub(e):
    dur = e["duration"]
    t = np.arange(round(dur * SR)) / SR
    slide = np.clip((t - 0.58 * dur) / (0.33 * dur), 0, 1)
    step = e["key"] + (e["glide"] - e["key"]) * slide**2 * (3 - 2 * slide)
    hz = 440 * 2 ** ((step - 69) / 12) * (1 + 0.24 * np.exp(-t * 115))
    p = TAU * np.cumsum(hz) / SR
    body = np.sin(p) + 0.17 * np.sin(p * 2 + 0.32) + 0.06 * np.sin(p * 3)
    tone = np.tanh(1.22 * body)
    return (0.247 * tone * np.exp(-0.92 * t) * window(len(t), 0.008, 0.030)).astype(F)


def rhythm(events, kit, n, offset=0):
    kick = np.zeros(n, F)
    submix = np.zeros(n, F)
    drums = np.zeros((n, 2), F)
    duck = np.zeros(n, F)
    time = np.arange(int(0.16 * SR)) / SR
    reduction = (0.58 * np.exp(-np.maximum(0, time - 0.024) * 23)).astype(F)
    reduction[:100] *= np.linspace(0, 1, 100)
    clap = signal.resample_poly(kit["snare"], 8, 11)
    for e in events:
        lane = e["lane"]
        j = round(e["time"] * SR) - offset
        gain = e["gain"]
        if lane == "kick":
            add(kick, j, kit[lane], gain * 0.76)
            add(duck, j - 85, reduction, 1)
        elif lane == "sub":
            add(submix, j, sub(e), gain)
        elif lane in ("hat", "snare", "clap"):
            hit = clap if lane == "clap" else kit[lane]
            if lane == "hat" and e.get("damping"):
                # Keep the transient, vary how quickly the cymbal closes.
                hit = hit * np.exp(
                    -e["damping"]
                    * 29
                    * np.maximum(0, np.arange(len(hit), dtype=F) / SR - 0.005)
                )
            add(
                drums,
                j,
                hit,
                gain * (0.85 if lane == "hat" else 0.91),
                e["pan"],
            )
    submix *= 1 - np.minimum(0.78, duck)
    return kick, submix, drums


def contour(x, seconds):
    return np.sqrt(
        np.maximum(1e-10, ndimage.uniform_filter1d(x * x, int(seconds * SR)))
    )


def fragment(lead, plan):
    """Find a voiced, near-periodic element for the pitched answer. Skip unstable speech."""
    h = plan["bars"][plan["hook"]]["start"]
    v = lead.mean(1)
    best = None
    frames = int(0.19 * SR)
    for a in np.arange(h, min(h + 18, len(v) / SR - 0.2), 0.045):
        y = v[round(a * SR) : round(a * SR) + frames]
        if rms(y) < 0.028:
            continue
        z = signal.resample_poly(y, 1, 4)
        corr = signal.correlate(z, z, method="fft")[len(z) - 1 :]
        peaks = signal.find_peaks(corr[:137])[0]
        peaks = peaks[peaks >= 17]
        if not len(peaks):
            continue
        k = peaks[np.argmax(corr[peaks])]
        confidence = corr[k] / max(corr[0], 1e-9)
        k = k + 0.5 * (corr[k - 1] - corr[k + 1]) / min(
            -1e-7, corr[k - 1] - 2 * corr[k] + corr[k + 1]
        )
        if confidence > 0.60 and (best is None or confidence > best[0]):
            best = (confidence, a, SR / 4 / k, y.copy())
    if best is None:
        return None, {"source": "synth only"}
    conf, a, f, y = best
    return (f, y), {
        "source": "original vocal",
        "start_s": round(a, 5),
        "frequency_hz": round(f, 3),
        "periodicity": round(conf, 3),
    }


def ornaments(events, settings, lead, seed=3583):
    voice, meta = fragment(lead, settings)
    out = np.zeros_like(lead)
    rng = np.random.default_rng(seed)
    for e in events:
        n = round(e["duration"] * SR)
        t = np.arange(n) / SR
        if e["lane"] == "swell":
            src = round(e["time"] * SR) + n
            z = lead[src : src + n].mean(1)
            noise = filt(rng.normal(size=n).astype(F), [840, 6100], "bandpass")
            y = noise * 0.018
            if len(z) == n and rms(z) > 0.012:
                y += z[::-1] * min(0.45, 0.032 / rms(z))
            y *= window(n, 0.8 * e["duration"], 0.024)
        else:
            f = 440 * 2 ** ((e["key"] - 69) / 12)
            p = TAU * f * t
            y = (
                np.sin(p + 0.77 * np.exp(-13 * t) * np.sin(2 * p))
                + 0.33 * np.sin(2.007 * p)
                + 0.21 * np.sin(0.996 * p)
            )
            y = 0.068 * y * np.exp(-3.1 * t)
            if voice is not None and e["lane"] == "vowel":
                hz, clip = voice
                xp = t * SR * f / hz
                pitched = np.interp(xp, np.arange(len(clip)), clip, right=0)
                pitched *= np.clip((len(clip) - xp) / 500, 0, 1)
                y = y * 0.56 + pitched * min(2.0, 0.073 / max(0.001, rms(pitched)))
            y *= window(n, 0.007, 0.046)
        add(out, round(e["time"] * SR), y.astype(F), e["gain"], e["pan"])
    return out, meta


def sends(v, step):
    bus = np.zeros_like(v)
    dry = filt(v, [290, 5900], "bandpass")
    t = np.arange(int(1.27 * SR)) / SR
    for ch in range(2):
        ir = np.random.default_rng(775 + ch).normal(size=len(t)).astype(F)
        ir *= np.exp(-5.1 * t) * np.clip((t - 0.038 - 0.009 * ch) / 0.05, 0, 1)
        ir *= 0.089 / np.linalg.norm(ir)
        bus[:, ch] = signal.oaconvolve(dry[:, ch], ir)[: len(v)]
    env = contour(v.mean(1), 0.064)
    # Dotted eighth throw that recedes under the next word.
    for i, gain in enumerate((0.169, 0.081, 0.045)):
        n = int(step * SR * 0.75 * (1 + i))
        pan = np.array([0.5, 1.18] if i % 2 else [1.18, 0.5], F)
        bus[n:] += dry[:-n, ::-1] * (gain * pan)
    return bus * (1 - 0.74 * np.clip(env / 0.088, 0, 1))[:, None]


def session(stems, plan, melody):
    v = filt(read(stems / "vocals.wav"), 89, "highpass")
    env = contour(v.mean(1), 0.048)
    v *= min(5, 0.139 / max(0.0001, np.quantile(env, 0.90)))
    env = contour(v.mean(1), 0.048)
    v *= np.minimum(1, (0.114 / env) ** 0.45)[:, None]
    s = filt(v, 5840, "highpass")
    v -= s * np.clip((contour(s.mean(1), 0.018) - 0.014) * 13, 0, 0.48)[:, None]
    v += 0.09 * filt(v, [2200, 4400], "bandpass")
    m = filt(read(stems / "other.wav"), 131, "highpass", 3)
    m *= min(4.0, 0.082 / max(0.0001, np.quantile(contour(m.mean(1), 0.15), 0.88)))
    activity = np.clip(contour(v.mean(1), 0.105) / 0.09, 0, 1)
    m -= filt(m, [1150, 4500], "bandpass") * (0.29 * activity)[:, None]
    m += (m - m.mean(1, keepdims=True)) * 0.085
    # Piecewise level automation leaves the full lead intact through the drop.
    g = {
        "hook": 1.0,
        "strip": 0.67,
        "lift": 0.43,
        "break": 1.07,
        "verse": 0.89,
        "tail": 0.87,
        "intro": 0.94,
    }
    curve = np.empty(len(m), F)
    curve.fill(0.92)
    for b in plan["bars"]:
        curve[round(b["start"] * SR) : round(b["end"] * SR)] = g[b["section"]]
    m *= ndimage.uniform_filter1d(curve, int(SR * 0.055))[:, None]
    motif, meta = ornaments(melody, plan, v)
    fx = sends(v + 0.67 * motif, plan["clock"]["median_bar_s"] / 4)
    return {"lead": v, "music": m, "motif": motif, "sends": fx}, meta


def master(x):
    """Stereo-linked gain and lookahead. Preserve headroom for subsequent encoding."""
    x = filt(x, 24, "highpass")
    env = contour(x.mean(1), 0.098)
    x *= np.minimum(1, (0.245 / env) ** 0.22)[:, None]
    x = 0.97 * np.tanh(1.22 * x)
    limiter = ndimage.maximum_filter1d(np.max(abs(x), axis=1), int(0.018 * SR))
    gain = ndimage.uniform_filter1d(
        np.minimum(1, 0.76 / np.maximum(0.001, limiter)), int(0.014 * SR)
    )
    x *= gain[:, None]
    x *= window(len(x), 0.004, 0.09)[:, None]
    return x


def blend(bed, rhythm_bus):
    kick, submix, drums = rhythm_bus
    return master(bed + drums + (kick + submix)[:, None])
