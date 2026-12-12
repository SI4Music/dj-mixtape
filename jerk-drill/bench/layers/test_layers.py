"""Checks for the post-composition layer workflow using no commercial recordings."""

import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
sys.path.insert(0, str(ROOT.parent / "producer"))
sys.path.insert(0, str(ROOT))
from producer import layer_sound as sound
from producer import layers, performance, songwriting, theme
from producer.bank import DEFAULT
from producer.fx_score import STOCK
from producer.layer_audit import audit
from producer.search import batch
from producer.source import SR, load, read, save
from test_producer import fixture
from verify import verify


class TestLayers(unittest.TestCase):
    def cue(self, k):
        ev = layers.event(k, 0.23, 1.4, -8, "Test return.", 315)
        if k in layers.DONORS:
            ev.update(source_at=0.1, take=0.195)
        if k == "echo":
            ev["pan"] = 0.44
        return ev

    def test_wet_buses_and_key(self):
        x = (
            np.random.default_rng(245).standard_normal((SR * 2, 2), dtype="float32")
            * 0.05
        )
        for k in sound.WET:
            with self.subTest(bus=k):
                cue = self.cue(k)
                src = {cue["source"]: x, "lead": x}

                def get(depth, source=src, cue=cue, k=k):
                    return sound.returns(
                        k,
                        [cue],
                        source,
                        np.ones(len(x), np.float32),
                        [0],
                        [0.418],
                        depth,
                    )[0]

                dry = get(0)
                self.assertGreater(np.max(abs(dry)), 0)
                self.assertFalse(dry[: sound.n(0.23)].any())
                self.assertFalse(dry[sound.n(1.4) :].any())
                self.assertTrue(np.array_equal(dry, get(0)))
                np.testing.assert_allclose(get(6.02), dry * sound.amp(-6.02), atol=1e-7)
                self.assertFalse(sound.make(cue, np.zeros_like(x), 0.41).any())
                if k == "grit":
                    self.assertTrue(np.array_equal(dry[:, 0], dry[:, 1]))

    def test_reserve_and_reject(self):
        cue = self.cue("echo")
        keep, held = layers.reserve(
            [cue], [{"time": 0.35, "duration": 0.1, "lane": "pluck"}]
        )
        self.assertEqual([k["bus"] for k in held], ["echo"])
        self.assertFalse(keep)
        score = {
            "schema": layers.SCHEMA,
            "inputs": {},
            "duck_db": layers.DUCK,
            "trim_db": dict.fromkeys(layers.BUSES, 0),
            "events": [cue],
        }
        layers.validate(score, {}, 2 * SR)
        for edit in (
            {"source_at": 1.98},
            {"start": -0.01},
            {"source": "snare"},
            {"pan": 2},
            {"db": 9},
        ):
            score["events"] = [dict(cue, **edit)]
            with self.assertRaises(ValueError):
                layers.validate(score, {}, 2 * SR)
        with self.assertRaises(ValueError):
            layers.validate(score, {"master": "wrong"}, 2 * SR)
        score["events"] = [cue, cue.copy()]
        with self.assertRaises(ValueError):
            layers.validate(score, {}, 2 * SR)

    def test_image_and_abstention(self):
        x = (
            np.random.default_rng(246).standard_normal((2 * SR, 2), dtype="float32")
            * 0.04
        )
        zero = np.zeros_like(x)
        e = self.cue("motion")
        e["source"] = "image"
        d = layers.edits("motion", [e], {"bed": x, "lead": zero}, np.zeros(len(x)))
        self.assertTrue(d.any())
        self.assertFalse(d.mean(1).any())
        row = audit(x, x, zero, zero)
        self.assertEqual(row["together_s"], 0)
        self.assertEqual(row["returns_to_direct_db"], [])
        with self.assertRaises(ValueError):
            layers.draft({"bars": []}, {"events": []}, zero)

    def test_full_print(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            brief, session, notes, previous, themefile, file, out = [
                root / k
                for k in (
                    "brief.json",
                    "mix",
                    "song.json",
                    "parent",
                    "theme.json",
                    "layers.json",
                    "new",
                )
            ]
            doc = fixture(root)
            save(brief, doc)
            batch(brief, root, session, full=1, print_stems=True)
            theme.inspect(brief, session, themefile)
            songwriting.write(brief, session, themefile, notes)
            performance.render(brief, session, notes, previous)
            layers.plan(brief, session, previous, file, DEFAULT)
            self.assertTrue(load(file)["events"])
            protected = root / "protected.json"
            layers.plan(
                brief, session, previous, protected, DEFAULT, protect_vocal=True
            )
            self.assertEqual(load(protected)["events"], load(file)["events"])
            self.assertGreater(
                load(protected)["duck_db"]["room"], load(file)["duck_db"]["room"]
            )

            def print_to(folder, **kw):
                return layers.render(
                    brief,
                    session,
                    previous,
                    file,
                    folder,
                    DEFAULT,
                    None,
                    STOCK,
                    None,
                    **kw,
                )

            report = print_to(out, controls=True, pack_stems=True)
            self.assertLess(report["checks"]["parent"]["residual_db"], -88)
            self.assertEqual(len(report["levels"]), 4)
            self.assertLess(
                verify(out / "tracks.zip", out / "mix.flac")["delivery_residual_db"],
                -88,
            )
            self.assertEqual(sf.info(out / "mix.flac").frames, doc["frames"])
            silent = root / "no_changes"
            print_to(silent, mute=layers.BUSES, controls=True)
            self.assertFalse(read(silent / "wet.flac").any())
            layers.null_error(read(silent / "mix.flac"), previous / "mix.flac")
            with self.assertRaises(FileExistsError):
                print_to(out)
            (previous / "mix.flac").write_bytes(b"invalid")
            with self.assertRaises(ValueError):
                print_to(root / "invalid")


if __name__ == "__main__":
    unittest.main(verbosity=2)
