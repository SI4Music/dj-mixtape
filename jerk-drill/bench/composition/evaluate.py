"""Recheck each original-only performance and report motion and score differences per work."""

import argparse
import csv
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
sys.path.insert(0, str(ROOT.parent / "effects"))
from producer.compose_audit import event_summary, statements
from producer.performance import validate
from producer.source import digest, load, save
from reference import dump, measure, motion


def compact(events):
    info = event_summary(events)
    info.pop("events_by_lane")
    return info


def summarize(rows):
    result = {}
    for k in (
        "unique_patterns",
        "bass_seconds",
        "long_slides",
        "glides",
        "crowded_hits",
        "bass_motion",
        "top_motion",
    ):
        a = [float(r["before_" + k]) for r in rows]
        b = [float(r["after_" + k]) for r in rows]
        result[k] = {
            "before_median": median(a),
            "after_median": median(b),
            "increased": sum(x < y for x, y in zip(a, b)),
            "decreased": sum(x > y for x, y in zip(a, b)),
        }
    return result


def collection(work, sessions, baselines, out):
    songs = list(csv.DictReader((ROOT.parent / "effects/results/songs.csv").open()))
    rows = []
    for song in songs:
        case = song["case_id"]
        p = work / "prints" / case
        chart = load(p / "composition.json")
        m = load(work / "maps" / (case + ".json"))
        doc = sessions / case / "brief.json"
        if chart["brief"] != digest(doc) or chart["blueprint"] is not None:
            raise ValueError("Use a clean automatic run")
        validate(chart, load(doc))
        r = load(p / "receipt.json")
        if r["score"] != digest(p / "composition.json") or not all(
            e["matches_intent"] for e in statements(chart)
        ):
            raise ValueError("Changed chart")
        a = compact(load(baselines / case / "edit-score.json")["events"])
        b = compact(chart["events"])
        for label, record in [("before", a), ("mix", b)]:
            file = p / (label + ".flac")
            if digest(file) != r["levels"][label]["sha256"]:
                raise ValueError("Changed print")
            record.update(motion(file))
        rows.append(
            dict(
                case_id=case,
                song=song["song"],
                bars=len(chart["form"]),
                motif=" ".join(m["motif"]["names"]) if m["motif"] else "",
                candidate_calls=len(m["instances"]),
                strong_calls=sum(e["similarity"] >= 0.67 for e in m["instances"]),
                statements=len(chart["statements"]),
                prior_null_db=r["baseline_reconstruction"]["residual_db"],
                spread=round(
                    abs(r["levels"]["mix"]["lufs_i"] - r["levels"]["before"]["lufs_i"]),
                    3,
                ),
                peak=r["levels"]["mix"]["true_peak_dbtp"],
                **{"before_" + k: v for k, v in a.items()},
                **{"after_" + k: v for k, v in b.items()},
                score=r["score"],
                mix=digest(p / "mix.flac"),
                source=digest(p / "before.flac"),
            )
        )
        print(case, b["long_slides"], b["overlap"], flush=True)
    dump(out / "songs.csv", rows)
    save(out / "summary.json", summarize(rows))


def references(work, out):
    registry = list(
        csv.DictReader((ROOT.parent / "effects/results/relative.csv").open())
    )
    result = []
    for key, path in [
        ("previous", "return/before"),
        ("first", "lift/mix"),
        ("new", "return/mix"),
        ("late", "late/mix"),
    ]:
        f = work / (path + ".flac")
        scan = {**measure(f), **motion(f)}
        for row in registry:
            if row["case_id"] != "db-6bbc63b179":
                continue
            metric = row["feature"]
            result.append(
                {
                    "take": key,
                    "feature": metric,
                    "value": scan[metric],
                    "reference_low": row["lo"],
                    "reference_high": row["hi"],
                    "reference_median": row["median"],
                    "signed_gap": round(scan[metric] - float(row["median"]), 6),
                    "sha256": scan["sha256"],
                }
            )
    dump(out / "references.csv", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ["work", "sessions", "baselines", "out"]:
        p.add_argument(key, type=Path)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    references(a.work, a.out)
    collection(a.work, a.sessions, a.baselines, a.out)
