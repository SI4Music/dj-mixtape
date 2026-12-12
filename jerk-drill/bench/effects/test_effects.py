"""Offline controls for sources, arrangement, ablations, renders and the audit."""

import sys
import tempfile
import unittest
from copy import deepcopy
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
sys.path.insert(0, str(ROOT.parent / "producer"))
from producer import dynamics, foley, fx, fx_audit, fx_score, fx_sound, phrase
from producer.search import batch
from producer.source import SR, load, read, save
from test_producer import fixture


class Effects(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_generators(self):
        spec = foley.ASSETS / "synthesis.json"
        folder = self.root / "kit"
        foley.build(spec, folder)
        meta = load(folder / "bank.json")
        stock = load(fx_score.STOCK / "bank.json")
        self.assertEqual(
            [r["sha256"] for r in meta["sounds"]],
            [r["sha256"] for r in stock["sounds"]],
        )
        for r in meta["sounds"]:
            self.assertLessEqual(
                np.max(abs(read(folder / r["file_name"], True))), 0.500001
            )
        with self.assertRaises(FileExistsError):
            foley.build(spec, folder)
        one = {
            "engine": "files",
            "sounds": [{"id": "rim", "role": "tick", "file": "kit/birch.wav"}],
        }
        source = self.root / "files"
        save(source, one)
        with self.assertRaises(ValueError):
            foley.build(source, self.root / "input")
        one["rights"] = "Synthetic control"
        save(source, one)
        foley.build(source, self.root / "input")
        bank = fx_score.read_bank(self.root / "input")
        self.assertEqual(bank[0]["tick"], ["rim"])
        (folder / "birch.wav").write_bytes(b"wrong")
        with self.assertRaises(ValueError):
            fx_score.read_bank(folder)
        with self.assertRaises(ValueError):
            foley.check_model(self.root)
        with self.assertRaises(ValueError):
            foley.crop(np.zeros(SR), SR, "air")

    def test_voice_protection_and_negative_controls(self):
        t = np.arange(3 * SR) / SR
        voice = np.repeat(
            (0.17 * np.sin(2 * np.pi * t * 220) * (t < 1.5))[:, None], 2, axis=1
        ).astype("float32")
        raw = np.repeat(
            (0.1 * np.sin(2 * np.pi * 2100 * t))[:, None], 2, axis=1
        ).astype("float32")
        env, base = fx_score.envelope(voice)
        wet = fx_sound.project(raw, 0, fx_sound.guard_curve(env, base, 14))
        measure = fx_audit.exposure(voice, raw, wet, 0.6)
        self.assertLess(measure["guard_delta_db"], -9)
        self.assertLess(measure["sub_share"], 0.001)
        self.assertLess(measure["wet_share"], measure["shift_share"])
        self.assertAlmostEqual(
            measure["wet_share"],
            fx_audit.exposure(voice, raw * 0.4, wet * 0.4, 0.6)["wet_share"],
            places=6,
        )
        self.assertEqual(
            fx_audit.exposure(voice, raw, raw * 0, 0.6)["status"], "silent return"
        )
        self.assertEqual(
            fx_audit.exposure(voice, raw, raw * [1, -1], 0.6)["mono_share"], 0.0
        )
        bass = np.repeat((0.1 * np.sin(2 * np.pi * 50 * t))[:, None], 2, axis=1)
        self.assertGreater(fx_audit.exposure(voice, bass, bass, 0.6)["sub_share"], 0.95)
        self.assertEqual(
            fx_audit.exposure(voice * 0, raw, wet, 0.6)["status"],
            "no activity contrast",
        )

    def test_answer(self):
        t = np.arange(3 * SR) / SR
        v = np.repeat(
            (0.17 * np.sin(2 * np.pi * t * 220) * (t < 1.5))[:, None], 2, axis=1
        ).astype("float32")
        e = {
            "kind": "phrase",
            "pan": 0.32,
            "beat_s": 0.5,
            "seconds": 0.5,
            "db": -11,
            "at": 1.6,
            "id": "song",
            "source_s": 0.5,
            "source_hz": 220,
            "notes": [[0, 69, 0.9, 1]],
        }
        s = {"schema": "drill-fx-1", "guard_db": 14, "old_send_db": -3, "events": [e]}
        wet, _, _, send, *_ = fx_sound.arrange_returns(v, s, {}, {})
        a = fx_sound.arrange_returns(v, s, {}, {}, ["phrase"], True)
        self.assertGreater(abs(wet).max(), 0.01)
        self.assertEqual(abs(a[0]).max(), 0)
        np.testing.assert_array_equal(a[3], send)
        self.assertLess(send.min(), 1)
        self.assertEqual(fx_sound.arrange_returns(v, s, {}, {}, ["phrase"])[3].min(), 1)
        self.assertAlmostEqual(
            np.argmax(abs(np.fft.rfft(wet.mean(1)))) / 3, 440, delta=3
        )
        for key, val in [("source_hz", 440), ("at", 4), ("notes", [[0, 100, 0.9, 1]])]:
            invalid = deepcopy(s)
            invalid["events"][0][key] = val
            with self.assertRaises(ValueError):
                fx_sound.arrange_returns(v, invalid, {}, {})

    def test_revision(self):
        t = np.arange(3 * SR) / SR
        v = np.repeat(
            (0.14 * np.sin(2 * np.pi * t * 220) * (t > 1.5))[:, None], 2, axis=1
        ).astype("float32")
        e = {
            "kind": "rake",
            "asset": "birch",
            "pan": 0.2,
            "beat_s": 0.5,
            "seconds": 0.24,
            "db": -11,
            "at": 1.64,
            "id": "crash",
        }
        s = {"schema": "drill-fx-1", "guard_db": 14, "old_send_db": -3, "events": [e]}
        roles, data, _ = fx_score.read_bank(fx_score.STOCK)
        answer = fx_sound.revise_positions(v, s, [{"start": 0}], roles, data)
        row = answer["changes"][0]
        self.assertEqual(row["action"], "moved")
        self.assertGreater(row["guard_after_db"] - row["guard_before_db"], 3)
        self.assertGreaterEqual(row["after_s"], 1.64 - 1.0)
        self.assertTrue(s["events"][0]["at"] == 1.64)
        e["at"] = 2.68
        self.assertTrue(
            fx_sound.revise_positions(v, s, [{"start": 0}], roles, data)["events"][0][
                "bypass"
            ]
        )

    def test_end_to_end(self):
        root = self.root
        brief = root / "brief.json"
        session = root / "session"
        doc = fixture(root)
        save(brief, doc)
        batch(brief, root, session, full=1, print_stems=True)
        self.assertGreater(
            phrase.scout(brief, session, root / "scout.json")["vowels"], 0
        )
        base = root / "score.json"
        second = root / "second.json"
        final = root / "final.json"
        fx_score.plan(brief, session, base)
        fx.revise(brief, session, base, second)
        fx_score.swap(second, fx_score.STOCK, fx_score.STOCK, root / "swap.json")
        self.assertEqual(load(root / "swap.json")["events"], load(second)["events"])
        dynamics.write(brief, second, final)
        out = root / "mix"
        report = fx.render(brief, session, final, out, stems=True)
        self.assertLess(report["baseline_residual_db"], -88)
        self.assertEqual(sf.info(out / "mix.flac").frames, doc["frames"])
        self.assertEqual(
            fx_audit.checks(brief, session, out)["listener_status"], "unrated"
        )
        self.assertGreater(abs(read(out / "stems/performance-delta.wav")).max(), 0.0001)
        with self.assertRaises(FileExistsError):
            fx.render(brief, session, final, out)
        (out / "mix.flac").write_bytes((out / "before.flac").read_bytes())
        with self.assertRaises(ValueError):
            fx_audit.checks(brief, session, out)
        original = read(session / "lead.wav")
        sf.write(session / "lead.wav", original * 0.99, SR, subtype="FLOAT")
        with self.assertRaises(ValueError):
            fx.inputs(brief, session, final, fx_score.STOCK)
        sf.write(session / "lead.wav", original[:-50], SR, subtype="FLOAT")
        with self.assertRaises(ValueError):
            fx_score.plan(brief, session, root / "new.json")


if __name__ == "__main__":
    unittest.main(verbosity=2)
