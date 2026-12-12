"""External transfer to public user decisions. No fitting on Arena responses."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from learn import FIELDS, stats, summary


def build(folder, out):
    index = json.loads((folder / "arena_index.json").read_text())
    groups = {r["user"]: j for j, r in enumerate(index)}
    tab = []
    for r in index:
        a, b = json.loads((folder / "features" / (r["id"] + ".json")).read_text())
        row = {
            "battle": r["id"],
            "stratum": "related" if r["style"] else "other",
            "vocal": int(r["vocal"]),
            "group": groups[r["user"]],
            "label": r["choice"],
            "pre": int(r["prebaked"]),
            "listened10": int(r["seconds"] >= 10),
            "prefix_a": a["hash"],
            "prefix_b": b["hash"],
        }
        for i, (l, rr) in enumerate(zip(a["windows"], b["windows"])):
            row.update({k + str(i): round(l[k] - rr[k], 7) for k in FIELDS})
        tab.append(row)
    assert len(tab) == 668
    with out.open("w") as fp:
        w = csv.DictWriter(fp, tab[0])
        w.writeheader()
        w.writerows(tab)


def evaluate(folder):
    model = json.loads((folder / "pair_model.json").read_text())
    rows = list(csv.DictReader((folder / "arena.csv").open()))
    assert len(rows) == len({r["battle"] for r in rows}) == 668
    assert tuple(model["fields"]) == FIELDS
    d = np.array(
        [[[float(r[k + str(i)]) for k in FIELDS] for i in range(3)] for r in rows]
    )
    m = d @ model["musicality"]["beta"]
    f = d @ model["fidelity"]["beta"]
    y = np.array([{"A": 1, "B": -1, "TIE": 0, "BOTH_BAD": 0}[r["label"]] for r in rows])
    g = np.array([r["group"] for r in rows])

    def mask(k, v):
        return np.array([r[k] == v for r in rows])

    report = {
        "users": len(set(g)),
        "prefixes": len({row[k] for row in rows for k in ["prefix_a", "prefix_b"]}),
        "identical_prefixes": sum(r["prefix_a"] == r["prefix_b"] for r in rows),
    }
    for name, take in [
        ("all", y != 99),
        ("related", mask("stratum", "related")),
        ("other", mask("stratum", "other")),
        ("vocal", mask("vocal", "1")),
        ("instrumental", mask("vocal", "0")),
        ("both10", mask("listened10", "1")),
        ("different_heads", m.mean(1) * f.mean(1) < 0),
        ("stable", abs(np.sign(m).sum(1)) == 3),
    ]:
        res = {
            "n": int(take.sum()),
            "ratings": dict(Counter(r["label"] for r, use in zip(rows, take) if use)),
        }
        for k, p in [
            ("music", m.mean(1)),
            ("sound", f.mean(1)),
            ("first", m[:, 0]),
            ("middle", m[:, 1]),
            ("late", m[:, 2]),
            ("difference", (m - f).mean(1)),
        ]:
            res[k] = summary(p, y, take, g)
        ok = take & (y != 0)
        res["music_minus_sound"] = stats(
            0.5 * y[ok] * (np.sign(m[ok].mean(1)) - np.sign(f[ok].mean(1))), g[ok]
        )
        res["stable_rate"] = round(float(np.mean(abs(np.sign(m[take]).sum(1)) == 3)), 6)
        report[name] = res
    return report


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    if len(sys.argv) > 2:
        build(Path(sys.argv[2]), folder / "arena.csv")
    report = evaluate(folder)
    (folder / "arena.json").write_text(json.dumps(report, indent=2) + "\n")
    for k in ("all", "related", "other", "different_heads", "stable"):
        print(k, report[k]["ratings"], report[k]["music"], report[k]["sound"]["mean"])
