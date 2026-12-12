"""Replay published comparisons and check that no automatic vote entered the song decisions."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from arena_eval import evaluate
from choice import overview
from probes import summarize
from producer.audition import assess
from producer.musicality import FIELDS
from producer.source import digest, load
from producer.taste import MODEL

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "results"


def replay():
    controlled = OUT / "one"
    d = load(controlled / "decision.json")
    assert assess(load(controlled / "evidence.json"), d["anchor"], d["aim"], True) == d
    change = load(controlled / "result.json")
    assert change["added"] == 1 and change["unchanged"] == 2176
    assert (
        change["arrivals"]["restored"]["detected"]
        and not change["arrivals"]["late"]["detected"]
    )
    second = load(controlled / "taste.json")
    assert second["selection"] == d["selection"] and d["status"] == "hold"
    panel = next(iter(second["challenges"].values()))
    assert (
        len(panel["passages"]) == 1 and panel["kick_seconds"] == change["event"]["time"]
    )
    assert len(panel["shift_margins"]) == 3 and min(panel["shift_margins"]) > 0
    assert d["challenges"][0]["margin"] < 0
    levels = load(OUT / "listening.json")
    assert (
        len(levels) == 6 and max(abs(p["lufs"] + 19) for r in levels for p in r) < 0.03
    )
    assert evaluate(OUT) == load(OUT / "arena.json")
    tree = load(OUT / "mixes.json")
    assert overview(tree["works"]) == tree["methods"]
    assert (
        overview([{"artist": w["artist"], "methods": w["two"]} for w in tree["works"]])
        == tree["two"]
    )
    assert sum(w["panels"] for w in tree["works"]) == 647
    assert len(list(csv.DictReader((OUT / "oof.csv").open()))) == 2515
    counts = Counter()
    for n in range(12):
        tab = list(csv.DictReader((ROOT / f"features/prefs/shard{n}.csv").open()))
        assert len(tab) == 420
        assert np.isfinite([[float(row[k]) for k in FIELDS] for row in tab]).all()
        counts.update(row["seconds"] for row in tab)
    assert counts == {"5.11": 1440, "10.242": 2160, "29.92": 1440}
    assert load(OUT / "structure.json")["S004"]["gaps"] == [[80.7, 85.3]]
    assert len(load(OUT / "briefs.json")["all"]["works"]) == 5
    official = {
        r["case_id"]: r["song"]
        for r in csv.DictReader((ROOT.parent / "expression/results/songs.csv").open())
    }
    rows = []
    grouped = {"discovery": [], "stress": []}
    for file in sorted((OUT / "songs").glob("db-*.json")):
        for mode, item in load(file).items():
            c = file.stem
            base = load(
                ROOT.parent
                / ("arc" if mode == "discovery" else "listener")
                / ("results/songs" if mode == "discovery" else "results/song")
                / file.name
            )
            if mode == "discovery":
                decision = base["judgment"]
                anchor = base["data"]["current"]
            else:
                decision = base["reviews"]["balanced"]
                anchor = base["evidence"]["G"]
            note = item["critique"]
            assert note["model"] == digest(MODEL) and note["listener_votes"] == 0
            assert (
                note["selection"] == decision["selection"]
                and note["decision"] == decision["status"]
            )
            assert item["reference"] == anchor["sha256"] and [
                t["centre"] for t in item["tests"]
            ] == [w["centre"] for w in anchor["windows"]]
            grouped[mode].extend(item["tests"])
            for k, r in note["challenges"].items():
                assert not decision["vetoes"][k] and len(r["passages"]) == 3
                assert r["usable"] and all(
                    not q["flags"] for p in r["passages"] for q in p["view"]
                )
                assert r["shift_flip"] == (
                    min(r["shift_margins"]) < 0 < max(r["shift_margins"])
                )
                assert abs(r["music"] - np.mean(r["shift_margins"])) < 1e-6
                rows.append(
                    {
                        "work": official[c],
                        "case_id": c,
                        "context": "returns" if mode == "discovery" else "song",
                        "decision": note["decision"],
                        "selected": note["selection"],
                        "alternative": k,
                        "musicality": r["music"],
                        "fidelity": r["sound"],
                        "opposed": r["music"] * r["sound"] < 0,
                        "shift_flip": r["shift_flip"],
                        "focus_seconds": r["focus"],
                        "test": r["question"],
                        "new_votes": 0,
                    }
                )
    assert (
        len(rows) == 40
        and sum(v["opposed"] for v in rows) == 15
        and sum(v["shift_flip"] for v in rows) == 14
    )
    probe = {k: summarize(v) for k, v in grouped.items()}
    assert (
        sum(
            r["held"]
            for n, r in probe["stress"].items()
            if n.startswith(("loop", "lowpass"))
        )
        == 180
    )
    return rows, probe


if __name__ == "__main__":
    rows, probe = replay()
    if "--write" in sys.argv:
        with (OUT / "drill.csv").open("w") as f:
            w = csv.DictWriter(f, rows[0])
            w.writeheader()
            w.writerows(rows)
        (OUT / "controls.json").write_text(json.dumps(probe, indent=2) + "\n")
    assert load(OUT / "controls.json") == probe
    assert list(csv.DictReader((OUT / "drill.csv").open())) == [
        {k: str(v) for k, v in row.items()} for row in rows
    ]
    print(
        "Verified 5040 clips, 668 Arena comparisons, MED aggregates, 40 drill challenges and 348 synthetic controls."
    )
