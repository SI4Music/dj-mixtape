"""Measure changes in spectral balance and stereo image. No source counting from stereo."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import rfft, rfftfreq

HERE = Path(__file__).resolve().parent
BANDS = ("low", "air", "presence", "width")


def profile(x, sr):
    if x.ndim != 2 or x.shape[1] != 2 or sr < 22050 or not np.isfinite(x).all():
        raise ValueError("Expected finite stereo")
    size = round(sr * 0.05)
    x = x[: len(x) // size * size].reshape(-1, size, 2)
    f = rfftfreq(size, 1 / sr)
    win = np.hanning(size).astype("float32")
    specs = []
    for start in range(0, len(x), 200):
        y = x[start : start + 200]
        a = rfft((y[:, :, 0] + y[:, :, 1]) * win, axis=1)
        b = rfft((y[:, :, 0] - y[:, :, 1]) * win, axis=1)
        m, s = abs(a) ** 2, abs(b) ** 2

        def power(q, l, h):
            return q[:, (f >= l) & (f < h)].sum(1, dtype="float64")

        p = m + s
        specs.append(
            np.column_stack(
                [
                    power(p, 20, 11000),
                    power(p, 40, 120),
                    power(p, 160, 420),
                    power(p, 4000, 10000),
                    power(p, 1400, 4000),
                    power(s, 260, 7000),
                    power(m, 260, 7000),
                ]
            )
        )
    return np.vstack(specs)


def measures(spec, seconds=2):
    n = round(seconds * 20)
    w = spec[: len(spec) // n * n].reshape(-1, n, 7).mean(1)
    if len(w) < 3 or w[:, 0].max() < 1e-10:
        raise ValueError("Use a longer active print")
    keep = w[:, 0] > np.percentile(w[:, 0], 90) * 10 ** (-18 / 10)
    valid = keep[1:] & keep[:-1]
    if not valid.any():
        raise ValueError("No two adjacent active windows")
    _a, lo, body, air, pres, side, mid = (
        10 * np.log10(np.maximum(w, w[:, 0:1] * 1e-7) + 1e-25)
    ).T
    out = {"active_pairs": int(valid.sum())}
    for key, series in zip(
        BANDS, [lo - body, air - body, pres - body, side - mid], strict=True
    ):
        diff = abs(np.diff(series))[valid]
        out[key] = [
            round(float(k), 3)
            for k in [np.median(series[keep]), np.median(diff), np.percentile(diff, 90)]
        ]
    return out


def calc(p):
    y, sr = sf.read(p, dtype="float32")
    f = profile(y, sr)
    return {str(t): measures(f, t) for t in (1, 2, 4)}


def digest(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def survey(folder, prints):
    with (HERE.parent / "multimix/results/editions.csv").open() as f:
        rows = list(csv.DictReader(f))
    results = defaultdict(dict)
    for v in rows:
        p = folder / (v["edition"] + ".mp3")
        if digest(p) != v["sha256"]:
            raise ValueError("Edition changed")
        results[v["case_id"]][v["edition"]] = calc(p)
    for key, values in results.items():
        p = prints / key / "lift/mix.flac"
        if p.is_file():
            values["lift"] = dict(sha256=digest(p), **calc(p))
    return results


def grouped(results):
    out = {}
    for key in ["1", "2", "4"]:

        def row(q, key=key):
            return np.array([q[key][k] for k in BANDS])

        pool = []
        paired = []
        for items in results.values():
            x = np.median([row(q) for k, q in items.items() if k != "lift"], axis=0)
            pool.append(x)
            if "lift" in items:
                paired.append([x, row(items["lift"])])
        diff = np.array(paired)
        out[key] = dict(
            zip(
                BANDS,
                [
                    {
                        "all_reference": p.round(3).tolist(),
                        "paired_reference": r.round(3).tolist(),
                        "lift": y.round(3).tolist(),
                        "larger_in_reference": c.tolist(),
                    }
                    for p, r, y, c in zip(
                        np.median(pool, axis=0),
                        *np.median(diff, axis=0),
                        (diff[:, 0] > diff[:, 1]).sum(axis=0),
                        strict=True,
                    )
                ],
                strict=True,
            )
        )
    return out


if __name__ == "__main__":
    folder, prints, out = map(Path, sys.argv[1:])
    z = survey(folder, prints)
    result = {
        "works": len(z),
        "editions": sum(len(v) - ("lift" in v) for v in z.values()),
        "paired": sum("lift" in v for v in z.values()),
        "grouped": grouped(z),
        "measurements": z,
    }
    out.write_text(json.dumps(result, indent=2) + "\n")
    print(result["works"], result["editions"], result["paired"], result["grouped"]["2"])
