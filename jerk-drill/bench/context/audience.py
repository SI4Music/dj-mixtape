"""Independent ratings of continuation, musical tension and the appeal of repetition."""

import csv
import io
import itertools
import sys
import xml.etree.ElementTree as ET
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

# isort: split
from sources import TABLES, checked, write


def ci(values):
    x = np.array(values, float)
    if x.ndim != 1 or len(x) < 2 or not np.isfinite(x).all():
        raise ValueError("Require finite units")
    z = np.random.default_rng(10017).choice(x, (5000, len(x))).mean(1)
    return np.round([x.mean(), *np.quantile(z, [0.025, 0.975])], 5).tolist()


def path(root, k):
    return checked(root / k, TABLES[k][1])


def avg_by(rows, condition, keys, channels):
    table = defaultdict(lambda: defaultdict(list))
    for r in rows:
        table[r[keys]][r[condition]].append([r[n] for n in channels])
    return {
        i: {k: np.mean(v, axis=0) for k, v in groups.items()}
        for i, groups in table.items()
    }


def comparison(table, a, b, channels):
    matched = [t[a] - t[b] for t in table.values() if a in t and b in t]
    return dict(
        units=len(matched),
        **{k: ci(vals) for k, vals in zip(channels, np.array(matched).T, strict=True)},
    )


def aesthetics(root):
    with path(root, "stevmfiles_data.csv").open(encoding="utf-8-sig") as f:
        raw = list(csv.DictReader(f, delimiter=";"))
    rows = []
    cols = ["liking", "beauty", "interest", "fluency", "subjective_complexity"]
    for r in raw:
        if r["MS1"] != "0" or r["MS3"] != "0":
            continue
        row = {k: float(r[k].replace(",", ".")) for k in cols}
        row["fluency"] = 11 - row["fluency"]
        kind, material = r["audio_stimuli"].split("_", 1)
        assert kind == r["repetition_type"]
        rows.append(dict(row, listener=r["participant"], kind=kind, material=material))
    by = avg_by(rows, "kind", "listener", cols)
    assert all(len(q) == 6 for q in by.values())
    means = {
        k: np.mean([q[k] for q in by.values()], 0).round(5).tolist()
        for k in sorted(next(iter(by.values())))
    }
    contrasts = {
        a + "_minus_" + b: comparison(by, a, b, cols)
        for a, b in [
            ("rondo", "verbatim"),
            ("rondo", "control"),
            ("early", "late"),
            ("verbatim", "control"),
        ]
    }
    # Repeated units in two designs. The filename suffix specifies the source motif IDs.
    for name in cols:
        for r in rows:
            r[name] -= np.mean(
                [v[cols.index(name)] for v in by[r["listener"]].values()]
            )
    inventory = avg_by(rows, "kind", "material", cols)
    pairs = {
        a + "_minus_" + b: comparison(inventory, a, b, cols)
        for a, b in itertools.combinations(("early", "late", "alternate"), 2)
    }
    return {
        "rows": len(rows),
        "listeners": len(by),
        "stimuli": len({(r["kind"], r["material"]) for r in rows}),
        "columns": cols,
        "means": means,
        "within_listener": contrasts,
        "same_source_ids": pairs,
    }


def tension(root):
    with zipfile.ZipFile(path(root, "rzyatfiles_1_Behavioral Rating.zip")) as z:
        book = io.BytesIO(z.read("Behavioral Rating/data/bh_lmm.xlsx"))
    with zipfile.ZipFile(book) as z:
        ss = [
            x.text
            for x in ET.fromstring(z.read("xl/sharedStrings.xml")).iterfind(".//{*}t")
        ]

        def decode(c):
            val = c.find("{*}v").text
            return ss[int(val)] if c.get("t") == "s" else float(val)

        table = [
            [decode(c) for c in r]
            for r in ET.fromstring(z.read("xl/worksheets/sheet1.xml")).iterfind(
                ".//{*}row"
            )
        ]
    rows = []
    for v in table[1:]:
        row = dict(zip(table[0], v, strict=True))
        if row["subject"] in (12, 16, 27):
            continue
        row["cell"] = row["local"] + "_" + row["global"]
        rows.append(row)
    out = {}
    for w in range(1, 6):
        items = [r for r in rows if r["timewindow"] == w]
        table = avg_by(items, "cell", "subject", ["tension"])
        assert all(len(s) == 4 for s in table.values())

        def stats(v):
            effect_a = np.array([t["con_in"][0] - t["con_con"][0] for t in v.values()])
            effect_b = np.array([t["in_in"][0] - t["in_con"][0] for t in v.values()])
            return {
                "global_when_local_congruent": ci(effect_a),
                "global_when_local_incongruent": ci(effect_b),
                "interaction": ci(effect_a - effect_b),
            }

        out[str(w)] = dict(
            means={
                k: round(float(np.mean([q[k][0] for q in table.values()])), 6)
                for k in sorted(next(iter(table.values())))
            },
            **stats(table),
        )
    return {
        "n": len(rows),
        "listeners": len(table),
        "items": len({r["item"] for r in rows}),
        "windows": out,
    }


