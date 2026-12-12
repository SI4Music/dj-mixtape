"""Separate independent structural annotations and human drum performances from listening ratings."""

import argparse
import csv
import io
import re
import sys
import zipfile
from collections import Counter, defaultdict
from pathlib import Path

import mido
import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import expectation as ex
from producer.source import digest, save


def harmonic(path):
    with zipfile.ZipFile(path) as z:
        root = z.namelist()[0]
        if "64abeb509429e73d74559fb98e621dac866efea1" not in root:
            raise ValueError("Use the specified Harmonix revision")

        def lines(group, work):
            return [
                s.split()
                for s in z.read(root + "dataset/" + group + "/" + work + ".txt")
                .decode()
                .splitlines()
                if s.strip()
            ]

        meta = csv.DictReader(
            io.StringIO(z.read(root + "dataset/metadata.csv").decode())
        )

        def canonical(x):
            return re.sub(r"\d+$", "", x.lower())

        result = []
        for r in meta:
            name = r["File"]
            segments = [
                (float(s[0]), canonical(s[1]))
                for s in lines("segments", name)
                if len(s) > 1
            ]
            beat = np.array(
                [float(s[0]) for s in lines("beats_and_downbeats", name) if s[1] == "1"]
            )
            if len(beat) < 8:
                continue
            transitions = []
            for j, (t, kind) in enumerate(segments):
                if (
                    not j
                    or kind != "chorus"
                    or segments[j - 1][1] == "chorus"
                    or t <= segments[j - 1][0]
                ):
                    continue
                a, prev = segments[j - 1]
                i = int(np.argmin(abs(beat - t)))
                dist = abs(t - beat[i])
                bars = i - int(np.argmin(abs(beat - a)))
                transitions.append((prev, bars, dist))
            result.append((name, r["Genre"], transitions))

    def summary(rows):
        valid = [x for _, _, x in rows if x]
        seg = [z for v in valid for z in v]
        pre = [b for k, b, d in seg if k == "prechorus" and b > 0]
        return {
            "songs": len(rows),
            "with_entries": len(valid),
            "multiple": sum(len(x) > 1 for x in valid),
            "entries": len(seg),
            "previous": dict(Counter(x[0] for x in seg).most_common(10)),
            "downbeat_100ms": sum(d <= 0.100 for k, b, d in seg),
            "prechorus_lengths": dict(Counter(pre).most_common(10)),
            "prechoruses": len(pre),
        }

    return {
        "all": summary(result),
        "hiphop": summary([x for x in result if x[1] == "Hip-Hop"]),
        "archive_sha256": digest(path),
    }


def drums(path):
    out = []
    with zipfile.ZipFile(path) as z:
        for r in csv.DictReader(io.StringIO(z.read("groove/info.csv").decode())):
            if r["beat_type"] != "beat" or r["time_signature"] != "4-4":
                continue
            f = mido.MidiFile(file=io.BytesIO(z.read("groove/" + r["midi_filename"])))
            t = 0
            hits = []
            for e in mido.merge_tracks(f.tracks):
                t += e.time
                if e.type != "note_on" or not e.velocity:
                    continue
                lane = {35: 0, 36: 0, 38: 1, 40: 1, 42: 2, 46: 2, 44: 2}.get(e.note)
                if lane is not None:
                    hits.append((round(4 * t / f.ticks_per_beat), lane))
            n = t // (4 * f.ticks_per_beat)
            if n < 9:
                continue
            grid = np.zeros((n, 3, 16))
            for i, k in hits:
                if 0 <= i < n * 16:
                    grid[i // 16, k, i % 16] = 1
            rows = []
            for i in range(8, n):
                past = grid[i - 8 : i]
                if np.sum(past) < 12 or grid[i].sum() < 3:
                    continue
                p = ex.likelihood(past)
                actual = float(ex.measure(p, grid[i]))
                # Move the same attacks a sixteenth late. Restore counts and lane identities exactly.
                late = float(ex.measure(p, np.roll(grid[i], 1, axis=-1)))
                loop = float(ex.measure(p, past[-1]))
                rows.append(
                    [
                        actual,
                        late,
                        loop,
                        ex.entropy(p),
                        0.5 + 0.5 * np.sign(late - actual),
                    ]
                )
            if rows:
                out.append((r["drummer"], len(rows), np.mean(rows, axis=0)))
    by_player = defaultdict(list)
    for player, n, v in out:
        by_player[player].append(v)
    avg = np.mean([np.mean(v, axis=0) for v in by_player.values()], axis=0)
    return dict(
        archive_sha256=digest(path),
        takes=len(out),
        bars=sum(n for _, n, _ in out),
        players=len(by_player),
        **{
            k: round(float(v), 6)
            for k, v in zip(
                [
                    "human_bits",
                    "rotated_bits",
                    "repeat_bits",
                    "context_entropy",
                    "human_below_rotation",
                ],
                avg,
            )
        },
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for k in ("harmonix", "groove", "output"):
        ap.add_argument(k, type=Path)
    a = ap.parse_args()
    x = {"harmonix": harmonic(a.harmonix), "groove": drums(a.groove)}
    save(a.output, x)
    print(x)
