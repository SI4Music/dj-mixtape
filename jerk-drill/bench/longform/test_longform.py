"""Offline invariants. No recordings or network required."""

import unittest
from copy import deepcopy

import numpy as np

# isort: split
from common import HERE
from order import alternatives, bits
from pleasure import predict

# isort: split
from producer import ensemble, longform, memory, motif, recurrence, songwriting
from producer import form_memory as fm
from producer.source import SR, load


class Tests(unittest.TestCase):
    def test_forms(self):
        path = ("intro", "chorus", "verse", "chorus", "bridge", "chorus", "outro")
        alt = next(alternatives(path))
        counts = fm.train([path] * 12)
        self.assertNotEqual(path, alt)
        self.assertAlmostEqual(bits(path, counts)[0], bits(alt, counts)[0])
        self.assertGreater(bits(alt, counts)[-1], bits(path, counts)[-1])
        for p in fm.probabilities(path).values():
            self.assertTrue(np.all(p > 0))
            self.assertAlmostEqual(p.sum(), 1)

    def test_recognition(self):
        a = memory.signature([55, 57, 58, 60], [0, 2, 3, 5])
        b = memory.signature([60, 62, 63, 65], [3, 7, 9, 13])
        v = memory.similarities(a, [a, b])
        np.testing.assert_allclose(v["relative"], [1, 1])
        np.testing.assert_allclose(v["literal"], [1, 0])
        self.assertEqual(
            memory.relation([60, 62, 65], [0, 2, 5], [65, 62, 60], [1, 2, 3.5]),
            ["retrograde", "compression"],
        )
        self.assertIsNone(memory.recall(([62, 64], [0, 1]), []))
        self.assertRaises(ValueError, memory.signature, [57, 58], [1, 1])

    def test_history(self):
        a = [60, 62, 64, 65]
        p = memory.prior(a[:3])
        q = memory.predict(a[:3], [a] * 2)
        np.testing.assert_allclose(memory.predict(a[:3], []), p)
        self.assertTrue(np.all(q > 0))
        self.assertAlmostEqual(q.sum(), 1)
        self.assertGreater(q[13], p[13])
        self.assertTrue(memory.recognized(a[:3], [0, 1, 2], [(a, [0, 2, 4, 6])]))
        self.assertFalse(memory.recognized(a[:3], [0, 1, 4], [(a, [0, 2, 4, 6])]))
        self.assertFalse(memory.recognized(a[:3], [0, 1, 2], [(a[:3], [0, 2, 4])]))

    def test_future(self):
        a = np.arange(20).reshape(-1, 2)
        target = np.arange(10, dtype=float)
        test = target >= 7
        old = predict(a, target, test)
        target[test] = 1234
        np.testing.assert_allclose(old, predict(a, target, test))
        bars = [
            {"start": i, "section": k}
            for i, k in enumerate(["verse", "hook", "verse", "hook", "tail"])
        ]
        before = fm.timeline(bars)
        bars[3]["section"] = "intro"
        after = fm.timeline(bars)
        self.assertEqual(before[:3], after[:3])
        for k in ("uncertainty_bits", "expected"):
            self.assertEqual(before[3][k], after[3][k])

    def test_audio(self):
        seq = np.eye(24)
        y = np.vstack([seq, seq[:8]])
        self.assertEqual(recurrence.trace(y, 8, 16)[-1]["source"], 0)
        self.assertAlmostEqual(recurrence.trace(y, 8, 16)[-1]["ordered"], 1)
        rev = recurrence.trace(np.vstack([seq, seq[:8][::-1]]), 8, 16)[-1]
        self.assertLess(rev["ordered"], 0.3)
        self.assertAlmostEqual(rev["pooled"], 1)
        self.assertRaises(
            ValueError, recurrence.fingerprints, np.zeros(12000), 12000, [0, 0.5, 1]
        )
        note = {"time": 0, "duration": 0.15, "lane": "pluck", "key": 75}
        dry = ensemble.strike(note)
        self.assertGreater(longform.attack(dry, note)["margin"], 0)
        self.assertLess(longform.attack(dry, dict(note, key=74))["margin"], 0)

    def test_experiment(self):
        plan = load(HERE / "example.json")
        bars = [
            {"start": 2 * i, "end": 2 * i + 2, "root": 5, "third": 4}
            for i in range(190)
        ]
        doc = {"frames": 380 * SR, "bars": bars}
        chart = {
            "schema": "drill-composition-1",
            "form": [{} for _ in bars],
            "statements": [],
            "events": [],
            "motif": {
                "notes": [{"key": i, "eighth": j} for j, i in enumerate([65, 64, 60])]
            },
        }
        for i, b in enumerate([2, 146, 154, 181]):
            line = {
                "bar": b,
                "gain": 0.8,
                "slots": [0, 2, 4],
                "order": [0, 1, 2],
                "lane": "pluck",
            }
            chart["statements"].append(line)
            songwriting.statement(
                bars, chart["motif"]["notes"], line, chart["events"], i
            )
        copy = deepcopy(chart)
        versions = list(motif.develop(chart, doc, plan).values())
        self.assertEqual(copy, chart)
        self.assertEqual(len(versions), 4)

        def keys(v, start):
            return [e["key"] for e in v["events"] if e["bar"] == start]

        for k, v in enumerate(versions):
            self.assertEqual(sorted(keys(v, 181)), [72, 72, 76, 76, 77, 77])
            self.assertEqual(keys(v, 181), keys(versions[k % 2], 181))
            self.assertEqual(keys(v, 154), keys(versions[2 * (k // 2)], 154))
        self.assertNotEqual(keys(versions[0], 181), keys(versions[1], 181))
        self.assertRaises(
            ValueError, motif.develop, chart, doc, dict(plan, orders=[[], []])
        )
        self.assertRaises(
            ValueError, motif.develop, chart, doc, dict(plan, cues=[146, 180])
        )


if __name__ == "__main__":
    unittest.main()
