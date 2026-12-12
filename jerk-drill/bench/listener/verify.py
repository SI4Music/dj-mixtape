"""Replay decisions, label permutations, excerpt alignment and negative controls offline."""

import argparse
import csv
import sys
from itertools import permutations
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import audition, verdict
from producer.source import load


def check(write=False):
    folder = ROOT / "results"
    with (ROOT.parent / "expression/results/songs.csv").open() as f:
        names = {v["case_id"]: v["song"] for v in csv.DictReader(f)}
    rows = []
    count = 0
    for group, n in (("song", 10), ("phrase", 2)):
        paths = sorted((folder / group).glob("*.json"))
        assert len(paths) == n
        for path in paths:
            record = load(path)
            evidence = record["evidence"]
            local = group == "phrase"
            assert bool(record["site"]) == local
            assert len({entry["sha256"] for entry in evidence.values()}) == len(
                evidence
            )
            for aim in verdict.WEIGHTS:
                vote = audition.assess(evidence, "G", aim, local)
                assert vote == record["reviews"][aim] and vote["listener_votes"] == 0
                for order in permutations(evidence):
                    r = verdict.decide({k: evidence[k] for k in order}, "G", aim, local)
                    assert all(
                        r[t] == vote[t] for t in ("selection", "front_runner", "status")
                    )
                    count += 1
            main = record["reviews"]["balanced"]
            assert "Automated listening" in audition.review(
                main, {k: k for k in evidence}
            )
            rows.append(
                {
                    "work": names[path.stem],
                    "case": path.stem,
                    "scope": group,
                    "prints": len(evidence),
                    "pairs": len(main["comparisons"]),
                    "status": main["status"],
                    "selected": main["selection"],
                    "first": main["front_runner"],
                    "vocal": record["reviews"]["vocal"]["selection"],
                    "movement": record["reviews"]["movement"]["selection"],
                    "human_votes": 0,
                }
            )
    assert sum(x["prints"] for x in rows[:10]) == 32
    assert sum(x["status"] == "switch" for x in rows[:10]) == 2
    assert all(x["status"] == "hold" for x in rows[10:])
    probes = load(folder / "controls.json")
    assert len(probes) == 2
    for case, records in probes.items():
        original = load(folder / "song" / (case + ".json"))["evidence"]["G"]["windows"][
            1
        ]
        for k, v in records["original"].items():
            assert v == original[k]
            if k != "centre":
                assert abs(v - records["attenuated"][k]) < 0.00001
        for act in ("repeat", "lowpass", "reversed"):
            for k in ("CE", "PQ", "Musicality"):
                assert records[act][k] < original[k]
    if write:
        with (folder / "decisions.csv").open("w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    else:
        with (folder / "decisions.csv").open() as f:
            assert list(csv.DictReader(f)) == [
                {k: str(v) for k, v in r.items()} for r in rows
            ]
    print(
        f"Replayed {len(rows)} groups, {count} order and priority combinations, {len(probes)} probe groups"
    )


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("--write", action="store_true")
    check(a.parse_args().write)
