"""Test whether one panel of another artist carries useful personal preference information."""

import csv
import hashlib
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
from choice import FIELDS, ROOT, delta, pairs, person, prior, read_med, stats


def pick(key, x):
    return hashlib.sha256((key + "|" + x).encode()).digest()


def study(archive, features):
    raw = read_med(archive)
    songs = {s["song_id"]: s["artist"] or "anon" for s in raw["songs"]}
    grouped = defaultdict(dict)
    table = {}
    for r in csv.DictReader((ROOT.parent / "listener/results/med-features.csv").open()):
        k = r["recording"]
        table[k] = {**r, **{f: np.mean([v[f] for v in features[k]]) for f in FIELDS}}
    for s, _, p, _, a, b, d in pairs(raw)[0]:
        grouped[s, p][a, b] = np.sign(d)
    cache = {
        pair: delta(table[pair[0]], table[pair[1]])
        for obs in grouped.values()
        for pair in obs
    }
    joint = {k: prior(v) for k, v in cache.items()}
    eligible = defaultdict(list)
    for s, p in grouped:
        same = [
            q
            for t, q in grouped
            if t == s
            and person(p) != person(q)
            and len(set(grouped[s, p]) & set(grouped[t, q])) >= 4
        ]
        if same:
            eligible[p].append((s, same))
    result = []
    for (s, p), test in sorted(grouped.items()):
        other = [(z, ids) for z, ids in eligible[p] if songs[z] != songs[s]]
        if not other:
            continue
        z, ids = min(other, key=lambda r, s=s, p=p: pick(s + p, r[0]))
        # The control person never supplies a target label to the rule. Match exact source pairs.
        alt = min(ids, key=lambda q, s=s, p=p, z=z: pick(s + p + z, q))
        common = sorted(
            set(grouped[z, p]) & set(grouped[z, alt]),
            key=lambda r, p=p, s=s: pick(s + p, str(r)),
        )
        support = np.stack([cache[k] for k in common])
        query = np.stack([cache[k] for k in test])
        prior_score = np.array([joint[k] for k in test])
        y = np.array(list(test.values()))
        # Estimate scale on the entire support menu using only its audio, regardless of response budget.
        scale = np.maximum(np.sqrt((support**2).mean(0)), 1e-6)

        def unit(x):
            return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-8)

        similarity = unit(query / scale) @ unit(support / scale).T

        def accuracy(v, y=y):
            return float(0.5 + 0.5 * np.mean(y * np.sign(v)))

        sample = {"base": accuracy(prior_score)}
        for name, n in (("one", 1), ("four", 4), ("panel", len(common))):
            for label, u in (("self", p), ("other", alt)):
                choice = np.array([grouped[z, u][k] for k in common[:n]])
                shift = similarity[:, :n] @ choice / n
                sample[name + "_" + label] = accuracy(prior_score + 0.10 * shift)
                sample[name + "_" + label + "_alone"] = accuracy(shift)
        result.append((s, p, sample))

    def summary(key, control=None):
        by_song = defaultdict(list)
        by_person = defaultdict(list)
        for s, p, r in result:
            v = r[key] - (r[control] if control else 0.0)
            by_song[s].append(v)
            by_person[person(p)].append(v)
        return {
            "artist": stats(
                [np.mean(v) for v in by_song.values()], [songs[s] for s in by_song]
            ),
            "listener": stats(
                [np.mean(v) for v in by_person.values()], list(by_person)
            ),
        }

    report = {
        "panels": len(result),
        "available": len(grouped),
        "songs": len({s for s, _, _ in result}),
        "people": len({p for _, p, _ in result}),
        "base": summary("base"),
    }
    for n in ("one", "four", "panel"):
        report[n] = {
            "own": summary(n + "_self"),
            "other": summary(n + "_other"),
            "gain": summary(n + "_self", "base"),
            "advantage": summary(n + "_self", n + "_other"),
            "own_alone": summary(n + "_self_alone"),
            "control_alone": summary(n + "_other_alone"),
            "advantage_alone": summary(n + "_self_alone", n + "_other_alone"),
        }
    return report


if __name__ == "__main__":
    r = study(Path(sys.argv[1]), json.loads(Path(sys.argv[2]).read_text()))
    Path(sys.argv[3]).write_text(json.dumps(r, indent=2) + "\n")
    print({k: r[k] for k in ("panels", "available", "songs", "people", "base")})
    for key in ("one", "four", "panel"):
        print(
            key,
            {k: v["artist"]["mean"] for k, v in r[key].items()},
            r[key]["advantage"]["artist"]["interval"],
        )
