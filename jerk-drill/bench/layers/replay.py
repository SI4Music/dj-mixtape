"""Recreate the nine local planning trials and isolate the cost of deeper ducking."""

import argparse
import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from copy import deepcopy
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer import layers
from producer.bank import DEFAULT
from producer.fx_score import STOCK
from producer.layer_audit import audit
from producer.layer_sound import WET
from producer.source import digest, load, save


def check(item):
    case, paths, folder = item
    p = {k: Path(v) for k, v in paths.items() if v}
    brief, session, printed = p["brief"], p["session"], p["printed"]
    kit = p.get("kit", DEFAULT)
    file = folder / (case + ".json")
    layers.plan(brief, session, printed, file, kit)
    score = load(file)
    doc, song, stamp = layers.parent(brief, session, printed, kit)
    if layers.reserve(score["events"], song["events"])[1]:
        raise ValueError("An answer was covered")
    tracks, before, checks = layers.rebuild(
        brief,
        session,
        printed,
        kit,
        p.get("fx_score"),
        p.get("bank", STOCK),
        p.get("previous"),
        doc,
        song,
        stamp,
    )
    trials = {}
    for name in ("draft", "deeper"):
        version = deepcopy(score)
        if name == "deeper":
            version["duck_db"] = layers.PROTECTED.copy()
        wet = np.zeros_like(before)
        space = np.zeros_like(before)
        quiet = {}
        for bus, x, silent in layers.buses(version, doc, tracks, ()):
            if bus in WET:
                wet += x
            else:
                space += x
            if silent:
                quiet[bus] = silent
        trials[name] = audit(tracks["lead"], before, space, wet)
        trials[name]["quiet"] = quiet
        del x, wet, space
    row = {
        "master": stamp["master"],
        "score": digest(file),
        "prior_effects": bool(stamp["effects"]),
        "cues": dict(Counter(e["bus"] for e in score["events"])),
        "withheld": score["withheld"],
        "checks": checks,
        "trials": trials,
    }
    save(folder / (case + ".result.json"), row)
    return case, row


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("manifest", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--jobs", type=int, default=1)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=False, parents=True)
    rows = json.loads(args.manifest.read_text())
    if not rows or any(Path(k).name != k or not k for k in rows):
        raise ValueError("Use short unique case IDs")
    results = {}
    with ProcessPoolExecutor(args.jobs) as pool:
        for key, row in pool.map(
            check, [(k, v, args.out) for k, v in sorted(rows.items())]
        ):
            print(
                key,
                [t["returns_near_direct_s"] for t in row["trials"].values()],
                flush=True,
            )
            results[key] = row
    save(args.out / "planning.json", results)
