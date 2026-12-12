"""Recompute the public listening controls from local music, with no reference or rating input."""

import argparse
import csv
import hashlib
import io
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.ears import Ears
from producer.source import digest


def med(folder):
    mapping = {digest(p): p for p in folder.rglob("*.mp3")}
    with (ROOT.parent / "multimix/data/med-features.csv").open() as f:
        for identity in csv.DictReader(f):
            sha = identity["sha256"]
            yield {"recording": identity["recording"], "sha256": sha}, mapping[sha]


def prefs(file):
    import duckdb

    if (
        digest(file)
        != "aec358fd4545f29fa3b18e4b5ccb6ce3c476f89a3847edf0eebf7dfc53c8b29b"
    ):
        raise ValueError("Use MusicPrefs shard 00000 of 00012")
    with duckdb.connect(config={"threads": 1}) as db:
        q = db.execute("select audio,system,prompt from read_parquet(?)", [str(file)])
        while row := q.fetchone():
            audio, system, prompt = row
            yield (
                {
                    "name": audio["path"],
                    "system": system,
                    "prompt_hash": hashlib.sha256(prompt.encode()).hexdigest(),
                },
                io.BytesIO(audio["bytes"]),
            )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("mode", choices=["med", "prefs"])
    ap.add_argument("source", type=Path)
    ap.add_argument("models", type=Path)
    ap.add_argument("output", type=Path)
    a = ap.parse_args()
    both = a.mode == "med"
    judge = Ears(a.models, ("meta", "laion") if both else ("meta",))
    rows = []
    for label, f in (med if both else prefs)(a.source):
        audio, sr = sf.read(f, dtype="float32")
        rows.append({**label, **judge.hear(audio, sr, pad_short=both)})
    if not both:
        rows.sort(key=lambda x: x["name"])
    a.output.mkdir(exist_ok=True, parents=True)
    with (a.output / (a.mode + "-features.csv")).open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
