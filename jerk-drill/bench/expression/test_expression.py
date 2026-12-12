"""Reproducible performance and decision tests without songs, web access or model weights."""

import sys
import tempfile
import unittest
from itertools import product
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [
    str(ROOT.parents[1] / "scripts"),
    str(ROOT.parent / "producer"),
    str(ROOT.parent / "composition"),
]
from producer import articulation, direction, performance, pocket, songwriting, theme
from producer.search import batch
from producer.source import load, save
from test_composition import geometry
from test_producer import fixture


class Tests(unittest.TestCase):
    def test_full_path_and_forced_losses(self):
        options = [
            {"echo": 1.1, "rest": 1},
            {"bass": 1.5, "thin": 1},
            {"echo": 1.7, "rest": 1},
            {"support": 1.5, "push": 1},
            {"lift": 1.4, "echo": 1.7},
        ]
        route, loss = direction.decide(options)

        def score(path):
            total = 0
            prev = (None, None)
            for k, row in zip(path, options):
                total += row[k] + direction.transition(prev, k)
                prev = prev[1], k
            return total

        paths = list(product(*options))
        self.assertAlmostEqual(score(route), max(map(score, paths)))
        for i, row in enumerate(loss):
            for name, margin in row.items():
                self.assertAlmostEqual(
                    margin, score(route) - max(score(p) for p in paths if p[i] == name)
                )

    def test_no_key_and_no_lead(self):
        bars = geometry(12)
        for b in bars:
            b["root"] = None
        design, regions = direction.plan(
            {"bars": bars, "returns": []},
            {"status": "insufficient pitch evidence", "instances": []},
            np.zeros((12, 2)),
            np.zeros(1200),
            np.zeros(1200, bool),
        )
        self.assertEqual(design["statements"] + design["strings"], [])
        self.assertEqual(regions[-1]["stop"], 12)
        self.assertTrue(all(s["choice"] not in direction.WRITING for s in regions))

    def test_occupied_answer_and_singer(self):
        b = geometry(4)
        motif = [{"key": k, "eighth": j} for j, k in enumerate([64, 67, 71])]
        s = {"start": 0, "stop": 4, "shift": 0, "quiet": False, "first": False}
        for busy, blocked, result in [
            (0, False, True),
            (1, False, False),
            (0, True, False),
        ]:
            self.assertEqual(
                bool(
                    direction.phrase_choices(
                        b, motif, s, np.full(400, busy), np.full(400, blocked)
                    )
                ),
                result,
            )

    def test_last_half_slot(self):
        b = geometry(16)
        for bar in b:
            bar["voice"] = [1.0] * 16
        b[-1]["voice"] = [1.0] * 9 + [0.0] * 7
        motif = [{"key": k, "eighth": j} for j, k in enumerate([64, 67, 71])]
        m = {
            "motif": {"notes": motif},
            "instances": [{"bar": i, "similarity": 1, "shift": 0} for i in (0, 8)],
            "status": "repeated",
        }
        lines, _ = songwriting.automatic(b, m, [])
        ev = []
        songwriting.statement(b, motif, lines[0], ev, 0)
        self.assertAlmostEqual(ev[-1]["time"] + ev[-1]["duration"], b[-1]["end"])

    def test_expression_and_bass_bounds(self):
        b = geometry(24)
        for i, row in enumerate(b):
            row["voice"] = [(j + i) % 8 / 8 for j in range(16)]
        f = songwriting.forms(
            b,
            {"instances": []},
            {
                "sections": [[0, "call"], [8, "air"], [12, "crest"]],
                "cuts": [[17, 10.1]],
            },
        )
        for style in ("lift", "drift"):
            c = {
                "schema": "drill-composition-1",
                "form": f,
                "events": pocket.rhythm(b, f, style),
            }
            self.assertEqual(c, articulation.play(c, b, 0))
            y = articulation.play(c, b)
            self.assertEqual(y, articulation.play(c, b))
            self.assertNotEqual(c, y)
            with self.assertRaises(ValueError):
                articulation.play(y, b)
            with self.assertRaises(ValueError):
                articulation.play(c, b, 1.1)
            z = articulation.anchor(y, b, 1)
            performance.validate(z, {"frames": 44100 * 24, "bars": b})
            self.assertEqual(len(c["events"]), len(z["events"]))

            def by_note(e):
                return (e["bar"], e["slot"], e["lane"])

            for e, p in zip(
                sorted(c["events"], key=by_note), sorted(z["events"], key=by_note)
            ):
                self.assertEqual(by_note(e), by_note(p))
                self.assertLessEqual(abs(e["time"] - p["time"]), 0.008001)
                if e["lane"] == "sub":
                    self.assertFalse(8 <= e["bar"] < 12)
                    self.assertLessEqual(
                        p["time"] + p["duration"],
                        b[p["bar"]]["start"] + f[p["bar"]].get("cut", 16) / 16,
                    )
            for e, p in zip(y["events"], z["events"]):
                if e["lane"] != "sub":
                    self.assertEqual(e, p)
                elif e["key"] != e["glide"]:
                    self.assertEqual(e["duration"], p["duration"])

    def test_opening_counterproposal(self):
        b = geometry(40)
        for bar in b:
            bar["voice"] = [0.4] * 16
        evidence = np.zeros((40, 2))
        evidence[:24] = -30
        song = {"bars": b, "returns": [24]}

        def first(intent):
            design, _ = direction.plan(
                song,
                {"status": "ambiguous", "instances": []},
                evidence,
                np.zeros(4000),
                np.zeros(4000, bool),
                intent,
            )
            form = songwriting.forms(b, {"instances": []}, design)
            ev = pocket.rhythm(b, form, "lift")
            return next(x["time"] for x in ev if x["lane"] == "kick")

        self.assertLess(first("build"), first("kinetic"))

    def test_rebuild_stem_and_config(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            doc = fixture(root)
            b = root / "brief.json"
            save(b, doc)
            m = root / "map.json"
            s = root / "mix"
            batch(b, root, s, full=1, print_stems=True)
            theme.inspect(b, s, m)
            d = root / "choices"
            direction.direct(b, s, m, root, d, strength=0)
            self.assertEqual(load(d / "written.json"), load(d / "played.json"))
            with self.assertRaises(FileExistsError):
                direction.direct(b, s, m, root, d)
            (root / "bass.wav").write_bytes(b"changed")
            with self.assertRaises(ValueError):
                direction.direct(b, s, m, root, root / "bad")


if __name__ == "__main__":
    unittest.main()
