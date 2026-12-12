"""Record-specific variation for the archived Chuc Phuc Cho Em original-only session."""

import argparse
import json
from pathlib import Path

import numpy as np


def write(score, brief):
    if abs(brief["bars"][136]["start"] - 197.32) > 0.001 or brief["frames"] != 12240495:
        raise ValueError("This score belongs to the archived Chuc Phuc Cho Em clock")
    # Replace three earlier sends at these openings. Keep the first hook unanswered.
    for e in score["events"]:
        if any(abs(e["at"] - t) < 0.03 for t in [216.59, 251.47, 260.8875]):
            e["bypass"] = True

    def phrase(name, t, dur, level, pan, notes, reason):
        i = int(
            np.searchsorted([b["start"] for b in brief["bars"]], t, side="right") - 1
        )
        score["events"].append(
            {
                "id": name,
                "kind": "phrase",
                "at": t,
                "seconds": dur,
                "beat_s": 0.36,
                "bar": i,
                "db": level,
                "pan": pan,
                "source_s": 199.25,
                "source_hz": 391.2,
                "notes": notes,
                "reason": reason,
            }
        )

    phrase(
        "first-reply",
        205.18,
        0.42,
        -9,
        -0.30,
        [[0, 76, 0.39, 1], [0.51, 74, 0.46, 0.74]],
        "E and D in the rest after the sung descent",
    )
    phrase(
        "expanded",
        216.57,
        0.68,
        -9,
        0.32,
        [[0, 79, 0.39, 0.82], [0.5, 76, 0.4, 1], [1, 74, 0.65, 0.82]],
        "Extend the descent from G",
    )
    phrase(
        "new-key",
        251.47,
        0.42,
        -9,
        -0.29,
        [[0, 78, 0.39, 1], [0.5, 76, 0.44, 0.75]],
        "Lift the response by two semitones after the modulation",
    )
    phrase(
        "resolution",
        260.88,
        0.45,
        -10,
        0.31,
        [[0, 76, 0.38, 0.85], [0.51, 73, 0.55, 1]],
        "Resolve at C sharp before the next entry",
    )
    phrase(
        "last-return",
        271.24,
        2.67,
        -9,
        0.34,
        [
            [0, 73, 0.85, 0.76],
            [1.5, 76, 0.45, 0.71],
            [2, 78, 1.2, 1],
            [3.75, 81, 0.7, 0.78],
            [4.5, 80, 0.45, 0.67],
            [5, 78, 1.9, 0.96],
        ],
        "Finish the answer as a full phrase once the lead releases",
    )
    phrase(
        "last-echo",
        274.12,
        2.39,
        -13,
        -0.3,
        [[0, 73, 0.65, 0.92], [1.5, 69, 0.45, 0.72], [2, 66, 1.95, 0.95]],
        "Leave the final half bar clear",
    )
    score["events"].sort(key=lambda v: v["at"])
    score["intent"] = (
        "Answer the E–D descent, follow the lifted key, complete the phrase after the singer stops."
    )
    return score


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for field in ("score", "brief", "out"):
        p.add_argument(field, type=Path)
    a = p.parse_args()
    if a.out.exists():
        raise FileExistsError(a.out)
    a.out.write_text(
        json.dumps(
            write(json.loads(a.score.read_text()), json.loads(a.brief.read_text())),
            indent=2,
            ensure_ascii=False,
        )
        + "\n"
    )
