"""A bounded mix revision for an already arranged song on the release clock."""

from pathlib import Path
import numpy as np
import soundfile as sf
from scipy import fft, signal
from scipy.ndimage import gaussian_filter1d
from .source import read, save, digest, SR, db, F

HOP = 1024
SPLITS = [112, 420, 1900, 6100]
WINDOW = np.sqrt(signal.windows.hann(2 * HOP, sym=False)).astype(F)
HZ = fft.rfftfreq(2 * HOP, 1 / SR)
BANDS = np.searchsorted(SPLITS, HZ)
FINE = np.searchsorted(
    [65, 97, 140, 220, 330, 580, 830, 1200, 1650, 2400, 3400, 4800, 6800, 9000, 12000],
    HZ,
)


def blocks(x):
    padded = np.pad(x, ((HOP, 2 * HOP), (0, 0)))
    frame = np.lib.stride_tricks.sliding_window_view(padded, 2 * HOP, axis=0)[::HOP]
    for i in range(0, len(frame), 128):
        ms = fft.rfft(frame[i : i + 128] * WINDOW)
        ms[:, 0], ms[:, 1] = (ms[:, 0] + ms[:, 1]) * 0.5, (ms[:, 0] - ms[:, 1]) * 0.5
        yield i, ms


def stats(x):
    bands, widths, detail = [], [], []

    def widths_for(m):
        return np.flatnonzero(np.r_[True, m[1:] != m[:-1]])

    for _, a in blocks(x):
        e = abs(a) ** 2
        total = e.sum(1)
        bands.append(np.add.reduceat(total, widths_for(BANDS), axis=-1))
        widths.append(e.sum(2))
        detail.append(np.add.reduceat(total, widths_for(FINE), axis=-1))
    return [np.vstack(g) for g in (bands, widths, detail)]


def partition(n):
    # Only windows wholly within the first second of each two-second pair drive gain.
    t = np.arange(n) * HOP / SR
    fit = (t % 2 > 0.03) & (t % 2 < 0.97)
    test = (t % 2 > 1.07) & (t % 2 < 1.93)
    return t, fit, test


def automation(a, b):
    t, fit, _ = partition(len(a[0]))

    def pool(e):
        e = e[fit]
        idx = (t[fit] // 2).astype(int)
        return np.add.reduceat(e, np.flatnonzero(np.r_[True, np.diff(idx) > 0]), axis=0)

    g, goal = pool(a[0]), pool(b[0])
    scale = np.sum(goal) / max(1e-6, np.sum(g))
    if not 1e-4 <= scale <= 1e4:
        raise ValueError("Check silent or incompatible recordings")
    floor = np.median(goal.sum(1)) * 0.001
    err = 10 * np.log10((goal + floor + 1e-6) / (g * scale + floor + 1e-6))

    def side(a):
        e = pool(a[1])
        return 10 * np.log10((e[:, 1] + 1e-5) / (e[:, 0] + 1e-5))

    delta = np.c_[np.clip(err, -4, 4), np.clip(side(b) - side(a), -2, 2)]
    return gaussian_filter1d(delta, 0.62, axis=0)


def apply(x, params):
    """Resynthesize exclusively from the input print and six slow controls."""
    t = np.arange(len(x) // HOP + 2) * HOP / SR
    t0 = np.arange(len(params)) * 2 + 0.5
    gains = np.array([np.interp(t, t0, c) for c in params.T]).T
    knots = [40, 220, 880, 3500, 11000]
    curves = np.array(
        [np.interp(np.log(np.maximum(10, HZ)), np.log(knots), r) for r in np.eye(5)]
    ).astype(F)
    out = np.zeros((len(x) + 3 * HOP, 2), F)
    for i, ms in blocks(x):
        gain = gains[i : i + len(ms)]
        ms *= (10 ** ((gain[:, :5].astype(F) @ curves) / 20))[:, None, :]
        ms[:, 1] *= (10 ** (gain[:, 5:6] / 20)).astype(F)
        ms[:, 0], ms[:, 1] = ms[:, 0] + ms[:, 1], ms[:, 0] - ms[:, 1]
        samples = fft.irfft(ms) * WINDOW
        for j, r in enumerate(samples):
            start = (i + j) * HOP
            out[start : start + 2 * HOP] += r.T
    return out[HOP : len(x) + HOP]


def metrics(x, y, mask, fit):
    # Use the same calibration seconds for all grade passes. Detail uses finer bins.
    def norm(a):
        return a / max(np.mean(a[fit].sum(1)), 1e-8)

    a, b = norm(x[2]), norm(y[2])
    active = mask & (b.sum(1) > 0.012)
    if sum(active) < 12:
        raise ValueError("Too little reference activity")

    def error(a, b):
        return round(
            float(
                np.mean(abs(10 * np.log10((a[active] + 0.0001) / (b[active] + 0.0001))))
            ),
            5,
        )

    def width(a):
        return 10 * np.log10((a[:, 1] + 1e-6) / (a[:, 0] + 1e-6))

    def attacks(z):
        e = np.sqrt(z[:, :2].sum(1))
        return np.maximum(0, np.diff(e, prepend=0))[active]

    u, v = attacks(a), attacks(b)
    cosine = float(u @ v / max(1e-8, np.linalg.norm(u) * np.linalg.norm(v)))
    return dict(
        spectrum_db=error(a, b),
        envelope_db=error(a.sum(1), b.sum(1)),
        width_db=round(float(np.mean(abs(width(x[1]) - width(y[1]))[active])), 5),
        bass_attack_cosine=round(cosine, 5),
    )


def revise(print_path, reference, out):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    x, y = read(print_path), read(reference)
    if len(x) != len(y) or len(x) < 6 * SR:
        raise ValueError(
            "Align the arrangement and target on the same sample clock first"
        )
    a, b = stats(x), stats(y)
    _, fit, test = partition(len(a[0]))
    params = automation(a, b)
    baseline = metrics(a, b, fit, fit)
    proposals = []
    best, selected, winner = baseline["spectrum_db"], 0.0, x
    for strength in (0.55, 1.0):
        trial = apply(x, params * strength)
        train = metrics(stats(trial), b, fit, fit)
        safe = (
            train["width_db"] <= baseline["width_db"] + 0.2
            and train["bass_attack_cosine"] >= baseline["bass_attack_cosine"] - 0.02
            and train["envelope_db"] <= baseline["envelope_db"] + 0.1
        )
        if safe and train["spectrum_db"] < best - 0.01:
            best, selected, winner = train["spectrum_db"], strength, trial
        proposals.append(dict(strength=strength, fit=train, guardrails=safe))
    # Preserve exact identity for the unchanged control using a float master.
    sf.write(out / "revision.wav", winner, SR, subtype="FLOAT")
    reopened = read(out / "revision.wav")
    report = dict(
        mode="release-conditioned",
        source=digest(print_path),
        reference=digest(reference),
        fit_before=baseline,
        attempts=proposals,
        selected=selected,
        before=metrics(a, b, test, fit),
        after=metrics(stats(reopened), b, test, fit),
        peak_dbfs=float(db(np.max(abs(reopened)))),
        frame_count=len(x),
        export_sha256=digest(out / "revision.wav"),
    )
    save(
        out / "gains.json",
        dict(
            first_s=0.5,
            step_s=2,
            knots_hz=[40, 220, 880, 3500, 11000],
            db_per_band_and_side=(params * selected).tolist(),
        ),
    )
    save(out / "grade.json", report)
    return report
