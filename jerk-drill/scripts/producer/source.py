"""Read a single original session. This module has no release-audio input."""

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import signal, ndimage

SR = 44100
NOTES = "C C# D D# E F F# G G# A A# B".split()
F = np.float32


def digest(path):
    with open(path, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def save(path, obj):
    def scalar(x):
        return x.item() if isinstance(x, np.generic) else x.tolist()

    Path(path).write_text(
        json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False, default=scalar)
        + "\n"
    )


def load(path):
    return json.loads(Path(path).read_text())


def read(path, mono=False):
    x, sr = sf.read(path, always_2d=True, dtype="float32")
    if sr != SR or len(x) < 2 or x.shape[1] > 2 or not np.isfinite(x).all():
        raise ValueError(f"Need finite mono/stereo 44.1 kHz audio in {path}")
    if mono:
        return x.mean(1)
    return np.repeat(x, 2, axis=1) if x.shape[1] == 1 else x


def db(x):
    return 20 * np.log10(np.maximum(x, 1e-8))


def rms(x):
    return np.sqrt(np.mean(x * x) + 1e-14)


def filt(x, hz, mode="lowpass", order=2, sr=SR):
    return signal.sosfilt(
        signal.butter(order, hz, btype=mode, fs=sr, output="sos").astype(F), x, axis=0
    )


def energies(x, edges):
    power = np.r_[0, np.cumsum(x * x, dtype=np.float64)]
    return np.sqrt(np.maximum(0, np.diff(power[edges])) / np.maximum(1, np.diff(edges)))


def clock(beats, bpm, origin, end):
    if beats:
        if bpm is not None or origin is not None:
            raise ValueError("Choose a beat CSV or a manual clock")
        rows = list(csv.DictReader(Path(beats).read_text().splitlines()))
        t = np.array([float(v["seconds"]) for v in rows])
        down = np.flatnonzero([int(v["downbeat"]) for v in rows])
        if (
            len(t) < 8
            or len(down) == 0
            or not np.isfinite(t).all()
            or t[0] < 0
            or t[-1] > end + 0.15
            or np.any(np.diff(t) <= 0)
        ):
            raise ValueError("Check beat times, duration and first downbeat")
        # Find the prevailing phase, preserve local tempo and repair isolated missed beats.
        p = np.median(np.diff(t))
        steps = np.maximum(1, np.round(np.diff(t) / p)).astype(int)
        indices = np.r_[0, np.cumsum(steps)]
        phase = np.bincount(indices[down] % 4, minlength=4).argmax()
        consistency = float(np.mean(indices[down] % 4 == phase))
        ratio = 2 if 60 / p < 95 else 1
        stride = 4 // ratio
        marks = np.arange(phase, indices[-1] + 1, stride)
        times = np.interp(marks, indices, t)
        duration = stride * p
        flags = []
        repair = {}
        if consistency < 0.7 and len(down) >= 16:
            # An isolated gap can corrupt the cumulative beat count for the rest of a song.
            # Accept a fixed four-beat clock only when the independent downbeat timestamps
            # support one line across the whole track, including both ends.
            anchors = t[down]
            bins = np.r_[
                0, np.cumsum(np.maximum(1, np.rint(np.diff(anchors) / (4 * p))))
            ]
            period, at = np.polyfit(bins, anchors, 1)
            residual = anchors - (period * bins + at)
            usable = np.abs(residual - np.median(residual)) < 0.12
            if usable.mean() >= 0.94 and usable[:3].any() and usable[-3:].any():
                period, at = np.polyfit(bins[usable], anchors[usable], 1)
                delta = np.abs(anchors - (period * bins + at))
                spread = float(np.quantile(delta, 0.95))
                if spread <= 0.04 and abs(period / 4 - p) < 0.06 * p:
                    repair = dict(
                        method="robust downbeat regression",
                        raw_phase_agreement=round(consistency, 4),
                        p95_error_ms=round(spread * 1000, 2),
                        anchors=len(anchors),
                        intercept_s=round(float(at), 6),
                    )
                    consistency = float(np.mean(delta <= 0.05))
                    p = period / 4
                    duration = period / ratio
                    times = np.arange(at if at >= 0 else at + duration, end, duration)
                    flags.append("repaired phase from downbeats, check the pickup")
        if consistency < 0.8:
            flags.append("unstable four-beat downbeat phase")
        if np.any(steps > 1) or np.any(np.diff(t) < 0.7 * p):
            flags.append("check missing beats or meter changes")
        if t[0] > 8 or end - t[-1] > 8:
            flags.append("extrapolated intro or tail")
        meta = dict(
            source="beat CSV",
            sha256=digest(beats),
            phase_agreement=round(consistency, 4),
            multiplier=ratio,
            bpm=round(60 * ratio / p, 3),
            flags=flags,
        )
        if repair:
            meta["repair"] = repair
    else:
        if (
            bpm is None
            or origin is None
            or not 50 <= bpm <= 220
            or not 0 <= origin < end
        ):
            raise ValueError("Supply both --bpm and --origin in seconds, or --beats")
        duration = 240 / bpm
        times = np.arange(origin, end, duration)
        meta = dict(source="manual", bpm=bpm, origin=origin, multiplier=1, flags=[])
    if len(times) < 3:
        raise ValueError("Need at least three full bars")
    while times[0] > duration - 0.01:
        times = np.r_[times[0] - duration, times]
    times = np.maximum(0, times)
    while times[-1] + duration <= end + 0.01:
        times = np.r_[times, times[-1] + duration]
    times = times[times <= end + 0.01].clip(0, end)
    if np.min(np.diff(times)) < 0.6 or np.max(np.diff(times)) > 6.0:
        raise ValueError("Check bar duration")
    meta["median_bar_s"] = round(float(np.median(np.diff(times))), 5)
    return times, meta


