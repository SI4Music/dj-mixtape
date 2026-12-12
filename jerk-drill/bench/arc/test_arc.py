"""Counterexamples for form, pitch protection, expectation, and decoded attacks."""

import sys
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [
    str(ROOT.parents[1] / "scripts"),
    str(ROOT.parent / "composition"),
    str(ROOT.parent / "listener"),
]
from counterfactual import controls
from producer import arc, expectation, performance, pocket, trajectory, turns
from producer.source import SR
from test_composition import geometry
from test_listener import make


def fixture():
    bars = geometry(112)
    form = [
        {
            "role": ("call" if i in (18, 55, 90) else "verse"),
            "position": i % 8,
            "visit": 1,
        }
        for i in range(len(bars))
    ]
    events = pocket.rhythm(bars, form, "lift")
    chart = {
        "schema": "drill-composition-1",
        "motif": {"notes": [{"key": k} for k in [64, 67, 71]]},
        "statements": [],
        "events": events,
        "form": form,
    }
    doc = {"bars": bars, "returns": [18, 55, 90], "frames": len(bars) * SR}
    return doc, chart


class Tests(unittest.TestCase):
    def test_form(self):
        doc, c = fixture()
        self.assertEqual(turns.sites(doc, c), doc["returns"])
        c["events"] = [e for e in c["events"] if e["bar"] > 21]
        self.assertIsNone(turns.sites(doc, c))

    def test_protect_existing_sub(self):
        doc, c = fixture()
        next(e for e in c["events"] if e["lane"] == "sub" and e["bar"] == 55)[
            "statement"
        ] = 0
        self.assertIsNone(turns.sites(doc, c))
        with self.assertRaises(ValueError):
            turns.shape(doc, c, doc["returns"], "lift", None, None)

    def test_unknown_pitch_and_dense_lyrics(self):
        doc, c = fixture()
        for b in doc["bars"]:
            b["root"] = None
        v = np.ones(11200)
        d = turns.shape(doc, c, doc["returns"], "suspension", v, v.astype(bool))
        self.assertFalse(d["statements"])
        self.assertFalse(
            any(
                e["lane"] == "sub" and e["slot"] == 8 and e["bar"] == 90
                for e in d["events"]
            )
        )

    def test_controlled_changes(self):
        doc, c = fixture()
        copy = deepcopy(c)
        v = np.zeros(11200)
        points = doc["returns"]

        def unchanged(chart):
            return [
                e
                for e in chart["events"]
                if all(not j - 4 <= e["bar"] < j + 4 for j in points)
            ]

        lift, delay = [
            turns.shape(doc, c, points, k, v, v.astype(bool)) for k in turns.KINDS
        ]
        self.assertEqual(copy, c)
        for chart in (lift, delay):
            self.assertEqual(unchanged(c), unchanged(chart))
            performance.validate(chart, doc)
        _, edits = controls(lift)
        original = [e["key"] for e in lift["events"] if e["lane"] == "pluck"]
        swapped = [e["key"] for e in edits["swapped"]["events"] if e["lane"] == "pluck"]
        self.assertEqual(sorted(original), sorted(swapped))
        self.assertNotEqual(original, swapped)
        self.assertEqual(original[-1], swapped[-1])
        self.assertLess(len(edits["absent"]["events"]), len(lift["events"]))
        for r in delay["revision"]["returns"]:
            attacks = [e for e in delay["events"] if e["bar"] == r["bar"]]
            at = next(e for e in attacks if e["lane"] == "kick")
            self.assertEqual(at["slot"], r["delayed_sixteenths"])
            self.assertTrue(
                all(
                    abs(e["time"] - at["time"]) >= 0.05999
                    for e in attacks
                    if e["lane"] == "snare"
                )
            )

    def test_probability_is_causal(self):
        g = np.zeros((20, 3, 16))
        g[:, :, ::4] = 1
        past = expectation.response(g, 10)
        g[15:] = 1
        self.assertEqual(expectation.response(g, 10), past)
        g[10] = np.roll(g[10], 1, axis=1)
        self.assertGreater(expectation.response(g, 10)["excess"], past["excess"])
        self.assertIsNone(expectation.response(np.zeros_like(g), 10))

    def test_transient(self):
        k = np.random.default_rng(381).normal(size=5000).astype("float32")
        x = np.zeros(SR, dtype="float32")
        x[SR // 2 : SR // 2 + len(k)] = k
        self.assertTrue(arc.measure_kick(x * 0.1, k, 0.5, 0.1)["detected"])
        self.assertFalse(arc.measure_kick(x, k, 0.4, 0.1)["detected"])
        self.assertFalse(arc.measure_kick(x * 0, k, 0.5, 0.1)["detected"])

    def test_curve(self):
        x = np.zeros(16000 * 30, dtype="float32")
        f = trajectory.features(x, 16000)
        self.assertEqual(f.shape, (60, len(trajectory.NAMES)))
        self.assertTrue(np.allclose(trajectory.predict(f), 0, atol=0.001))
        with self.assertRaises(ValueError):
            trajectory.predict(f, {"schema": "wrong", "features": []})
        with self.assertRaises(ValueError):
            trajectory.features(x[:2000], 16000)

    def test_local_veto(self):
        a, b = make(0), make(0.4)
        for w in (a, b):
            w["curve"] = {
                "development": 1,
                "returns": [{"start": j, "kick": {"detected": True}} for j in range(3)],
            }
        self.assertEqual(arc.decide({"a": a, "b": b}, "a")["status"], "switch")
        b["windows"][0]["voice_db"] -= 2.0
        self.assertEqual(arc.decide({"a": a, "b": b}, "a")["status"], "hold")
        b["windows"][0]["voice_db"] += 2.0
        b["curve"]["returns"][1]["kick"]["detected"] = False
        self.assertEqual(arc.decide({"a": a, "b": b}, "a")["selection"], "a")


if __name__ == "__main__":
    unittest.main()
