"""Unit tests for real musical alternatives, negative controls and first-listen scoring."""

import json
import sys
import unittest
from copy import deepcopy

import numpy as np

# isort: split
import responses
from sources import HERE

sys.path.insert(0, str(HERE.parents[1] / "scripts"))
# isort: split
from producer import branches, context, exposure


def document(name):
    return json.loads((HERE / "results" / (name + ".json")).read_text())


def chart(i, j):
    order = ([60, 64, 65], [60, 65, 64])
    statements = []
    events = []
    for sid, (bar, notes) in enumerate(
        [
            (0, [65, 64, 60]),
            (15, order[i]),
            (28, order[i]),
            (50, [65, 64, 60, *order[j]]),
            (66, [60, 63, 67]),
        ]
    ):
        statements.append(
            {"order": list(range(len(notes))), "slots": list(range(len(notes)))}
        )
        events.extend(
            {
                "lane": "pluck",
                "statement": sid,
                "time": bar * 2 + n * 0.12,
                "duration": 0.1,
                "key": val,
                "slot": n,
                "bar": bar,
            }
            for n, val in enumerate(notes)
        )
    return {
        "events": events,
        "statements": statements,
        "development": {
            "cue_order": i,
            "reply_order": j,
            "statement_ids": [1, 2, 3],
            "plan": {"reply_slots": [3, 4, 5]},
        },
    }


class Composition(unittest.TestCase):
    def test_pitch(self):
        wave = np.sin(np.arange(12000) * 2 * np.pi * 440 / 12000)
        x = context.pitches(wave, 12000)
        y = context.pitches(wave * 0.08, 12000)
        self.assertEqual(np.argmax(x.mean(axis=0)), 9)
        self.assertAlmostEqual(context.tone(x, y), 1, places=5)
        with self.assertRaises(ValueError):
            context.pitches(0 * wave, 12000)

    def test_frame_permutation(self):
        x = np.eye(12)[[0, 2, 4, 0, 2, 4, 0, 2, 4, 5, 9, 2, 1, 7]]
        a = context.compare(x, x[:4], x[-4:])
        b = context.compare(x[::-1], x[:4], x[-4:])
        self.assertNotEqual(a["last"], b["last"])
        self.assertAlmostEqual(a["all"], b["all"])

    def test_blind_note(self):
        def line(k, seq):
            return {
                "bar": k,
                "keys": seq,
                "ticks": [16 * k + j for j in range(len(seq))],
            }

        seed = [
            line(0, [53, 56, 59]),
            line(4, [60, 62, 64, 65]),
            line(8, [72, 74, 76, 79]),
            line(12, [53, 56, 59]),
        ]
        r = branches.first([60, 62, 64, 65], 256, seed)
        self.assertEqual(r, branches.first([60, 62, 64, 68], 256, seed))
        self.assertEqual(r["options"], [65, 67])
        self.assertEqual(r["repeat"], 67)
        self.assertEqual(r["lead_match"], 65)
        self.assertIsNone(branches.first([60, 62, 64, 65], 256, seed[:2]))
        with self.assertRaises(ValueError):
            branches.first([60, 62, 64, 65], 10, seed)

    def test_history(self):
        four = [chart(i, j) for i in range(2) for j in range(2)]
        trace = context.trace(four)
        for k in ("without_cues", "last_eight_bars", "prior"):
            self.assertEqual(trace["windows"][k]["mismatch_cost"], 0)
        self.assertGreater(trace["windows"]["all_statements"]["mismatch_cost"], 0)
        four[0]["events"][-1]["key"] += 3
        self.assertEqual(context.trace(four), trace)
        four[0]["events"][0]["key"] += 1
        with self.assertRaises(ValueError):
            context.trace(four)

    def test_space(self):
        c = chart(0, 0)
        short = exposure.omit(c)
        self.assertEqual(len(c["events"]) - len(short["events"]), 3)
        self.assertEqual(
            [e["key"] for e in short["events"] if e["statement"] == 3], [65, 64, 60]
        )
        self.assertIn("development", c)
        self.assertNotIn("development", short)
        self.assertEqual(short["events"][-3:], c["events"][-3:])

    def test_trials_and_downloads(self):
        table = json.loads((HERE / "stimuli.json").read_text())
        self.assertEqual(len({k for k, _, _ in table}), 243)
        self.assertTrue(
            all(
                url.startswith("https://osf.io/download/")
                and len(sha) == 64
                and k.startswith("stim/")
                and ".." not in k
                for k, url, sha in table
            )
        )
        raw = document("audience")["prediction"]
        self.assertEqual(raw["clean_answered"], 3058)
        self.assertEqual(
            sum(sum(p) for q in document("choices").values() for p in q.values()), 3058
        )
        data = document("hearing")
        self.assertEqual(data["primary"]["decisions"], 2044)
        self.assertEqual(data["null"]["decisions"], 1014)
        self.assertLess(data["crossed_intervals"]["all_minus_wrong_prompt"][0], 0)
        for v, d in document("branches").items():
            self.assertEqual(d["available"], d["unseen"] + d["all"]["questions"])
            self.assertGreaterEqual(d["only_distant"]["median_nearest_lag"], 16)
            self.assertLess(d["only_distant"]["lead_minus_alternate"][1], 0)
            self.assertGreater(d["only_distant"]["lead_minus_alternate"][2], 0)
            self.assertLess(document("variants")[v]["test"]["add_history"][1], 0)
        playback = document("playback")
        self.assertEqual(len(playback), 15)
        for n in range(3):
            self.assertEqual(
                len({r["last_eight_sha"] for r in playback if r["ending"] == n}), 1
            )
            self.assertEqual(
                len({r["first_part_sha"] for r in playback if r["history"] == n}), 1
            )
            self.assertLess(
                np.ptp([r["lufs_i"] for r in playback if r["history"] == n]), 0.2
            )