def item_id(name):
    return name.removesuffix(".mp3")


def prediction(root, include_trials=False):
    with path(root, "prediction_repo.csv").open() as f:
        released = defaultdict(Counter)
        for row in csv.DictReader(f):
            released[row["exp_subject_id"]][
                (int(row["Trial_Nr"]), row["scramble"], row["response"])
            ] += 1
    trials = []
    duplicates = 0
    conflict = 0
    repeated = 0
    for s, counts in sorted(released.items()):
        with (root / "reports" / (s + ".csv")).open() as f:
            raw = [
                r for r in csv.DictReader(f) if r["Task_Name"].startswith("Prediction_")
            ]
        present = Counter()
        repeats = Counter(r["clip"] for r in raw)
        assert len(raw) == 30
        for r in raw:
            (label,) = [x for k, x in r.items() if k.startswith("scramble_p_") and x]
            (order,) = [
                x for k, x in r.items() if k.startswith("correct_incorrect_p_") and x
            ]
            present[int(float(r["Trial_Nr"])), label, r["response"] or "NA"] += 1
            mismatched = r["clip"].split("_")[1] != label
            conflict += int(mismatched)
            repeated += int(repeats[r["clip"]] > 1)
            if not r["choice"]:
                continue
            first = order.startswith("correct_")
            chosen = int(r["response"] == "Correct")
            assert chosen == int((r["choice"] == "First") == first)
            trials.append(
                {
                    "listener": s,
                    "item": item_id(r["clip"]),
                    "condition": label,
                    "assigned": chosen,
                    "first": first,
                    "clean": repeats[r["clip"]] == 1 and not mismatched,
                }
            )
        assert present == counts or present + present == counts
        duplicates += int(present != counts)
    clean = [v for v in trials if v["clean"]]

    def per_listener(entries):
        table = avg_by(entries, "condition", "listener", ["assigned"])
        return {
            "shares": {
                k: ci([v[k][0] for v in table.values()]) for k in ("1B", "2B", "8B")
            },
            "gain": comparison(table, "8B", "2B", ["assigned"])["assigned"],
        }

    out = {
        "participants": len(released),
        "extra_blocks_in_processed": duplicates,
        "raw_rows": len(released) * 30,
        "answered": len(trials),
        "label_mismatch": conflict,
        "both_appearances": repeated,
        "clean_answered": len(clean),
        "all": per_listener(trials),
        "clean": per_listener(clean),
    }
    items = {}
    for r in clean:
        rec = items.setdefault(
            r["item"], {"target_first": [0, 0], "target_second": [0, 0]}
        )
        rec["target_first" if r["first"] else "target_second"][1 - r["assigned"]] += 1
    out["both_positions"] = sum(
        all(sum(q) > 0 for q in record.values()) for record in items.values()
    )
    return (
        (out, dict(sorted(items.items())), clean)
        if include_trials
        else (out, dict(sorted(items.items())))
    )


def remember(root):
    with path(root, "memory_repo.csv").open() as f:
        data = list(csv.DictReader(f))
    groups = Counter(r["exp_subject_id"] for r in data)
    # A sensitivity analysis leaves out IDs with more than one full block.
    d = avg_by(
        [
            {
                "listener": r["exp_subject_id"],
                "condition": r["scramble"],
                "hit": int(r["response"] == "Correct"),
            }
            for r in data
            if r["response"] != "NA" and groups[r["exp_subject_id"]] == 30
        ],
        "condition",
        "listener",
        ["hit"],
    )
    return {
        "single_block_ids": len(d),
        "all_ids": len(groups),
        "rates": {k: ci([v[k][0] for v in d.values()]) for k in ("1B", "2B", "8B")},
        "gain": comparison(d, "8B", "2B", ["hit"])["hit"],
    }


if __name__ == "__main__":
    root, dest = map(Path, sys.argv[1:])
    p, items = prediction(root)
    write(dest / "choices.json", items)
    write(
        dest / "audience.json",
        {
            "prediction": p,
            "memory": remember(root),
            "aesthetics": aesthetics(root),
            "tension": tension(root),
        },
    )
