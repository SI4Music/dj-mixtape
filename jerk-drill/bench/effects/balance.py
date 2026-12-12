"""Recheck the development pass against frozen same-song references and prior mixes."""

import argparse
import csv
import sys
from pathlib import Path

from reference import ROOT, dump, measure, motion

sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.source import digest, load


def sample(work, case):
    loc = work / "shaped" / case
    score = load(loc / "score.json")
    source = work / "authored" if case == "authored" else work / "prints" / case
    if score["shape"]["parent"] != digest(source / "score.json"):
        raise ValueError("Check the parent score")
    score.pop("shape")
    if score != load(source / "score.json"):
        raise ValueError("The performance experiment changed the FX score")
    delivery = load(loc / "print.json")["delivery"]
    if delivery["mix"]["sha256"] != digest(loc / "mix.flac"):
        raise ValueError("Check export")
    if (
        abs(delivery["mix"]["lufs_i"] - delivery["before"]["lufs_i"]) > 0.201
        or delivery["mix"]["true_peak_dbtp"] > -1.2
    ):
        raise ValueError("Check levels")
    return dict(**measure(loc / "mix.flac"), **motion(loc / "mix.flac"))


def table(folder):
    relative = list(csv.DictReader((folder / "relative.csv").open()))
    cases = sorted({r["case_id"] for r in relative})
    return relative, cases + ["authored"]


def compute(archive, relative):
    rows = []
    for m in archive:
        name = m["case_id"]
        case = name if name != "authored" else "db-6bbc63b179"
        for x in relative:
            if x["case_id"] != case:
                continue
            key = x["feature"]
            baseline = float(x["authored" if name == "authored" else "revised"])
            target = float(x["median"])
            value = float(m[key])
            rows.append(
                {
                    "case_id": name,
                    "song": x["song"],
                    "feature": key,
                    "versions": int(x["versions"]),
                    "before": baseline,
                    "after": value,
                    "reference_median": target,
                    "earlier_gap": round(baseline - target, 6),
                    "new_gap": round(value - target, 6),
                    "error_change": round(
                        abs(value - target) - abs(baseline - target), 6
                    ),
                }
            )
    return rows


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    relative, cases = table(args.out)
    archive = [dict(case_id=k, **sample(args.work, k)) for k in cases]
    dump(args.out / "shape.csv", archive)
    dump(args.out / "balance.csv", compute(archive, relative))
