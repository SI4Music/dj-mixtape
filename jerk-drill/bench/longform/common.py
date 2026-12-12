"""Group-level inference and pinned source files for the long-form studies."""

import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
FILES = {
    "pop.zip": (
        "1799e7a56ba48d3f9d27833505b9b1d80539b2668bd9333867ab4d927ce3a6a0",
        "https://codeload.github.com/Dsqvival/hierarchical-structure-analysis/zip/3a8d0d096e8dd2f62e38e48500bf0b230eeca585",
    ),
    "expect.zip": (
        "3375fe26cac55cdd53fa5c872ed3a562a8bb0e4b254bbc52644c74554aaed0f2",
        "https://codeload.github.com/mtpearce/musical-expectation-data/zip/fec00dc0d3263029e2a72c7d70d0ad3231c25afd",
    ),
    "data_pleasure_2023.csv": (
        "ff97da8a7ace84e6a03700f2f47664d7df07a1aec70a7dabcfb5c8fefc14a404",
        "https://osf.io/download/5s8wg/",
    ),
    "data_surprise_2023.csv": (
        "0f15548401362183bdad53c46292045d05ac5a25edac2a09764b9775a1a8a36c",
        "https://osf.io/download/ztgfe/",
    ),
}


def verify(folder, key):
    path = Path(folder) / key
    if hashlib.sha256(path.read_bytes()).hexdigest() != FILES[key][0]:
        raise ValueError(f"Unexpected content for {key}")
    return path


def interval(scores):
    x = np.asarray(scores, float)
    if not len(x) or not np.isfinite(x).all():
        raise ValueError("Invalid group values")
    rng = np.random.default_rng(56147)
    means = rng.choice(x, size=(5000, len(x))).mean(1)
    return [round(float(v), 5) for v in [x.mean(), *np.quantile(means, [0.025, 0.975])]]


def write(out, report):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2, allow_nan=False) + "\n")


if __name__ == "__main__":
    from urllib.request import urlopen

    dest = Path(sys.argv[1])
    dest.mkdir(exist_ok=True, parents=True)
    for name, (_, url) in FILES.items():
        path = dest / name
        if not path.exists():
            with urlopen(url, timeout=60) as source:
                path.write_bytes(source.read())
        print(verify(dest, name))
