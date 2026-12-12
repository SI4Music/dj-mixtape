"""Ask which of two equally large changes actually occurred on a delayed melodic return."""

import re
import sys
import zipfile
from collections import defaultdict
from pathlib import Path

import numpy as np

# isort: split
from audience import ci
from sources import HERE, write

sys.path.insert(0, str(HERE.parent / "longform"))
# isort: split
from common import verify
from recall import songs, train

# isort: split
from producer import memory


def harmony(z, sid):
    text = z.read(z.namelist()[0] + f"POP909/{sid:03}/finalized_chord.txt").decode()
    grid = []
    for line in text.splitlines():
        if line.strip():
            pcs = set(
                map(int, re.findall(r"\d+", line.partition("[")[2].partition("]")[0]))
            )
            grid.extend([pcs] * (int(line.split()[-1]) * 4))
    return grid


def cases(song, grid, counts):
    sid, meter, notes, times, analyses = song
    for view, text in enumerate(analyses, 1):
        start = 0
        history = []
        for family, size in re.findall(r"([a-zA-Z])(\d+)", text):
            pos = start
            start += int(size)
            if not family.isupper():
                continue
            i, j = np.searchsorted(times, [pos * meter, start * meter])
            current = notes[i:j].tolist()
            earlier = [x for x in history if x[0] == family and family != "X"]
            if earlier and pos - earlier[-1][1] >= 16 and len(current) >= 4:
                ref = earlier[-1][2]
                shift = current[0] - ref[0]
                # Hide the first pitch differing from a translated earlier prefix.
                k = next(
                    (n for n, (a, b) in enumerate(zip(ref, current)) if a + shift != b),
                    None,
                )
                if k is not None and k >= 3:
                    literal = ref[k] + shift
                    real = current[k]
                    mirror = 2 * literal - real
                    before = current[:k]
                    if (
                        abs(literal - real) <= 5
                        and max(abs(real - before[-1]), abs(mirror - before[-1])) <= 12
                        and 35 <= mirror <= 95
                        and 35 <= real <= 95
                    ):
                        limit = i + k
                        chord = (
                            grid[times[limit]] if times[limit] < len(grid) else set()
                        )
                        past = notes[:limit]
                        local = past[times[:limit] >= times[limit] - meter * 8]

                        def pc(sequence, key):
                            return np.log2(
                                1 + np.count_nonzero(sequence % 12 == key % 12)
                            )

                        def prob(history, before=before, real=real, mirror=mirror):
                            p = memory.predict(before, history, counts)
                            return np.log2(
                                p[real - before[-1] + 12] / p[mirror - before[-1] + 12]
                            )

                        fields = {
                            "step": abs(mirror - before[-1]) - abs(real - before[-1]),
                            "prior": prob([]),
                            "interval_history": prob([p for _, _, p in history]),
                            "chord": int(real % 12 in chord)
                            - int(mirror % 12 in chord),
                            "recent": pc(local, real) - pc(local, mirror),
                            "global": pc(past, real) - pc(past, mirror),
                        }
                        comparable = (
                            bool(chord)
                            and fields["chord"] == 0
                            and pc(past, real) > 0
                            and pc(past, mirror) > 0
                        )
                        yield {
                            "song": sid,
                            "view": view,
                            "bar": pos,
                            "lag": pos - earlier[-1][1],
                            "n": k,
                            "fair": comparable,
                            "fields": fields,
                        }
            if current:
                history.append((family, pos, current))


def fit(rows, keys):
    # Symmetric pairwise least squares with ridge. Swapping the two candidates negates the input.
    x = np.array([[r["fields"][k] for k in keys] for r in rows])
    scale = np.maximum(np.sqrt((x * x).mean(0)), 1e-6)
    z = x / scale
    return np.linalg.solve(z.T @ z + 10 * np.eye(len(keys)), z.sum(0)) / scale


def summarize(data):
    groups = defaultdict(list)
    for r in data:
        groups[r["song"]].append(r)
    score = {
        k: np.array(
            [
                np.mean([0.5 + 0.5 * np.sign(round(r["fields"][k], 10)) for r in rows])
                for rows in groups.values()
            ]
        )
        for k in data[0]["fields"]
    }
    return {
        "questions": len(data),
        "songs": len(groups),
        "median_lag": float(np.median([r["lag"] for r in data])),
        "agreement": {k: ci(v) for k, v in score.items()},
        "add_history": ci(score["long"] - score["short"]),
    }


def run(root):
    file = verify(root, "pop.zip")
    data = list(songs(file))
    counts = train(data[:600])
    with zipfile.ZipFile(file) as z:
        questions = [
            q for song in data for q in cases(song, harmony(z, song[0]), counts)
        ]
    results = {}
    for view in (1, 2):
        training = [r for r in questions if r["view"] == view and r["song"] <= 600]
        test = [r for r in questions if r["view"] == view and r["song"] > 600]
        fits = {}
        for name, fields in [
            ("short", ["step", "prior", "chord", "recent"]),
            (
                "long",
                ["step", "prior", "chord", "recent", "global", "interval_history"],
            ),
        ]:
            coef = fit(training, fields)
            fits[name] = dict(zip(fields, coef.round(7).tolist(), strict=True))
            for r in test:
                r["fields"][name] = sum(
                    a * r["fields"][k] for a, k in zip(coef, fields, strict=True)
                )
        result = {
            "training": len(training),
            "coefficients": fits,
            "test": summarize(test),
        }
        hard = [r for r in test if r["fair"]]
        if hard:
            result["same_chord_status"] = summarize(hard)
        results[str(view)] = result
    return results


if __name__ == "__main__":
    write(Path(sys.argv[2]), run(Path(sys.argv[1])))