class Listening(unittest.TestCase):
    def setUp(self):
        self.m = document("print")

    def fake(self, i, j, r, k=0):
        start = 0 if i != 2 else self.m["short_start"]
        seconds = self.m["seconds"] - start
        return {
            "study": self.m["study"],
            "schema": "context-response-1",
            "session": f"{i * 100 + j * 10 + k:032x}",
            "history": i,
            "ending": j,
            "first": True,
            "blind": True,
            "complete": True,
            "seconds": seconds,
            "start": start,
            "elapsed": seconds + 0.015,
            "interruptions": 0,
            "answers": dict.fromkeys(responses.QUESTIONS, r),
        }

    def test_empty(self):
        self.assertEqual(responses.summarize(self.m, []), document("status"))
        with self.assertRaises(ValueError):
            responses.summarize(dict(self.m, target=3), [])
        d = responses.summarize(self.m, [self.fake(0, 0, 1)])
        self.assertIsNone(
            d["contrasts"]["change_minus_repeat"]["by_question"]["fit"][
                "mean_difference"
            ]
        )

    def test_screening(self):
        a = self.fake(0, 1, 3)
        for key, value in [
            ("complete", False),
            ("first", False),
            ("blind", False),
            ("study", "wrong"),
            ("start", 248),
            ("elapsed", 1),
            ("seconds", 20),
            ("history", 5),
            ("ending", True),
            ("session", "a"),
            ("interruptions", 1),
            ("elapsed", float("nan")),
        ]:
            self.assertIsNotNone(responses.valid(dict(a, **{key: value}), self.m))
        b = deepcopy(a)
        b["answers"]["fit"] = True
        self.assertIsNotNone(responses.valid(b, self.m))
        self.assertEqual(responses.summarize(self.m, [a, a])["included"], 1)
        self.assertEqual(
            responses.summarize(self.m, [a, self.fake(0, 1, 4)])["included"], 0
        )

    def test_order(self):
        m = self.m
        self.assertEqual(m["trace"]["mixed_order"]["order_effect"], 0)
        matrix = [[6, 3, 2], [3, 6, 2], [3, 3, 2], [6, 3, 2], [3, 6, 2]]
        rows = [
            self.fake(i, j, v)
            for i, row in enumerate(matrix)
            for j, v in enumerate(row)
        ]
        result = responses.summarize(m, rows)
        self.assertEqual(result["included"], 15)
        for label, x in [
            ("first_cue_match_holding_second", 3),
            ("second_cue_match_holding_first", 0),
            ("latest_minus_first_once_each", -3),
        ]:
            self.assertEqual(
                result["contrasts"][label]["by_question"]["fit"]["mean_difference"], x
            )

    def test_direction(self):
        matrix = [[3, 6, 2], [6, 3, 2], [5, 3, 3]]
        rows = [
            self.fake(i, j, v)
            for i, row in enumerate(matrix)
            for j, v in enumerate(row)
        ]
        result = responses.summarize(self.m, rows)
        self.assertIsNone(
            result["contrasts"]["change_minus_repeat"]["by_question"]["fit"]["interval"]
        )
        doubled = rows + [
            self.fake(i, j, v, 1)
            for i, row in enumerate(matrix)
            for j, v in enumerate(row)
        ]
        result = responses.summarize(self.m, doubled)
        for label, x in [
            ("change_minus_repeat", 3),
            ("change_minus_space", 4),
            ("change_gain_over_short", 3),
            ("repeat_minus_space", 1),
            ("short_end_bias", 2),
        ]:
            q = result["contrasts"][label]["by_question"]["fit"]
            self.assertEqual(q["mean_difference"], x)
            self.assertEqual(q["interval"], [x, x])
        self.assertIsNone(result["decision"])


if __name__ == "__main__":
    unittest.main()
