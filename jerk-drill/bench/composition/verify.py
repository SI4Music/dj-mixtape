"""Reproduce the release-independent composition checks from the archived event lists."""

from csv import DictReader
from pathlib import Path

from evaluate import summarize
from producer.compose_audit import event_summary, statements
from producer.source import digest, load

ROOT = Path(__file__).resolve().parent / "results"


def verify():
    with (ROOT / "songs.csv").open() as f:
        table = list(DictReader(f))
    assert len(table) == len({row["case_id"] for row in table}) == 9
    assert summarize(table) == load(ROOT / "summary.json")
    for row in table:
        key = row["case_id"] + ".json"
        p = ROOT / "scores" / key
        assert digest(p) == row["score"]
        s = load(p)
        assert s["pitch_map"] == digest(ROOT / "maps" / key) and s["blueprint"] is None
        assert (
            float(row["spread"]) <= 0.201
            and float(row["peak"]) <= -1.2
            and float(row["prior_null_db"]) < -88
        )
        facts = event_summary(s["events"])
        for k, value in facts.items():
            if k != "events_by_lane":
                assert value == float(row["after_" + k])
        assert all(e["matches_intent"] for e in statements(s))
    d = load(ROOT / "directed.json")
    assert digest(ROOT / "design.json") == d["blueprint"]
    assert digest(ROOT / "directed.json") == load(ROOT / "receipt.json")["score"]
    assert event_summary(d["events"]) == load(ROOT / "session.json")["composition"]
    assert all(e["matches_intent"] for e in statements(d))
    pairs = load(ROOT / "listening.json")["pairs"]
    assert len(pairs) == 12 and sum(p["identity"] for p in pairs) == 1
    assert max(p["spread_lu"] for p in pairs) <= 0.03
    print(
        "Checked nine automatic scores, the directed arrangement, all receipts and the listening manifest."
    )


if __name__ == "__main__":
    verify()
