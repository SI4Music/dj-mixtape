"""Verify reported effects, splits, null controls, exports and print evidence offline."""

import csv
import hashlib
import json

# isort: split
from common import HERE, interval


def read(k):
    return json.loads((HERE / "results" / f"{k}.json").read_text())


def verify():
    p = read("pleasure")
    assert p["chords"] == 1009 and p["songs"] == 30 and p["matched"]["pairs"] == 160
    for topic in ["surprise", "pleasure"]:
        x = p[topic]
        for k, v in x["by_song"].items():
            assert len(v) == p["songs"]
            assert (
                max(
                    abs(a - b)
                    for a, b in zip(interval(v), x["mean_spearman"][k], strict=True)
                )
                < 0.00002
            )
    assert p["surprise"]["paired_changes"]["history minus combined"][1] > 0
    assert p["pleasure"]["paired_changes"]["history minus combined"][1] < 0
    assert (
        p["matched"]["difference_of_rises"][1]
        > 0
        > p["matched"]["endpoint_difference"][1]
    )
    order = read("order")
    assert order["all"]["controls"] == 4289 and order["same_triples"]["controls"] == 696
    assert (
        order["same_triples"]["agreement"]["trigram"] == [0.5] * 3
        and order["same_triples"]["agreement"]["memory"][1] > 0.5
    )
    for v in [1, 2]:
        r = read("recall")[f"8_notes_view_{v}"]
        assert r["all"]["scores"]["relative"] == r["all"]["scores"]["up5_relative"]
        assert (
            r["all"]["scores"]["hybrid"][0] > r["no_exact_match"]["scores"]["hybrid"][0]
        )
        for k, n in [("transfer", 300), ("first_test", 309)]:
            h = read("forecast")[k]
            assert h[f"{v}_all"]["songs"] == n
            assert (
                h[f"{v}_new"]["probes"] + h[f"{v}_return"]["probes"]
                == h[f"{v}_all"]["probes"]
            )
            assert h[f"{v}_new"]["guard_minus_all"][2] < 0
            assert h[f"{v}_return"]["guard_minus_all"][1] > 0
    assert read("probes")["responses"] == 2049
    audio = read("audio")
    assert len(audio["songs"]) == 34 and audio["shuffle"][0][1] > 0.5
    assert abs(audio["human_pairs"]["T"]["mean"][0] - 0.540936) < 0.00001
    with (HERE / "results/drill.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len({x["case_id"] for x in rows}) == 10 and all(
        x["long_repeat"] == "True" for x in rows
    )
    assert [
        sum(int(r[k]) for r in rows) for k in ("statements", "tested", "wrong_or_tied")
    ] == [105, 271, 15]
    trial = read("session")
    cells = trial["cells"]
    assert len({x["audio"] for x in cells}) == 4
    for k in ("context_sha", "last_eight_sha"):
        assert len({x[k] for x in cells}) == 2
    for i, x in enumerate(cells):
        exp = x["experiment"]
        assert i == 2 * exp["cue"] + exp["reply"] and exp["preference"] is None
        assert x["context_sha"] == cells[2 * (i // 2)]["context_sha"]
        assert x["last_eight_sha"] == cells[i % 2]["last_eight_sha"]
        assert abs(x["playback_lufs"] + 19) < 0.05 and x["playback_peak"] < -1
        assert (
            exp["delay_bars"] == 27
            and exp["strongest_template"] == exp["tested_notes"] == 12
        )
        assert trial["initial_check"][i]["strongest_template"] == 11
        assert exp["guarded_bits"] == cells[i % 2]["experiment"]["guarded_bits"]
    score = read("return")
    assert score["listener_preference"] is None and score["audio"] == cells[2]["audio"]
    assert score["experiment"] == cells[2]["experiment"]
    for key, sha in json.loads((HERE / "checksums.json").read_text()).items():
        assert hashlib.sha256((HERE / key).read_bytes()).hexdigest() == sha, key
    print(
        "Long-form studies, audio controls and trace verified. No listener votes for the new takes."
    )


if __name__ == "__main__":
    verify()
