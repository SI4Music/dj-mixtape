"""Invariant tests with no neural downloads, published recordings or raw listener labels."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from learn import davidson, fit
from producer import taste
from producer.musicality import describe
from producer.source import digest, load
from scipy.signal import butter, sosfilt
from single import patch


class Listen(unittest.TestCase):
    def setUp(self):
        self.sr = 12000
        r = np.random.default_rng(7)
        self.y = r.normal(size=60000).astype("float32") * 0.05
        self.model = load(taste.MODEL)

    def test_order(self):
        x = np.array([[2.0, 0], [0.0, 1.0], [1.0, -1.0], [1.0, 0.2]])
        y = np.array([1, 0, 1, -1])
        b, z, _ = fit(x, y)
        bb, zz, _ = fit(-x, -y)
        np.testing.assert_allclose(b, bb, atol=1e-6)
        np.testing.assert_allclose(
            davidson(x @ b, z), davidson(-x @ bb, zz)[:, ::-1], atol=1e-6
        )
        self.assertGreater(davidson(np.array([0.0]), z)[0, 1], 0)

    def test_gain_and_input(self):
        a = describe(self.y, self.sr)
        self.assertEqual(a, describe(self.y * 0.5, self.sr))
        for y in (self.y[:-4], self.y * 0, self.y * np.nan):
            with self.assertRaises(ValueError):
                describe(y, self.sr)

    def test_probes(self):
        a = taste.sample(self.y, self.sr)
        for key, y in [
            ("copy", np.tile(self.y[:12000], 5)),
            ("same", self.y / 2),
            ("filter", sosfilt(butter(4, 1700, fs=self.sr, output="sos"), self.y)),
        ]:
            b = taste.sample(y, self.sr)
            ab = taste.contrasts(self.model, a, b)
            ba = taste.contrasts(self.model, b, a)
            self.assertIn(key, ab["flags"])
            self.assertEqual(ab["flags"], ba["flags"])
            self.assertAlmostEqual(ab["music"], -ba["music"], places=6)
            self.assertAlmostEqual(sum(ab["parts"].values()), ab["music"], places=5)

    def test_silence_protection(self):
        p = np.ones(400)
        p[:28] = p[130:151] = p[310:325] = p[370:] = 0
        self.assertEqual(taste.gaps(p), [[13.0, 15.1]])
        with self.assertRaises(ValueError):
            taste.gaps(np.zeros(400))

    def test_one_attack(self):
        kick = {"lane": "kick", "time": 3.2, "slot": 0, "bar": 2}
        notes = [{"lane": "sub", "time": 3.9, "slot": 8, "bar": 2}]
        parent = {"events": notes.copy()}
        proposed, attack = patch({"events": [kick]}, parent, 2)
        self.assertEqual(attack, kick)
        self.assertEqual(proposed["events"], [kick, *notes])
        self.assertEqual(parent, {"events": notes})
        with self.assertRaises(ValueError):
            patch({"events": [kick]}, proposed, 2)

    def test_local_offsets_are_applied_once(self):
        with TemporaryDirectory() as f:
            data = {}
            files = {}
            for i in (0, 1):
                path = Path(f) / f"{i}.flac"
                sf.write(
                    path, np.random.default_rng(i).normal(0, 0.04, 150000), self.sr
                )
                files[i] = path
                data[i] = {
                    "sha256": digest(path),
                    "lufs": -17,
                    "windows": [{"centre": t, "voice_db": 1} for t in (6, 4.5, 7.5)],
                }
            vote = {
                "scope": "one passage with shifted boundaries",
                "order": [0, 1],
                "selection": 0,
                "vetoes": {0: [], 1: []},
                "status": "hold",
            }
            result = taste.analyze(data, vote, files)
            out = result["challenges"][1]["passages"]
            self.assertEqual(len(out), 1)
            self.assertEqual(len(out[0]["view"]), 3)
            data[0]["windows"][2]["centre"] = 8
            with self.assertRaises(ValueError):
                taste.analyze(data, vote, files)

    def test_channels(self):
        with TemporaryDirectory() as f:
            path = Path(f) / "x.wav"
            sf.write(path, np.column_stack([self.y, -self.y]), self.sr)
            self.assertTrue(taste.energy_track(path).min() > 0)

    def test_diagnostic_only(self):
        with TemporaryDirectory() as f:
            a, b = [Path(f) / (k + ".flac") for k in "ab"]
            sf.write(a, np.tile(self.y, 4), self.sr)
            sf.write(b, np.tile(self.y[:12000], 20), self.sr)
            data = {
                k: {
                    "sha256": digest(p),
                    "windows": [{"centre": t, "voice_db": 2} for t in (5, 10, 15)],
                    "lufs": -15.0,
                }
                for k, p in [("a", a), ("b", b)]
            }
            decision = {
                "selection": "a",
                "status": "hold",
                "scope": "test",
                "order": ["b", "a"],
                "vetoes": {"a": [], "b": []},
            }
            res = taste.analyze(data, decision, {"a": a, "b": b})
            self.assertEqual((res["selection"], res["listener_votes"]), ("a", 0))
            self.assertIsNone(res["challenges"]["b"]["music"])
            self.assertIn("Withheld", taste.report(res, {"a": "A", "b": "B"}))
            decision["vetoes"]["b"] = ["test"]
            self.assertFalse(taste.analyze(data, decision, {"a": a})["challenges"])
            with self.assertRaises(ValueError):
                taste.analyze(data, decision, {"a": b})


if __name__ == "__main__":
    unittest.main()
