"""Write editable backing moves on the original clock and render a separate difference bus."""

import numpy as np
from scipy import ndimage, signal

from .fx_score import paths
from .source import SR, F, digest, load, read, save

FIELDS = ("music", "low_mid", "kick", "sub", "drums", "top")


def settings(bar, position):
    # Values in dB. Pitch, vocal, and event timing stay frozen for this experiment.
    section = bar["section"]
    if section == "hook":
        values = (0.0, -2.8, 2.6, 3.45, 1.45, 3.2)
        # A dark bar before the answer, then a bright return with a lighter kick.
        if position % 8 == 3:
            values = (-1.3, -2.2, 1.4, 2.8, -1.4, -4.0)
        elif position % 8 == 4:
            values = (0.2, -2.6, 2.0, 3.55, 2.1, 4.0)
    elif section == "verse":
        values = (-0.85, -2.8, 1.7, 2.55, 0.45, 1.75)
        if position % 8 in (2, 3):
            values = (-1.8, -2.5, 1.5, 2.3, -1.4, -4.0)
        elif position % 8 in (6, 7):
            values = (-0.55, -2.4, 1.8, 3.0, 0.9, 3.6)
    elif section in ("strip", "lift"):
        values = (-2.4, -2.2, -1, -1, -2.2, -4.8)
    elif section in ("intro", "tail"):
        values = (-0.75, -1.5, -0.5, 0.0, -1.5, -1.5)
    else:
        values = (-1.4, -2.6, 1.0, 2.4, -0.2, 0.8)
    return dict(zip(FIELDS, values))


def write(brief, scorefile, out):
    if out.exists():
        raise FileExistsError("Choose a new score path")
    doc = load(brief)
    score = load(scorefile)
    if score["inputs"]["brief"] != digest(brief):
        raise ValueError("Score and brief differ")
    if "shape" in score:
        raise ValueError("This performance already has a backing pass")
    rows = []
    for i, b in enumerate(doc["bars"]):
        if i == 0 or b["section"] != doc["bars"][i - 1]["section"]:
            start = i
        rows.append(dict(bar=i, section=b["section"], **settings(b, i - start)))
    score["shape"] = {
        "parent": digest(scorefile),
        "rows": rows,
        "goal": "Alternate darker phrases and open cymbals, release the low mids and reinforce hook weight.",
    }
    save(out, score)
    return {"bars": len(rows), "parent": digest(scorefile)}


def band(x, frequency, mode):
    sos = signal.butter(2, frequency, mode, fs=SR, output="sos")
    return signal.sosfiltfilt(sos, x, axis=0).astype(F)


def automation(shape, doc, ride):
    rows = shape["rows"]
    bars = doc["bars"]
    if len(rows) != len(bars):
        raise ValueError("Check the number of automation rows")
    limits = {
        "music": (-14, 4),
        "low_mid": (-7, 3),
        "kick": (-14, 5),
        "sub": (-14, 5),
        "drums": (-14, 4),
        "top": (-12, 6),
    }
    for i, (r, b) in enumerate(zip(rows, bars)):
        if (
            r["bar"] != i
            or r["section"] != b["section"]
            or not all(lo <= r[k] <= hi for k, (lo, hi) in limits.items())
        ):
            raise ValueError(f"Invalid backing controls at bar {i}")

    def gain(lane):
        x = np.zeros(len(ride), F)
        for b, r in zip(bars, rows):
            x[round(SR * b["start"]) : round(SR * b["end"])] = r[lane]
        # Two smoothing passes soften the corners of each move.
        for size in [0.05, 0.016]:
            x = ndimage.uniform_filter1d(x, round(size * SR))
        return 10 ** (x / 20)

    return gain


def delta(shape, doc, session, version, ride):
    gain = automation(shape, doc, ride)
    files = paths(session, version)
    result = np.zeros((len(ride), 2), F)
    for name in ("kick", "sub"):
        x = read(files[name], True)
        result += (x * (gain(name) - 1) * ride)[:, None]
    for name, control, frequencies, mode in [
        ("music", "low_mid", [180, 420], "bandpass"),
        ("drums", "top", 4250, "highpass"),
    ]:
        x = read(files[name])
        layer = band(x, frequencies, mode)
        g = gain(name)
        layer *= ((gain(control) - 1) * g)[:, None]
        layer += x * (g - 1)[:, None]
        result += layer * (ride ** (0.55 if name == "music" else 1))[:, None]
        del x, layer, g
    return result
