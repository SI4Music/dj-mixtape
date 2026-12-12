"""Reopen original-only renders and compare the first and revised placement policies."""

import argparse
import csv
import sys
from collections import Counter
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.fx import inputs
from producer.fx_audit import checks, scores
from producer.source import digest, load, save


def evaluate(case, sessions, work, bank, custom=False):
    box = work / "prints" / case if not custom else work / "authored"
    session = work / "baselines" / case
    brief = sessions / case / "brief.json"
    before = work / "scores" / (case + ".json")
    doc = load(brief)
    p, lead, roles, data, _ = inputs(brief, session, before, bank)
    first = scores(lead, p, roles, data, doc)
    del lead
    final = checks(brief, session, box, bank)
    plan = load(box / "score.json")
    receipt = load(box / "print.json")
    m = final["measurements"]
    changes = Counter(e["action"] for e in plan.get("changes", []))
    pulls = [
        r["arrival_delta_db"]
        for r in final["cues"]
        if r["arrival_delta_db"] is not None
    ]
    row = dict(
        case_id=case,
        duration_s=round(doc["frames"] / 44100, 3),
        first=first["events"],
        active=final["events"],
        weak_before=len(first["warnings"]),
        weak_after=len(final["warnings"]),
        moved=changes["moved"],
        bypassed=changes["bypassed"],
        before_share=first["measurements"]["wet_share"],
        **m,
        arrivals=len(pulls),
        arrival_median_db=round(float(np.median(pulls)), 4) if pulls else None,
        print_lufs=final["levels"]["mix"]["lufs_i"],
        reference_lufs=final["levels"]["before"]["lufs_i"],
        peak_dbtp=final["levels"]["mix"]["true_peak_dbtp"],
        baseline_null_db=receipt["previous_master"]["residual_db"],
        watch=len(final["watch"]),
        brief_hash=digest(brief),
        score_hash=digest(box / "score.json"),
        master_hash=receipt["delivery"]["mix"]["sha256"],
    )
    return row, {"first": first, "final": final}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ["sessions", "work", "bank", "out"]:
        p.add_argument("--" + name, type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    registry = {
        r["case_id"]: r
        for r in csv.DictReader((ROOT.parent / "multimix/data/work.csv").open())
    }
    rows = []
    for case in sorted(f.stem for f in (a.work / "scores").glob("db-*.json")):
        row, details = evaluate(case, a.sessions, a.work, a.bank)
        row.update(song=registry[case]["song"], genre=registry[case]["source_genre"])
        rows.append(row)
        save(a.out / (case + ".json"), details)
        print(
            case,
            row["active"],
            row["guard_delta_db"],
            row["arrival_median_db"],
            flush=True,
        )
    if len(rows) != 9:
        raise ValueError("The locked pilot expects all nine sessions")
    with (a.out / "songs.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    summary = {"songs": len(rows), "responses": 0}
    for k in [
        "first",
        "active",
        "weak_before",
        "weak_after",
        "moved",
        "bypassed",
        "arrivals",
        "watch",
    ]:
        summary[k] = sum(r[k] for r in rows)
    for k in [
        "before_share",
        "raw_share",
        "wet_share",
        "shift_share",
        "guard_delta_db",
        "wet_change_db",
        "active_s",
        "arrival_median_db",
        "mono_share",
        "sub_share",
    ]:
        summary["median_" + k] = float(
            np.median([r[k] for r in rows if r[k] is not None])
        )
    summary["max_spread_lu"] = max(
        round(abs(r["print_lufs"] - r["reference_lufs"]), 3) for r in rows
    )
    summary["max_peak_dbtp"] = max(r["peak_dbtp"] for r in rows)
    summary["shift_higher"] = sum(r["shift_share"] > r["wet_share"] for r in rows)
    summary["revision_lower_share"] = sum(
        r["before_share"] > r["wet_share"] for r in rows
    )
    save(a.out / "summary.json", summary)
    row, details = evaluate("db-6bbc63b179", a.sessions, a.work, a.bank, True)
    save(a.out / "authored.json", dict(summary=row, **details))


if __name__ == "__main__":
    main()
