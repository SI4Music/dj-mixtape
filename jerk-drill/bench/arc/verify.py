"""Recompute the decisions and recorded controls offline. No source recordings are required."""

import argparse
import csv
import sys
from itertools import permutations
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import arc, trajectory
from producer.source import load


def check(write=False):
    folder = ROOT / "results"
    previous = ROOT.parent / "listener/results"
    names = {
        r["case_id"]: r["song"]
        for r in csv.DictReader((ROOT.parent / "expression/results/songs.csv").open())
    }
    output = []
    count = 0
    for c, title in names.items():
        choice = load(previous / "song" / (c + ".json"))
        active = choice["reviews"]["balanced"]["selection"]
        file = folder / "songs" / (c + ".json")
        row = {"work": title, "id": c, "current": active}
        if not file.is_file():
            assert c == "db-1890ef317b"
            output.append(dict(row, status="ineligible", selected="current"))
            continue
        result = load(file)
        data = result["data"]
        reference = data["current"]
        assert reference["sha256"] == choice["evidence"][active]["sha256"]
        assert len({take["sha256"] for take in data.values()}) == 3
        assert max(abs(t["lufs"] - reference["lufs"]) for t in data.values()) <= 0.201
        for take in data.values():
            assert take["peak"] <= -1.0
            assert np.isfinite(take["curve"]["activation"]).all()
            assert [x["bar"] for x in take["curve"]["returns"]] == result["plan"][
                "returns"
            ]
            assert len(take["curve"]["activation"]) == len(
                reference["curve"]["activation"]
            )
        names_map = {k: k for k in data}
        v = arc.decide(data, "current")
        assert v == result["judgment"] and v["listener_votes"] == 0
        goals = arc.intention(data, v, names_map)
        assert "Whole-song movement" in arc.review(data, v, names_map)
        for perm in permutations(data):
            other = arc.decide({k: data[k] for k in perm}, "current")
            assert (
                other["selection"] == v["selection"] and other["status"] == v["status"]
            )
            count += 1
        for r in result["probes"]:
            assert r["actual"]["detected"] == r["attenuated"]["detected"]
        row.update(
            status=v["status"],
            selected=v["selection"],
            provisional=v["front_runner"],
            final_current=reference["curve"]["returns"][-1]["lift"],
            final_lift=data["lift"]["curve"]["returns"][-1]["lift"],
            lift_direction=goals["lift"]["directional_check"],
            delay_direction=goals["suspension"]["directional_check"],
            suspension_ms=data["suspension"]["curve"]["returns"][-1]["entry_ms"],
            kick_checks=sum(i["actual"]["detected"] for i in result["probes"]),
            shifted_false_accepts=sum(i["late"]["detected"] for i in result["probes"]),
            new_replies=sum(
                x["reply"] is not None
                for seq in result["plan"]["ideas"].values()
                for x in seq["returns"]
            ),
            listener_votes=0,
        )
        output.append(row)
    assert count == 54 and len(output) == 10
    f = folder / "decisions.csv"
    columns = list(max(output, key=len))
    if write:
        with f.open("w", newline="") as out:
            w = csv.DictWriter(out, fieldnames=columns)
            w.writeheader()
            w.writerows(output)
    else:
        with f.open() as stream:
            assert list(csv.DictReader(stream)) == [
                {k: str(r.get(k, "")) for k in columns} for r in output
            ]
    deam = load(folder / "deam.json")
    with (folder / "deam.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert (
        len(rows) == deam["songs"] == 58
        and len({r["artist"] for r in rows}) == deam["artists"]
    )
    for key, entry in deam.items():
        if isinstance(entry, dict):
            assert abs(np.mean([float(r[key]) for r in rows]) - entry["mean"]) < 0.00001
    assert load(trajectory.MODEL)["features"] == trajectory.NAMES
    m = load(folder / "reply.json")["tests"]
    assert len({v["sha256"] for v in m.values()}) == 3
    change = [
        a["Musicality"] - b["Musicality"]
        for a, b in zip(m["written"]["observations"], m["swapped"]["observations"])
    ]
    assert min(change) < 0 < max(change)
    print(
        "Verified",
        count,
        "decision orders, DEAM aggregates, matched-file controls and the melody intervention",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    check(p.parse_args().write)
