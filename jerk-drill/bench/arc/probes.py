"""Repeat attack checks and a displaced timestamp control on the same master."""

import argparse
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import arc, performance, turns
from producer.bank import DEFAULT, samples
from producer.source import SR, digest, load, save


def probes(brief, session, folder, kit=DEFAULT):
    score = load(folder / "composition.json")
    doc = performance.verify(brief, session, score, kit)
    events = score["events"]
    points = turns.sites(doc, score)
    file = folder / "mix.flac"
    receipt = load(folder / "receipt.json")
    if (
        not points
        or digest(file) != receipt["levels"]["mix"]["sha256"]
        or digest(folder / "composition.json") != receipt["score"]
    ):
        raise ValueError("Supply the same eligible incumbent print")
    template = samples(kit, score["kit"]["names"])["kick"]
    rows = []
    for j in points:
        t = next(
            e["time"] for e in events if e["lane"] == "kick" and j <= e["bar"] < j + 2
        )
        dt = (doc["bars"][j]["end"] - doc["bars"][j]["start"]) / 16
        start = round((t - 0.39) * SR)
        x, sr = sf.read(file, start=start, frames=SR, dtype="float32")
        if sr != SR or x.shape != (SR, 2):
            raise ValueError("Incompatible print")
        mono = x.mean(1)
        time = t - start / SR
        rows.append(
            {
                "start": doc["bars"][j]["start"],
                "initial": arc.measure_kick(mono, template, time, dt, isolate=False),
                "actual": arc.measure_kick(mono, template, time, dt),
                "late": arc.measure_kick(mono, template, time - dt, dt),
                "attenuated": arc.measure_kick(mono * 0.5, template, time, dt),
            }
        )
    return rows


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for name in ("brief", "session", "parent", "out"):
        a.add_argument(name, type=Path)
    a.add_argument("--kit", type=Path, default=DEFAULT)
    args = a.parse_args()
    save(args.out, probes(args.brief, args.session, args.parent, args.kit))
