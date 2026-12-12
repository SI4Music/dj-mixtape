"""Predict note five of *all* eligible phrases in held-out songs, including new ideas."""

import re
import sys
from collections import defaultdict

import numpy as np

# isort: split
from common import interval, verify, write
from recall import songs, train

# isort: split
from producer import memory


def run(data, confirm=False):
    counts = train(data[300:] if confirm else data[:600])
    rows = defaultdict(lambda: defaultdict(list))
    for sid, meter, p, t, labels in data[:300] if confirm else data[600:]:
        for view, text in enumerate(labels, 1):
            past = []
            cursor = 0
            for family, bars in re.findall(r"([a-zA-Z])(\d+)", text):
                start = cursor
                cursor += int(bars)
                if not family.isupper():
                    continue
                i, j = np.searchsorted(t, [start * meter, cursor * meter])
                pitches = p[i:j].tolist()
                if len(pitches) >= 5:
                    prefix = pitches[:4]
                    step = int(np.clip(pitches[4] - pitches[3], -12, 12)) + 12
                    probs = [
                        memory.prior(prefix, counts),
                        memory.predict(
                            prefix, [v for s, k, v, _ in past if start - s <= 8], counts
                        ),
                        memory.predict(prefix, [v for _, _, v, _ in past], counts),
                    ]
                    heard = memory.recognized(
                        prefix, t[i : i + 4], [(v, a) for _, _, v, a in past]
                    )
                    probs.append(probs[2] if heard else probs[0])
                    vector = [
                        z
                        for prob in probs
                        for z in [-np.log2(prob[step]), float(np.argmax(prob) == step)]
                    ]
                    key = (
                        "new"
                        if family == "X" or not any(k == family for _, k, _, _ in past)
                        else "return"
                    )
                    for kind in ("all", key):
                        rows[f"{view}_{kind}"][sid].append(vector)
                if len(pitches) >= 2:
                    past.append((start, family, pitches, t[i:j]))
    result = {}
    for key, groups in rows.items():
        x = np.array([np.mean(v, 0) for v in groups.values()])
        result[key] = dict(
            songs=len(x),
            probes=sum(map(len, groups.values())),
            **{
                name: {
                    "bits": interval(x[:, 2 * i]),
                    "accuracy": interval(x[:, 2 * i + 1]),
                }
                for i, name in enumerate(("prior", "recent", "all", "guarded"))
            },
            guard_minus_all=interval(x[:, 6] - x[:, 4]),
            guard_minus_prior=interval(x[:, 6] - x[:, 0]),
            bit_difference_vs_prior=interval(x[:, 4] - x[:, 0]),
            bit_difference_vs_recent=interval(x[:, 4] - x[:, 2]),
        )
    return result


if __name__ == "__main__":
    data = list(songs(verify(sys.argv[1], "pop.zip")))
    write(sys.argv[2], {"first_test": run(data), "transfer": run(data, True)})
