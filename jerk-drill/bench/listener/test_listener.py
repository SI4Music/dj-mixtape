"""Counterexamples for the listening policy. No recordings or model downloads needed."""

import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path
from unittest.mock import patch

import numpy as np

ROOT = Path(__file__).resolve().parent
sys.path[:0] = [str(ROOT.parents[1] / "scripts"), str(ROOT.parent / "composition")]
from producer import audition, ears, perception, pocket, rethink, verdict
from producer.source import SR, load
from test_composition import geometry


def make(d=0):
    return {
        "lufs": -15.0,
        "peak": -1.5,
        "lead_gain": 0.9,
        "voice_floor_db": 1.0,
        "mono_loss_db": 0.2,
        "regions": [],
        "repeat_risks": [],
        "windows": [
            {
                "centre": t,
                "voice_db": 1,
                "pulse": 0.47,
                "repeat": 0.70,
                "CE": 7 + d,
                "PQ": 8 + d,
                "Musicality": 3 + d,
                "Coherence": 3 + d,
                "Memorability": 3 + d,
                "Naturalness": 3 + d,
            }
            for t in (23.0, 100.0, 165.0)
        ],
    }


class Listener(unittest.TestCase):
    def test_stable_in_both_directions(self):
        a, b = make(0.3), make()
        self.assertEqual(
            verdict.contrast(a, b)["margin"], -verdict.contrast(b, a)["margin"]
        )
        vote = audition.assess({"a": a, "b": b}, "b")
        self.assertEqual(
            (vote["status"], vote["selection"], vote["listener_votes"]),
            ("switch", "a", 0),
        )
        self.assertEqual(verdict.decide({"b": b, "a": a}, "a")["status"], "retain")
        self.assertEqual(
            verdict.decide({"a": a, "b": b, "c": make(0.299)}, "b")["status"], "hold"
        )

    def test_opposing_evidence(self):
        a, b = make(0.4), make()
        for w in a["windows"]:
            w["CE"] -= 0.6
        r = verdict.contrast(a, b)
        self.assertTrue(r["opposing_model"])
        self.assertFalse(r["stable"])
        self.assertEqual(
            len(audition.assess({"a": a, "b": b}, "b")["challenges"][0]["watch"]), 1
        )

    def test_one_spectacular_hook(self):
        a, b = make(), make()
        a["windows"][1] = make(0.4)["windows"][1]
        self.assertFalse(verdict.contrast(a, b)["stable"])

    def test_boundaries(self):
        a, b = make(0.2), make()
        a["windows"][1]["centre"] = 24
        with self.assertRaises(ValueError):
            verdict.contrast(a, b)
        b["windows"][1]["centre"] = 24
        self.assertEqual(verdict.decide({"a": a, "b": b}, "b")["status"], "hold")
        a["windows"].pop()
        with self.assertRaises(ValueError):
            verdict.contrast(a, b)
        with self.assertRaises(ValueError):
            perception.centres({"frames": SR * 29})

    def test_guards(self):
        for key, value in {
            "peak": -0.9,
            "lead_gain": 0.4,
            "mono_loss_db": 4.0,
            "lufs": -14.6,
            "voice_floor_db": -0.6,
        }.items():
            a = make(0.4)
            a[key] = value
            r = verdict.decide({"a": a, "b": make()}, "b")
            self.assertTrue(r["vetoes"]["a"])
            self.assertEqual(r["selection"], "b")

    def test_same_audio(self):
        files = {k: ("abc", Path("unused")) for k in ("take", "retained")}
        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(audition, "validate_takes", return_value=({}, files)),
            patch.object(audition, "read", return_value=None),
        ):
            result = audition.decide_files(
                None, Path("unused"), [], "retained", Path(tmp), None
            )
            self.assertEqual(result["selected"], "retained")
            self.assertEqual(result["status"], "identical")
            self.assertEqual(load(Path(tmp) / "decision.json")["comparisons"], [])

    def test_audio_control(self):
        x = np.random.default_rng(123).normal(size=16000 * 3)
        np.testing.assert_allclose(
            ears.prepare(x, 16000, 3), ears.prepare(0.5 * x, 16000, 3)
        )
        with self.assertRaises(ValueError):
            perception.vocal(x, x * 0)

    def test_a_local_edit(self):
        bars = geometry(24)
        form = [{"role": "sustain", "position": i, "visit": 1} for i in range(24)]
        doc = {"bars": bars, "frames": SR * 24}
        events = pocket.rhythm(bars, form, "lift")
        events.append(
            {
                "bar": 9,
                "slot": 8,
                "time": 9.5,
                "duration": 0.1,
                "gain": 0.5,
                "pan": 0,
                "lane": "pluck",
                "key": 72,
            }
        )
        events.sort(key=lambda x: x["time"])
        score = {
            "schema": "drill-composition-1",
            "form": form,
            "direction": "lift",
            "events": events,
        }
        src = deepcopy(score)
        scan = {
            "regions": [
                {"bar": i, "repeat": 0.85, "low_db": -5, "time": i} for i in (8, 12)
            ]
        }
        site = rethink.locate(score, scan)

        def same(rows):
            return [
                e
                for e in rows
                if e["bar"] < 8 or e["bar"] >= 16 or e["lane"] == "pluck"
            ]

        edits = [
            rethink.rewrite(score, doc, site, how)["events"]
            for how in ("push", "withdraw")
        ]
        self.assertNotEqual(*edits)
        for output in edits:
            self.assertEqual(same(output), same(events))
        self.assertEqual(src, score)
        score["form"][8]["cut"] = 10
        self.assertIsNone(rethink.locate(score, scan))
        score["form"][8].pop("cut")
        next(e for e in events if e["bar"] == 8 and e["lane"] == "sub")["statement"] = (
            "written"
        )
        self.assertIsNone(rethink.locate(score, scan))
        with self.assertRaises(ValueError):
            rethink.rewrite(score, doc, site, "push")


if __name__ == "__main__":
    unittest.main()
