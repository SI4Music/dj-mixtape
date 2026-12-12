"""Run deterministic local controls without network, external models or a listener panel."""

import tempfile, unittest, sys, copy
from pathlib import Path
import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "scripts"))
from producer.source import analyze, save, load, SR, validate, clock
from producer.bank import catalog, palettes, DEFAULT
from producer.score import notes, replies
from producer.revision import apply, revise
from producer.search import batch, FEATURES, prior
from producer.feedback import check, fit, aggregate
from producer.session import export


def fixture(root):
    t = np.arange(SR * 16) / SR
    p = 2 * np.pi * t
    parts = {
        "vocals": np.sin(220 * p) * 0.12 * (np.sin(p * 0.75) > 0),
        "other": 0.08 * (np.sin(130.813 * p) + np.sin(155.56 * p) + np.sin(196 * p)),
        "drums": np.exp(-17 * (t % 0.5)) * np.sin(p * 82) * 0.14,
        "bass": np.sin(p * 65.406) * 0.17,
    }
    for name, x in parts.items():
        sf.write(root / (name + ".wav"), np.column_stack([x, x]), SR, subtype="FLOAT")
    return analyze(root, bpm=120, origin=0, hook=0)


class Controls(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_instrument_bank(self):
        index = catalog(DEFAULT)
        self.assertEqual(index, load(DEFAULT / "index.json"))
        sets = palettes(index, 0.19)
        self.assertEqual(len({v for k in sets for v in k.values()}), 9)

    def test_clock(self):
        with self.assertRaises(ValueError):
            clock(None, 124, None, 17)
        _, grid = clock(
            HERE / "results/grids/db-9d0201ae31-beats.csv", None, None, 11878895 / SR
        )
        self.assertLess(grid["repair"]["raw_phase_agreement"], 0.6)
        self.assertLess(grid["repair"]["p95_error_ms"], 20)
        self.assertAlmostEqual(grid["bpm"], 180, places=1)
        t, _ = clock(None, 120, 0.52, 20)
        self.assertEqual(t[0], 0.52)

    def test_sealed_and_harmonic(self):
        p = fixture(self.root)
        self.assertEqual(p["task"], "original-only")
        self.assertTrue(all(b["root"] == 0 for b in p["bars"]))
        ev = notes(p, "swing", "slide")
        self.assertTrue(any(e.get("glide") != e.get("key") for e in ev))
        for b in p["bars"]:
            b["voice"] = [1.0] * 16
            b["root"] = None
        self.assertFalse(replies(p))
        self.assertFalse(any(e["lane"] == "sub" for e in notes(p, "skip", "punch")))
        sf.write(self.root / "bass.wav", np.zeros(30), SR)
        with self.assertRaises(ValueError):
            validate(p, self.root)

    def test_reconstruction_controls(self):
        x = np.random.default_rng(34).normal(0, 0.04, (SR * 7, 2)).astype("float32")
        self.assertLess(abs(apply(x, np.zeros((4, 6))) - x).max(), 1e-6)
        src = self.root / "src.wav"
        sf.write(src, x, SR, subtype="FLOAT")
        g = revise(src, src, self.root)
        self.assertEqual(g["selected"], 0)
        np.testing.assert_array_equal(
            sf.read(self.root / "revision.wav", dtype="float32")[0], x
        )
        sf.write(self.root / "wrong.wav", x[:-1], SR)
        with self.assertRaises(ValueError):
            revise(src, self.root / "wrong.wav", self.root)

    def test_empty_feedback(self):
        state = aggregate(HERE / "results/study.json", [], self.root / "test.json")
        self.assertEqual(state["status"], "insufficient evidence")
        self.assertNotIn("weights", state)
        with self.assertRaises(ValueError):
            prior(state, {})

    def test_reject_bad_exports(self):
        m = load(HERE / "results/study.json")
        data = dict(study=m["study"], session="unit-test-session", results=[])
        for p in m["pairs"]:
            a, b = [s["sha256"] for s in p["sides"]]
            data["results"].append(
                dict(
                    id=p["id"],
                    start=p["start"],
                    seconds=p["seconds"],
                    A=a,
                    B=b,
                    exposure=dict(A=3.1, B=3.2),
                    decision="Both",
                    picked="Both",
                    reason="Other or unsure",
                )
            )
        self.assertFalse(check(data, m)[0])
        for key, value in [
            ("exposure", dict(A=1, B=4)),
            ("A", "fabricated"),
            ("seconds", 3),
            ("picked", "A"),
        ]:
            wrong = copy.deepcopy(data)
            wrong["results"][0][key] = value
            with self.assertRaises(ValueError):
                check(wrong, m)
        row = next(x for x in data["results"] if x["A"] == x["B"])
        row.update(decision="B", picked=row["B"])
        with self.assertRaises(ValueError):
            check(data, m)

    def test_synthetic_ranker_direction(self):
        # In-memory mathematical fixture only. Never export this model or these choices.
        delta = np.eye(len(FEATURES))[0]
        rows = [(str(i), str(j), delta) for i in range(12) for j in range(24)]
        m = fit(rows)
        self.assertEqual(m["status"], "validated")
        self.assertGreater(m["weights"][0], 0)
        self.assertEqual(
            fit([(a, s, delta * 0) for a, s, d in rows])["status"],
            "held-out check failed",
        )

    def test_scores_and_midi(self):
        import mido

        p = fixture(self.root)
        f = self.root / "brief.json"
        save(f, p)
        out = self.root / "out"
        r = batch(f, self.root, out, full=1, print_stems=True)
        self.assertEqual(r["unique"], 72)
        self.assertEqual(r["listener_status"], "unrated")
        self.assertNotEqual(
            r["routes"]["first"]["pocket"], r["routes"]["other"]["pocket"]
        )
        self.assertEqual(sf.info(out / "edit.flac").frames, p["frames"])
        export(f, out, "edit", out / "edit.mid")
        self.assertEqual(len(mido.MidiFile(out / "edit.mid").tracks), 5)


if __name__ == "__main__":
    unittest.main(verbosity=2)
