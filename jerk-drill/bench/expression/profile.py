"""Fit and test relative drum articulation from the unmodified Groove MIDI ZIP."""

import argparse
import csv
import hashlib
import io
import json
from collections import defaultdict
from pathlib import Path
from statistics import median
from zipfile import ZipFile

import mido
import numpy as np

LANE = {35: "kick", 36: "kick", 38: "snare", 40: "snare", 42: "hat", 46: "hat"}


def takes(z):
    for row in csv.DictReader(io.StringIO(z.read("groove/info.csv").decode())):
        if row["time_signature"] != "4-4" or row["beat_type"] != "beat":
            continue
        index = int(row["drummer"].removeprefix("drummer"))
        midi = mido.MidiFile(file=io.BytesIO(z.read("groove/" + row["midi_filename"])))
        ms = 15000 / float(row["bpm"])
        notes = defaultdict(dict)
        t = 0
        for e in mido.merge_tracks(midi.tracks):
            t += e.time
            if e.type != "note_on" or e.velocity == 0 or e.note not in LANE:
                continue
            u = t * 4 / midi.ticks_per_beat
            q = round(u)
            dt = (u - q) * ms
            lane = LANE[e.note]
            if (
                abs(dt) <= min(42, 0.34 * ms)
                and e.velocity > notes[q].get(lane, (0, 0))[0]
            ):
                notes[q][lane] = (e.velocity, dt)
        pulse = [v[1] for q, s in notes.items() if q % 4 == 0 for v in s.values()]
        if len(pulse) < 8:
            continue
        zero = median(pulse)
        levels = {
            k: [v[k][0] for v in notes.values() if k in v]
            for k in ("kick", "hat", "snare")
        }
        data = []
        for q, s in sorted(notes.items()):
            for k, (v, dt) in s.items():
                if len(levels[k]) < 8:
                    continue
                # Accent relative to this player's take and kit. Remove the common recording delay.
                d = round(v - median(levels[k]), 2)
                sync = bool((s.keys() - {k}) & {"kick", "snare"})
                quick = k in notes.get(q - 1, {})
                phase = q % 2 if q % 2 else q % 4
                data.append((k, phase, int(sync), int(quick), dt - zero, d))
        if data:
            yield index, row["id"], data


def fit(items):
    groups = defaultdict(list)
    for _, _, data in items:
        per = defaultdict(list)
        for k, p, s, q, t, v in data:
            for key in [k, f"{k}{p}", f"{k}{p}{s}{q}"]:
                per[key].append((t, v))
        for key, ev in per.items():
            groups[key].append(np.median(ev, 0))
    table = {}
    for key, vec in sorted(groups.items()):
        base = key.rstrip("012") if key[-1].isdigit() else None
        if base and len(key) - len(base) > 1:
            base = key[:-2]
        count = len(vec)
        parent = np.array(table[base][:2] if base else [0, 0])
        weight = count / (count + 12) if base else 1
        table[key] = [
            *(weight * np.median(vec, 0) + (1 - weight) * parent).round(3).tolist(),
            count,
        ]
    return table


def evaluate(takes, model):
    rows = []
    for player, name, ev in takes:
        losses = []
        for k, p, s, q, t, v in ev:
            off, accent, _ = model.get(f"{k}{p}{s}{q}", model.get(f"{k}{p}", model[k]))
            old = {"hat": 12 * (p == 1), "kick": 0, "snare": 8.5}[k]
            losses.append((abs(t), abs(t - old), abs(t - off), abs(v), abs(v - accent)))
        rows.append(
            dict(
                player=player,
                take=name,
                hits=len(ev),
                **dict(
                    zip(
                        [
                            "grid_ms",
                            "fixed_ms",
                            "context_ms",
                            "flat_velocity",
                            "context_velocity",
                        ],
                        np.mean(losses, 0).round(4),
                    )
                ),
            )
        )
    return rows


def run(path, out):
    with ZipFile(path) as z:
        data = list(takes(z))
    train = [a for a in data if a[0] <= 5]
    table = fit(train)
    profile = {
        "source": "Groove MIDI Dataset v1.0.0, Google LLC, Gillick et al. (2019)",
        "url": "https://magenta.tensorflow.org/datasets/groove",
        "license": "CC BY 4.0 https://creativecommons.org/licenses/by/4.0/",
        "changes": "Aggregate timing and velocity estimates from 4/4 beats, players 1-5 only.",
        "zip_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "train_takes": len(train),
        "train_hits": sum(len(t[2]) for t in train),
        "columns": ["relative_ms", "relative_velocity", "takes"],
        "table": table,
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "profile.json").write_text(json.dumps(profile, indent=2) + "\n")
    print(profile["train_takes"], profile["train_hits"])
    for name, indices in [("validation", [6, 7]), ("test", [8, 9, 10])]:
        report = evaluate([a for a in data if a[0] in indices], table)
        with (out / (name + ".csv")).open("w") as f:
            w = csv.DictWriter(f, fieldnames=report[0])
            w.writeheader()
            w.writerows(report)
        print(name, len(report), sum(a["hits"] for a in report))
        for j in indices + [None]:
            print(
                j,
                np.mean(
                    [list(r.values())[3:] for r in report if not j or j == r["player"]],
                    0,
                ).round(3),
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("zip", type=Path)
    p.add_argument("out", type=Path)
    args = p.parse_args()
    run(args.zip, args.out)
