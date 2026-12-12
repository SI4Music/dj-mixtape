"""First encounters only. Local aggregation for the listening conditions."""

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path

import numpy as np

# isort: split
from sources import write

QUESTIONS = ("fit", "recognition", "surprise", "release", "enjoyment")
# Each key is the history (0, 1 or short) followed by the ending (0, 1 or space).

CONTRASTS = {
    "change_minus_repeat": {"01": 0.5, "10": 0.5, "00": -0.5, "11": -0.5},
    "change_minus_space": {"01": 0.5, "10": 0.5, "02": -0.5, "12": -0.5},
    "repeat_minus_space": {"00": 0.5, "11": 0.5, "02": -0.5, "12": -0.5},
    "change_gain_over_short": {
        "01": 0.5,
        "10": 0.5,
        "02": -0.5,
        "12": -0.5,
        "20": -0.5,
        "21": -0.5,
        "22": 1,
    },
    "any_reply_gain_over_short": {
        "00": 0.25,
        "01": 0.25,
        "10": 0.25,
        "11": 0.25,
        "02": -0.5,
        "12": -0.5,
        "20": -0.5,
        "21": -0.5,
        "22": 1,
    },
    "short_end_bias": {"20": 1, "21": -1},
    "same_answer_0_changed_cue": {"10": 1, "00": -1},
    "same_answer_1_changed_cue": {"01": 1, "11": -1},
    "space_cue_difference": {"02": 1, "12": -1},
}


ORDER = {
    "latest_minus_first_once_each": {"31": 0.5, "40": 0.5, "30": -0.5, "41": -0.5},
    "first_cue_match_holding_second": {
        "00": 0.25,
        "41": 0.25,
        "30": 0.25,
        "11": 0.25,
        "01": -0.25,
        "40": -0.25,
        "31": -0.25,
        "10": -0.25,
    },
    "second_cue_match_holding_first": {
        "00": 0.25,
        "31": 0.25,
        "40": 0.25,
        "11": 0.25,
        "01": -0.25,
        "30": -0.25,
        "41": -0.25,
        "10": -0.25,
    },
    "mixed_space_difference": {"32": 1, "42": -1},
}


def verify(m):
    n = len(m["cues"])
    design = [[0] * n, [1] * n, []] + ([[0, 1], [1, 0]] if n == 2 else [])
    if m.get("histories") != design:
        raise ValueError("Check history assignments")
    payload = {k: v for k, v in m.items() if k != "study"}
    if (
        m.get("schema") != "context-study-1"
        or m.get("dimensions") != list(QUESTIONS)
        or hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
        != m.get("study")
        or not 0 < m["short_start"] < m["target"] < m["seconds"]
    ):
        raise ValueError("Use the unedited manifest from this study")


def valid(d, m):
    if not isinstance(d, dict) or d.get("schema") != "context-response-1":
        return "format"
    if d.get("study") != m["study"]:
        return "other_study"
    if not isinstance(d.get("session"), str) or not re.fullmatch(
        "[0-9a-f]{32}", d["session"]
    ):
        return "session"
    for key in ("first", "complete", "blind"):
        if d.get(key) is not True:
            return "requires_" + key
    if type(d.get("interruptions")) is not int or d["interruptions"] != 0:
        return "interrupted"
    if any(
        type(d.get(k)) is not int
        or d[k] not in range(len(m["histories"]) if k == "history" else 3)
        for k in ("history", "ending")
    ):
        return "assignment"
    start = m["short_start"] if d["history"] == 2 else 0
    seconds = m["seconds"] - start
    if (
        any(type(d.get(k)) is not int for k in ("start", "seconds"))
        or d["start"] != start
        or d["seconds"] != seconds
    ):
        return "duration"
    elapsed = d.get("elapsed")
    if (
        type(elapsed) not in (int, float)
        or not 0 < elapsed < seconds + 3
        or not math.isfinite(elapsed)
        or abs(elapsed - seconds) > 2
    ):
        return "clock"
    a = d.get("answers")
    if (
        not isinstance(a, dict)
        or set(a) != set(QUESTIONS)
        or any(type(v) is not int or not 1 <= v <= 7 for v in a.values())
    ):
        return "ratings"
    return None


def summarize(manifest, entries):
    verify(manifest)
    blocked = Counter()
    seen = {}
    conflicts = set()
    for d in entries:
        why = valid(d, manifest)
        if why:
            blocked[why] += 1
            continue
        key = d["session"]
        if key in seen:
            if seen[key] != d:
                conflicts.add(key)
            blocked["duplicate_session"] += 1
        else:
            seen[key] = d
    arms = [f"{h}{e}" for h in range(len(manifest["histories"])) for e in range(3)]
    rows = {k: [] for k in arms}
    for key, d in seen.items():
        if key in conflicts:
            blocked["conflict"] += 1
            continue
        rows[str(d["history"]) + str(d["ending"])].append(
            [d["answers"][n] for n in QUESTIONS]
        )
    avg = {}
    samples = {}
    counts = {k: len(v) for k, v in rows.items()}
    for arm, seq in rows.items():
        if not seq:
            continue
        x = np.array(sorted(seq), float)
        avg[arm] = x.mean(axis=0)
        if len(x) >= 2:
            rng = np.random.default_rng(729 + int(arm))
            idx = rng.integers
            samples[arm] = np.concatenate(
                [x[idx(len(x), size=(100, len(x)))].mean(axis=1) for _ in range(50)]
            )
    estimates = {}
    for name, weights in (CONTRASTS | (ORDER if len(arms) == 15 else {})).items():
        missing = sorted(set(weights) - avg.keys())

        def diff(source, weights=weights):
            return sum(source[k] * w for k, w in weights.items())

        effect = diff(avg) if not missing else None
        bounds = (
            np.quantile(diff(samples), [0.025, 0.975], axis=0)
            if set(weights) <= samples.keys()
            else None
        )
        estimates[name] = {
            "missing": missing,
            "minimum_n": min(counts[k] for k in weights),
            "by_question": {
                q: {
                    "mean_difference": round(float(effect[i]), 5)
                    if effect is not None
                    else None,
                    "interval": bounds[:, i].round(5).tolist()
                    if bounds is not None
                    else None,
                }
                for i, q in enumerate(QUESTIONS)
            },
        }
    return {
        "study": manifest["study"],
        "primary": "fit / change_minus_repeat",
        "included": sum(counts.values()),
        "excluded": dict(sorted(blocked.items())),
        "cells": {
            k: {
                "n": counts[k],
                "means": dict(zip(QUESTIONS, avg[k].round(5).tolist()))
                if k in avg
                else None,
            }
            for k in arms
        },
        "contrasts": estimates,
        "decision": None,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("manifest", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("responses", nargs="*", type=Path)
    args = cli.parse_args()
    if args.output.exists():
        raise FileExistsError(
            "Save a new aggregate without replacing any earlier material"
        )

    def read():
        for p in args.responses:
            try:
                yield json.loads(p.read_text())
            except (ValueError, UnicodeError):
                yield None

    write(args.output, summarize(json.loads(args.manifest.read_text()), read()))
