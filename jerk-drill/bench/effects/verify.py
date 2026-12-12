"""Check the frozen control results, aggregation and score provenance without downloading music."""

import csv
import hashlib
import json
from pathlib import Path
from statistics import mean, median

from balance import compute

D = Path(__file__).resolve().parent / "results"


def read(name):
    with (D / name).open() as f:
        return list(csv.DictReader(f))


def load(name):
    return json.loads((D / name).read_text())


def sha(name):
    return hashlib.sha256((D / name).read_bytes()).hexdigest()


def check():
    s = load("summary.json")
    rows = read("songs.csv")
    assert len(rows) == len({r["case_id"] for r in rows}) == s["songs"] == 9
    for k in [
        "first",
        "active",
        "moved",
        "bypassed",
        "weak_before",
        "weak_after",
        "arrivals",
        "watch",
    ]:
        assert sum(int(r[k]) for r in rows) == s[k]
    for k in s:
        if k.startswith("median_"):
            assert median(float(r[k[7:]]) for r in rows) == s[k]
    for r in rows:
        n = r["case_id"] + ".json"
        p = load("plans/" + n)
        assert sha("proposals/" + n) == p["parent_sha256"]
        assert sha("plans/" + n) == r["score_hash"]
        assert sha("bank.json") == p["inputs"]["bank"]
        assert sum(not e.get("bypass", False) for e in p["events"]) == int(r["active"])
        a = load(n)
        for phase, key in [("first", "first"), ("final", "active")]:
            assert a[phase]["events"] == int(r[key])
        assert a["final"]["listener_status"] == "unrated"
        assert abs(float(r["reference_lufs"]) - float(r["print_lufs"])) < 0.201
        assert float(r["peak_dbtp"]) <= -1.2
        assert float(r["baseline_null_db"]) < -88
    assert sha("score.json") == load("performance.json")["shape"]["parent"]
    assert sha("performance.json") != sha("score.json")
    assert load("session.json")["performance_residual_db"] < -90
    assert len(read("med-effects.csv")) == 205
    for k, d in load("med-tags.json").items():
        table = [
            r for r in read("med-tags-by-work.csv") if r["tag"] + " " + r["metric"] == k
        ]
        assert len(table) == d["works"]
        assert sum(int(r["pairs"]) for r in table) == d["pairs"]
        assert (
            abs(mean(float(r["directional_agreement"]) for r in table) - d["song_mean"])
            < 0.000006
        )
    contrasts = read("balance.csv")
    rebuilt = compute(read("shape.csv"), read("relative.csv"))
    assert len(rebuilt) == len(contrasts) == 54
    for a, b in zip(rebuilt, contrasts):
        assert a["case_id"] == b["case_id"] and a["feature"] == b["feature"]
        for key in ("before", "after", "earlier_gap", "new_gap", "error_change"):
            assert abs(float(a[key]) - float(b[key])) < 1.0e-6
    for x in contrasts:
        if x["case_id"] == "authored":
            assert (
                abs(
                    float(x["error_change"])
                    - load("worked-comparison.json")["comparison"][x["feature"]][
                        "error_change"
                    ]
                )
                < 0.000002
            )
    listen = load("listening.json")["pairs"]
    assert len(listen) == 14 and sum(x["identity"] for x in listen) == 1
    assert all(x["spread_lu"] < 0.031 for x in listen)
    print(
        "Verified nine scores and first passes, MED attributes, 54 backing contrasts and 14 listening pairs."
    )


if __name__ == "__main__":
    check()
