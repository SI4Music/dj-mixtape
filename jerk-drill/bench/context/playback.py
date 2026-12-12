"""Decode and meter each listening condition from a delivered HTML file."""

import argparse
import base64
import hashlib
import io
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

# isort: split
from responses import verify
from sources import HERE, write

sys.path.insert(0, str(HERE.parents[1] / "scripts"))
# isort: split
from producer.blind import measure
from producer.source import SR


def decode(d):
    b = base64.b64decode(d["data"], validate=True)
    if hashlib.sha256(b).hexdigest() != d["sha"]:
        raise ValueError("Audio hash mismatch")
    x, sr = sf.read(io.BytesIO(b), dtype="float32")
    if sr != SR or x.ndim != 2 or x.shape[1] != 2:
        raise ValueError("Check channels and sample rate")
    return x


def h(a):
    return hashlib.sha256(a.tobytes()).hexdigest()


def replay(page, header):
    verify(header)
    raw = page.read_text().split("const D=", 1)[1]
    data, _ = json.JSONDecoder().raw_decode(raw)
    if (
        {k: data[k] for k in header} != header
        or data["base"]["sha"] != header["base_hash"]
        or [[x["sha"] for x in p] for p in data["patches"]] != header["patch_hashes"]
    ):
        raise ValueError("The page does not match the manifest")
    base = decode(data["base"])
    if len(base) != SR * data["seconds"]:
        raise ValueError("Wrong decoded length")
    patch = [[decode(x) for x in q] for q in data["patches"]]

    def mix(c, t):
        y = base.copy()
        for j, (left, right) in enumerate(data["clips"]):
            which = t if j == len(patch) - 1 else data["histories"][c][j]
            if which == 0:
                continue
            x = patch[j][which - 1]
            start = data["patches"][j][which - 1]["at"] * SR
            ids = np.arange(round(left * SR), round(right * SR))
            f = np.clip(
                np.minimum(ids / SR - left, right - ids / SR) / data["fade"], 0, 1
            )
            y[ids] += f[:, None] * (x[ids - start] - y[ids])
        return y

    rows = []
    with tempfile.TemporaryDirectory() as tmp:
        for c in range(len(data["histories"])):
            for t in range(3):
                y = mix(c if c != 2 else 0, t)
                if c == 2:
                    y = y[data["short_start"] * SR :].copy()
                    y[: round(SR * 0.04)] *= np.linspace(0, 1, round(SR * 0.04))[
                        :, None
                    ]
                f = Path(tmp) / "test.wav"
                sf.write(f, y, SR, subtype="FLOAT")
                stats = measure(f)
                if stats["true_peak_dbtp"] >= -1:
                    raise ValueError("Insufficient headroom")
                # In the demonstration the last six seconds contain the complete edited window.
                split = round(data["clips"][-1][0] * SR) - (
                    0 if c != 2 else data["short_start"] * SR
                )
                lead = round((data["seconds"] - 6) * SR) - (
                    0 if c != 2 else data["short_start"] * SR
                )
                suffix = None
                if c != 2:
                    suffix = h(y[round(data["clips"][0][1] * SR) :])
                rows.append(
                    dict(
                        tail_after_first_sha=suffix,
                        history=c,
                        ending=t,
                        seconds=len(y) / SR,
                        first_part_sha=h(y[: min(lead, split)]),
                        last_eight_sha=h(y[-8 * SR :]),
                        **stats,
                    )
                )
    for c in range(len(data["histories"])):
        if len({r["first_part_sha"] for r in rows if r["history"] == c}) != 1 or (
            c < 3 and len({r["last_eight_sha"] for r in rows if r["ending"] == c}) != 1
        ):
            raise ValueError("Shared waveform drift")
        if np.ptp([r["lufs_i"] for r in rows if r["history"] == c]) > 0.2:
            raise ValueError("Playback loudness mismatch")
    if (
        len({r["first_part_sha"] for r in rows}) != len(data["histories"])
        or len({r["last_eight_sha"] for r in rows}) != 3
    ):
        raise ValueError("An intended audio change disappeared")
    if len(data["histories"]) == 5:
        for pair in [(0, 4), (1, 3)]:
            for t in range(3):
                if (
                    len(
                        {
                            r["tail_after_first_sha"]
                            for r in rows
                            if r["ending"] == t and r["history"] in pair
                        }
                    )
                    != 1
                ):
                    raise ValueError("A late sound changed with the first cue")
    return rows


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    for key in ["page", "manifest", "output"]:
        cli.add_argument(key, type=Path)
    args = cli.parse_args()
    if args.output.exists():
        raise FileExistsError("Save to a new path")
    write(args.output, replay(args.page, json.loads(args.manifest.read_text())))
