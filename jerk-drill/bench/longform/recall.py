"""Retrieve real pre-segmented melodic returns. Phrase labels are hidden until scoring."""

import re
import sys
import zipfile
from collections import Counter, defaultdict

import numpy as np

# isort: split
from common import interval, verify, write

# isort: split
from producer import memory


def songs(path):
    with zipfile.ZipFile(path) as z:
        root = z.namelist()[0]
        cpp = z.read(root + "seg.cpp").decode()
        triple = set(
            map(
                int, re.search(r"time_signature_inThree = \{([^}]+)", cpp)[1].split(",")
            )
        )
        for i in range(1, 910):

            def read(n, i=i):
                return z.read(root + f"POP909/{i:03}/" + n + ".txt").decode().strip()

            p, t = [], []
            cursor = 0
            for line in read("melody").splitlines():
                pitch, dur = map(int, line.split())
                if pitch and dur > 0:
                    p.append(pitch)
                    t.append(cursor)
                cursor += dur
            labels = [read(f"human_label{j}") for j in (1, 2)]
            yield i, 12 if i in triple else 16, np.array(p), np.array(t), labels


def train(data):
    rows = defaultdict(Counter)
    for _, _, p, _, _ in data:
        v = memory.steps(p).tolist()
        for i, y in enumerate(v):
            for k in range(min(i, 2) + 1):
                rows[tuple(v[i - k : i])][y] += 1
    return {
        ",".join(map(str, k)): [v[i] for i in range(-12, 13)]
        for k, v in sorted(rows.items())
        if v.total() >= 16
    }


def grade(scores, good):
    return float(good[np.isclose(scores, np.max(scores), rtol=0, atol=1e-10)].mean())


def test(song, n):
    sid, meter, notes, times, labels = song
    for view, text in enumerate(labels, 1):
        starts = re.findall(r"([a-zA-Z])(\d+)", text)
        if not starts:
            continue
        assert "".join(k + l for k, l in starts) == text
        cursor = 0
        prev = []
        for label, length in starts:
            start = cursor
            cursor += int(length)
            if not label.isupper():
                continue
            lo, hi = np.searchsorted(times, [start * meter, cursor * meter])
            if hi - lo < n + 1:
                continue
            p, t = notes[lo : lo + n], times[lo : lo + n]
            sig = memory.signature(p, t)
            pool = [x for x in prev if x[0] + 16 <= start]
            # Restrict the benchmark to recurrences unavailable in the preceding 16 bars.
            recent = any(x[1] == label and x[0] + 16 > start for x in prev)
            good = np.array([x[1] == label for x in pool], bool)
            if label != "X" and not recent and np.any(good) and not np.all(good):
                prior = np.stack([x[2] for x in pool])
                scores = memory.similarities(sig, prior)
                row = {k: grade(v, good) for k, v in scores.items()}
                row.update(chance=float(good.mean()), latest=float(good[-1]))
                # Controlled perturbation at test time. Same family, all pitches raised five semitones.
                shifted = memory.similarities(memory.signature(p + 5, t), prior)
                for k in ["literal", "relative", "hybrid"]:
                    row["up5_" + k] = grade(shifted[k], good)
                # The ninth/fifth note was withheld, including its timing.
                wanted = notes[lo + n] - p[-1]
                guess = np.array([x[3] for x in pool]) == wanted
                row["next_latest"] = float(guess[-1])
                row["next_mode"] = float(wanted == 0)
                row["next_hybrid"] = grade(scores["hybrid"], guess)
                changed = float(scores["literal"][good].max()) < 1
                yield view, sid, row, changed, start - pool[np.flatnonzero(good)[-1]][0]
            prev.append((start, label, sig, notes[lo + n] - p[-1]))


def results(rows):
    grouped = defaultdict(list)
    for _, i, r, *_ in rows:
        grouped[i].append(r)
    values = {
        k: np.array([np.mean([r[k] for r in rs]) for rs in grouped.values()])
        for k in rows[0][2]
    }
    return {
        "songs": len(grouped),
        "questions": len(rows),
        "median_gap_bars": float(np.median([r[-1] for r in rows])),
        "scores": {k: interval(v) for k, v in values.items()},
        "paired": {
            a + " minus " + b: interval(values[a] - values[b])
            for a, b in [
                ("hybrid", "literal"),
                ("hybrid", "latest"),
                ("relative", "literal"),
                ("next_hybrid", "next_latest"),
            ]
        },
    }


if __name__ == "__main__":
    data = list(songs(verify(sys.argv[1], "pop.zip")))
    write(
        sys.argv[3],
        {"source": "Dai et al. POP909 melody intervals", "counts": train(data)},
    )
    doc = {}
    for n in [4, 8]:
        rows = [q for song in data for q in test(song, n)]
        for view in [1, 2]:
            sub = [r for r in rows if r[0] == view]
            doc[f"{n}_notes_view_{view}"] = {
                "all": results(sub),
                "no_exact_match": results([r for r in sub if r[3]]),
            }
    write(sys.argv[2], doc)
