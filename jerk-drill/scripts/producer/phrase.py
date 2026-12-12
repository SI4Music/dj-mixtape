"""Play short written responses using the local vocal spectrum as an instrument."""

import numpy as np

from .sound import add, window
from .source import SR


def validate_phrase(e, end):
    if not 0.06 <= e["source_s"] <= end - 0.06 or not 80 <= e["source_hz"] <= 900:
        raise ValueError("Select a stable pitched vowel with 60 ms on both sides")
    if not 1 <= len(e["notes"]) <= 24:
        raise ValueError("Use 1 to 24 notes per short phrase")
    for offset, key, beats, accent in e["notes"]:
        if not (
            0 <= offset
            and 36 <= key <= 90
            and 0.06 <= beats <= 8
            and (offset + beats) * e["beat_s"] <= e["seconds"] + 0.0001
            and 0.05 <= accent <= 1.25
        ):
            raise ValueError("Check note offset, MIDI pitch, duration or accent")


def sing(e, mono, y):
    k = round(e["source_s"] * SR)
    size = round(0.06 * SR)
    x = mono[k - size : k + size].astype(float)
    if len(x) != 2 * size or np.std(x) < 0.006:
        raise ValueError("Quiet or incomplete source vowel")
    w = np.hanning(len(x))
    freq = e["source_hz"]
    lag = round(SR / freq)
    strength = np.corrcoef(x[:-lag], x[lag:])[0, 1]
    if not np.isfinite(strength) or strength < 0.58:
        raise ValueError("Source pitch or vowel stability needs review")
    # Estimate 12 harmonic amplitudes and phases. No lyrical syllable is replayed.
    partials = np.arange(1, 13)
    analysis = np.exp(-2j * np.pi * freq / SR * np.outer(partials, np.arange(len(x))))
    peaks = (analysis @ (w * x)) / w.sum()
    amps = abs(peaks) ** 0.78 / partials**0.30
    amps[0] = max(amps[0], 0.48 * amps.max())
    amps /= max(sum(amps), 1e-9)
    for j, (beat, key, length, level) in enumerate(e["notes"]):
        start = round(SR * beat * e["beat_s"])
        n = round(SR * length * e["beat_s"])
        t = np.arange(n) / SR
        f = 440 * 2 ** ((key - 69) / 12)
        phase = (
            2
            * np.pi
            * f
            * (
                t
                + 0.0005 * (1 - np.exp(-t * 34))
                + 0.00006 * np.sin(2 * np.pi * 4.8 * t)
            )
        )
        note = sum(
            a * np.cos(h * phase + np.angle(peak)) * np.exp(-t * (2.4 + 0.9 * h))
            for a, h, peak in zip(amps, partials, peaks)
            if h * f < 9400
        )
        note *= window(n, 0.008, 0.048)
        pan = e["pan"] * ((-1) ** j)
        add(y, start, note, level, pan)
        add(y, start + round(0.018 * SR), note, 0.21 * level, -pan)
        add(y, start + round(0.75 * e["beat_s"] * SR), note, 0.14 * level, -pan)


def scout(brief, session, out):
    """Find stable candidate vowel timbres and rests. A cue is not a lyric transcription."""
    from .fx_score import envelope, openings
    from .source import digest, load, read, save

    if out.exists():
        raise FileExistsError("Choose a new analysis path")
    if digest(brief) != load(session / "receipt.json")["brief_sha256"]:
        raise ValueError("Session and brief differ")
    plan = load(brief)
    bars = plan["bars"]
    lead = read(session / "lead.wav")
    if len(lead) != plan["frames"]:
        raise ValueError("Check lead length")
    env, base = envelope(lead)
    gaps = openings(env, base)
    x = lead.mean(1)
    starts = [r["start"] for r in bars]
    sections = []
    donors = []

    def describe(t):
        i = max(0, int(np.searchsorted(starts, t, side="right") - 1))
        b = bars[i]
        return {
            "bar": i,
            "section": b["section"],
            "root": b["root"],
            "third": b["third"],
            "beat_s": round((b["end"] - b["start"]) / 4, 6),
        }

    for a, b, _ in gaps:
        sections.append(dict(start_s=round(a, 3), end_s=round(b, 3), **describe(a)))
    # Scan short, voiced frames. Score exact waveform agreement across the next cycle.
    width = round(0.06 * SR)
    for center in range(10, len(env) - 10, 8):
        if env[center] < base * 0.64:
            continue
        i = round(center * SR / 100)
        y = x[i - width : i + width].astype(float)
        y -= y.mean()
        fft = np.fft.rfft(y, n=16384)
        ac = np.fft.irfft(np.abs(fft) ** 2)[:525]
        ks = np.flatnonzero((ac[1:-1] >= ac[:-2]) & (ac[1:-1] > ac[2:])) + 1
        ks = ks[(ks >= 63) & (ks <= 515)]
        if not len(ks):
            continue
        k = int(ks[np.argmax(ac[ks])])
        if ac[k] / max(1.0e-9, ac[0]) < 0.78:
            continue
        exact = k + 0.5 * (ac[k - 1] - ac[k + 1]) / max(
            2 * ac[k] - ac[k + 1] - ac[k - 1], 1.0e-12
        )
        f = SR / exact
        corr = float(np.corrcoef(y[:-k], y[k:])[0, 1])
        if corr < 0.86:
            continue
        donors.append(
            dict(
                source_s=round(center / 100, 2),
                source_hz=round(f, 3),
                periodicity=round(corr, 4),
                **describe(center / 100),
            )
        )
    short = []
    for candidate in sorted(donors, key=lambda e: -e["periodicity"]):
        if all(abs(candidate["source_s"] - v["source_s"]) > 4 for v in short):
            short.append(candidate)
        if len(short) >= 18:
            break
    save(
        out,
        {
            "source_sha256": digest(session / "lead.wav"),
            "clock_flags": plan["clock"]["flags"],
            "vowels": short,
            "rests": sections,
        },
    )
    return {"vowels": len(short), "rests": len(sections)}
