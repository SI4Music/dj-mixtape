"""Replay the phrase choices, performance transforms and reported denominators offline."""

import csv
import sys
from pathlib import Path
from statistics import median

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import articulation, compose_audit, direction
from producer.blind import stamp
from producer.source import digest, load

D = ROOT / "results"


def rows(name):
    with (D / name).open() as f:
        return list(csv.DictReader(f))


def verify():
    songs = rows("songs.csv")
    scans = rows("prints.csv")
    assert len(songs) == len({r["case_id"] for r in songs}) == 10
    pools = []
    for s in songs:
        case = s["case_id"]
        clips = {r["take"]: r for r in scans if r["case_id"] == case}
        refs = [r for t, r in clips.items() if len(t) > 1]
        if refs:
            pools.append((clips, refs))
        for style, k, prefix in [("kinetic", "D", "new"), ("flow", "G", "flow")]:
            folder = D / style / case
            log = load(folder / "decisions.json")
            chart = load(folder / "played.json")
            assert (
                chart["blueprint"] == digest(folder / "design.json")
                and log["played"] == digest(folder / "played.json")
                and log["written"] == digest(folder / "written.json")
            )
            assert chart["performance"]["profile_sha256"] == digest(
                articulation.PROFILE
            )
            assert (
                chart["brief"] == log["brief"]
                and chart["pitch_map"] == log["vocal_map"]
            )
            parts = log["segments"]
            assert [i for v in parts for i in range(v["start"], v["stop"])] == list(
                range(int(s["bars"]))
            )
            route, losses = direction.decide([v["local"] for v in parts])
            assert route == [v["choice"] for v in parts] and losses == [
                v["path_loss"] for v in parts
            ]
            assert all(v["matches_intent"] for v in compose_audit.statements(chart))
            e = compose_audit.event_summary(chart["events"])
            assert e["bass_seconds"] == float(s[prefix + "_bass_s"])
            assert e["events_by_lane"].get("pluck", 0) == int(s[prefix + "_pluck"])
            assert e["overlap"] == e["crowded_hits"] == e["long_slides"] == 0
            assert abs(float(clips[k]["lufs_i"]) - float(clips["A"]["lufs_i"])) <= 0.2
    trials = load(D / "listening.json")
    assert trials.pop("study") == stamp(trials) and len(trials["pairs"]) == 15
    assert (
        sum(p["identity"] for p in trials["pairs"]) == 1
        and max(p["spread_lu"] for p in trials["pairs"]) <= 0.06
    )
    assert len(pools) == 6 and sum(len(r) for _, r in pools) == 15
    assert len([r for r in scans if len(r["take"]) == 1]) == 38
    for name in ["low_db", "bass_motion", "dyn_db"]:
        print(
            name,
            [
                round(
                    median(
                        abs(float(c[k][name]) - median(float(v[name]) for v in refs))
                        for c, refs in pools
                    ),
                    3,
                )
                for k in "ADG"
            ],
        )
    print(
        "Verified 20 plans, 38 print records, 15 release records and 15 listening pairs."
    )


if __name__ == "__main__":
    verify()
