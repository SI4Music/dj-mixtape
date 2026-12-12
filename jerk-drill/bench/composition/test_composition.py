"""Deterministic music controls and a clean full-session round trip without external recordings."""

import sys
import tempfile
import unittest
from pathlib import Path

import mido
import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
sys.path.insert(0, str(ROOT.parent / "producer"))
from producer import compose_audit, performance, pocket, session, songwriting, theme
from producer.search import batch
from producer.source import SR, load, save
from test_producer import fixture


def geometry(bars):
    return [
        {
            "start": i * 1.0,
            "end": i + 1.0,
            "section": "verse",
            "root": 4,
            "third": 3,
            "voice": [0.0] * 16,
            "energy": 0.75,
        }
        for i in range(bars)
    ]


def passage(keys):
    t = np.arange(SR // 8) / (SR // 8)

    def voice(k):
        angle = 2 * np.pi * 440 * 2 ** ((k - 69) / 12) * t / 8
        return (
            0.16
            * (np.sin(angle) + 0.17 * np.sin(angle * 2))
            * np.minimum(1, 80 * np.minimum(t, 1 - t))
        )

    # Use an exact sample clock for the 1/8 bar boundaries.
    return np.concatenate(
        [
            np.resize(voice(k), round((i + 1) * SR / 8) - round(i * SR / 8))
            for i, k in enumerate(keys)
        ]
    ).astype("float32")


class Tests(unittest.TestCase):
    def test_key_change(self):
        melody = [59, 59, 62, 64, 66, 66, 67, 67, 66, 64, 62, 62, 59, 62, 64, 64] * 2
        v = passage(melody + [61] * 32 + [k + 2 for k in melody])
        m = theme.analyze({"bars": geometry(12)}, v, 0)
        self.assertEqual(
            [(r["bar"], r["shift"]) for r in m["instances"]], [(0, 0), (8, 2)]
        )
        self.assertEqual(m["status"], "repeated")
        self.assertTrue(3 <= len(m["motif"]["notes"]) <= 5)

    def test_abstention(self):
        for v in [
            np.zeros(8 * SR),
            passage([64] * 64),
            0.001 * passage([59, 62, 64, 66] * 16),
        ]:
            m = theme.analyze({"bars": geometry(8)}, v)
            self.assertEqual(m["status"], "insufficient pitch evidence")
            self.assertIsNone(m["motif"])
            self.assertEqual(songwriting.automatic(geometry(8), m, []), ([], []))

    def test_no_false_call_on_reversed_cells(self):
        seq = np.random.default_rng(25).integers(0, 12, 32)
        c = np.eye(12)[np.r_[seq, seq[::-1]]]
        result = theme.recurring(c, anchor=0)
        self.assertEqual(len(result[0]["instances"]), 1)

    def test_octave_and_rests(self):
        b = geometry(24)
        for i, x in enumerate(b):
            x["root"] = [1, 1, 1, 1, 2, 9, 6, 11][i % 8]
        roles = songwriting.forms(
            b,
            {"instances": []},
            {"sections": [[0, "crest"], [8, "rest"], [16, "answer"]], "cuts": [[3, 5]]},
        )
        for mode in ("lift", "drift"):
            notes = pocket.rhythm(b, roles, mode)
            self.assertTrue(all(not 8 <= n["bar"] < 16 for n in notes))
            self.assertTrue(all(e["slot"] < 5 for e in notes if e["bar"] == 3))
            stats = compose_audit.event_summary(notes)
            self.assertEqual(stats["overlap"], 0)
            self.assertEqual(stats["long_slides"], 0)

    def test_fast_pickup(self):
        for span in (1.2, 1.44):
            b = geometry(8)
            for i, bar in enumerate(b):
                bar.update(start=span * i, end=span * (i + 1))
            roles = songwriting.forms(b, {"instances": []}, {"sections": [[0, "call"]]})
            score = pocket.rhythm(b, roles, "lift")
            ghost = next(
                e
                for e in score
                if e["bar"] == 3 and e["lane"] == "snare" and e["gain"] == 0.25
            )
            self.assertEqual(ghost["slot"], 13 if span == 1.2 else 15)
            self.assertEqual(compose_audit.event_summary(score)["crowded_hits"], 0)

    def test_bass_and_voicings(self):
        b = geometry(5)
        b[2].update(root=11, third=3)
        voicings = songwriting.voicings(b, [[60] * 8] * 5, 0, 5)
        for chord, pair in zip(b, voicings):
            self.assertLess(pair[0], pair[1])
            for key in pair:
                self.assertIn((key - chord["root"]) % 12, (0, 3, 7))
        scores = [{"lane": "sub", "time": 0.26, "duration": 0.48}]
        songwriting.statement(
            b,
            [{"key": k} for k in (59, 62, 64)],
            {
                "bar": 0,
                "lane": "sub",
                "gain": 0.8,
                "shift": 2,
                "octave": -2,
                "order": [0, 1, 2],
                "slots": [1, 4, 7],
            },
            scores,
            0,
        )
        self.assertEqual([e["key"] for e in scores], [37, 40, 42])
        with self.assertRaises(ValueError):
            performance.validate(
                {
                    "form": [1] * 5,
                    "schema": "drill-composition-1",
                    "events": scores + [scores[0]],
                },
                {"frames": 5 * SR, "bars": b},
            )

    def test_render_midi_and_tamper(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            brief = root / "brief.json"
            audio = root / "old"
            out = root / "new"
            m = root / "map.json"
            doc = fixture(root)
            save(brief, doc)
            batch(brief, root, audio, full=1, print_stems=True)
            theme.inspect(brief, audio, m)
            score = root / "score.json"
            songwriting.write(brief, audio, m, score)
            extra = load(score)
            self.assertTrue(extra["events"])
            # An abstention can still accept deliberately written performance notes.
            extra["events"].append(
                {
                    "lane": "pluck",
                    "slot": 0,
                    "bar": 0,
                    "time": 0.0,
                    "duration": 0.28,
                    "gain": 0.75,
                    "pan": 0.25,
                    "key": 74,
                }
            )
            save(score, extra)
            performance.render(brief, audio, score, out, stems=True, contrasts=True)
            report = compose_audit.audit(brief, audio, out, root / "check.json")
            self.assertTrue(report["stems"]["same_lead"])
            self.assertLess(report["stems"]["relative_rms_db"], -90.0)
            session.export(brief, audio, "edit", out / "notes.mid", composition=score)
            self.assertIn(
                "Pluck", [k.name for k in mido.MidiFile(out / "notes.mid").tracks]
            )
            self.assertEqual(sf.info(out / "mix.flac").frames, doc["frames"])
            with self.assertRaises(FileExistsError):
                performance.render(brief, audio, score, out)
            (out / "mix.flac").write_bytes((out / "before.flac").read_bytes())
            with self.assertRaises(ValueError):
                compose_audit.audit(brief, audio, out, root / "second.json")
            bad = load(m)
            bad["lead"] = "wrong"
            save(m, bad)
            with self.assertRaises(ValueError):
                songwriting.write(brief, audio, m, root / "bad.json")
            with self.assertRaises(ValueError):
                songwriting.forms(
                    doc["bars"], {"instances": []}, {"sections": [[4, "verse"]]}
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