def pitch(x, low, high):
    """Vote over local harmonic peaks. Report uncertainty and allow inversions."""
    if rms(x) < 0.0001:
        return np.zeros(12)
    y = signal.resample_poly(x, 1, 10)
    size = min(len(y), 2048)
    _, _, mag = signal.stft(y, SR / 10, nperseg=size, noverlap=size // 2, nfft=8192)
    f = np.fft.rfftfreq(8192, 10 / SR)
    keep = (f >= low) & (f < high)
    s = np.abs(mag[keep])
    maxima = s == ndimage.maximum_filter1d(s, 9, axis=0)
    midi = 69 + 12 * np.log2(f[keep] / 440)
    power = (s * maxima).sum(axis=1)
    pc = np.bincount(np.round(midi).astype(int) % 12, power, minlength=12)
    return pc / max(pc.sum(), 1e-9)


def harmony(other, bass):
    c = pitch(other, 95, 950)
    b = pitch(bass, 35, 157)
    candidates = [
        (
            b[i] * 0.74 + c[i] * 0.55 + c[(i + k) % 12] * 0.32 + c[(i + 7) % 12] * 0.39,
            i,
            k,
        )
        for k in (3, 4)
        for i in range(12)
    ]
    v, root, third = max(candidates)
    margin = v - max(a for a, r, k in candidates if r != root)
    if v < 0.095 or margin < 0.012:
        return None, None, round(margin, 3)
    return root, third, round(margin, 3)


def analyze(stems, beats=None, bpm=None, origin=None, hook=None):
    stems = Path(stems)
    files = {k: stems / (k + ".wav") for k in ("vocals", "other", "bass", "drums")}
    v, m, b, d = [read(p, True) for p in files.values()]
    if len({len(v), len(m), len(b), len(d)}) != 1 or rms(v) < 1e-5:
        raise ValueError("Need aligned stems with an active lead")
    t, grid = clock(beats, bpm, origin, len(v) / SR)
    edges = np.rint(SR * np.linspace(t[:-1], t[1:], 17, axis=1)[:, :-1].ravel()).astype(
        int
    )
    edges = np.r_[edges, round(t[-1] * SR)]
    vv = energies(filt(v, [200, 5500], "bandpass"), edges).reshape(-1, 16)
    mm = energies(m, edges).reshape(-1, 16)
    dd = energies(d, edges).reshape(-1, 16)

    def scale(x):
        return np.clip(x / max(float(np.quantile(x, 0.90)), 1e-5), 0, 1)

    voice = scale(vv)
    backing = scale(mm)
    power = 0.45 * voice.mean(1) + 0.35 * backing.mean(1) + 0.2 * scale(dd).mean(1)
    bars = []
    for i, (l, r) in enumerate(zip(edges[::16], edges[16::16])):
        root, third, conf = harmony(m[l:r], b[l:r])
        bars.append(
            dict(
                start=round(l / SR, 5),
                end=round(r / SR, 5),
                root=root,
                third=third,
                margin=conf,
                voice=voice[i].round(3).tolist(),
                energy=round(power[i], 4),
            )
        )
    n = len(bars)
    width = min(8, n)
    # Recurrent progressions with active singing have priority over an isolated loud hit.
    seq = [x["root"] for x in bars]

    def recurrence(i):
        return max(
            (
                sum(
                    a is not None and a == b
                    for a, b in zip(seq[i : i + width], seq[j : j + width])
                )
                / width
                for j in range(n - width + 1)
                if abs(j - i) >= width * 2
            ),
            default=0,
        )

    scores = [
        float(np.mean(power[i : i + width]))
        + 0.17 * recurrence(i)
        + 0.15
        * max(
            0, float(power[i : i + width].mean() - power[max(0, i - 2) : i + 1].mean())
        )
        for i in range(n - width + 1)
    ]
    h = (
        int(np.argmax(scores))
        if hook is None
        else int(np.argmin(abs(t[: len(scores)] - hook)))
    )
    if hook is not None and not 0 <= hook < len(v) / SR:
        raise ValueError("Hook cue outside audio")
    windows = [h]
    for j in np.argsort(scores)[::-1]:
        if (
            all(abs(k - j) >= min(24, max(12, n // 4)) for k in windows)
            and scores[j] >= 0.78 * scores[h]
        ):
            windows.append(int(j))
        if len(windows) >= min(4, max(2, n // 38)):
            break
    windows.sort()
    bright = float(rms(filt(v, 4400, "highpass")) / rms(v))
    for i, row in enumerate(bars):
        anchor = max([j for j in [0] + windows if j <= i])
        at = i - anchor
        role = "verse"
        if any(i == j - 1 for j in windows):
            role = "lift"
        elif any(i == j - 2 for j in windows):
            role = "strip"
        elif any(j <= i < j + width for j in windows):
            role = "hook"
        elif i < min(windows[0], 4) or i >= n - 3:
            role = "tail" if i >= n - 3 else "intro"
        elif voice[i].mean() < 0.09 or power[i] < 0.14:
            role = "break"
        row.update(section=role, phrase=at % 8, visit=sum(j <= i for j in windows))
    return dict(
        schema=1,
        task="original-only",
        frames=len(v),
        stems={k: digest(p) for k, p in files.items()},
        brief="Keep the sung pickup intact. Answer the line in the gaps. Leave air before each return.",
        clock=grid,
        hook=h,
        returns=windows,
        brightness=round(bright, 4),
        bars=bars,
    )


def validate(plan, stems):
    if plan["schema"] != 1 or plan["task"] != "original-only":
        raise ValueError("Use an original-only brief")
    for k in ("vocals", "other", "bass", "drums"):
        p = Path(stems) / (k + ".wav")
        if digest(p) != plan["stems"][k] or sf.info(p).frames != plan["frames"]:
            raise ValueError(f"Stem changed since analysis: {k}")
    last = 0
    if not 0 <= plan["hook"] < len(plan["bars"]):
        raise ValueError("Check hook index")
    for row in plan["bars"]:
        if not last <= row["start"] < row["end"] <= plan["frames"] / SR + 0.001:
            raise ValueError("Overlapping or out of bounds bars")
        if row["root"] is not None and (
            row["root"] not in range(12) or row["third"] not in (3, 4)
        ):
            raise ValueError("Check chord")
        if len(row["voice"]) != 16 or not all(0 <= v <= 1 for v in row["voice"]):
            raise ValueError("Need 16 voice readings per bar")
        last = row["end"]
