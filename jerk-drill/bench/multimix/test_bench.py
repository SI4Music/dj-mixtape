"""Regression and negative controls for the frozen pilot. No web requests or media needed."""

import json
import unittest
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from itertools import combinations
from pathlib import Path
from tempfile import TemporaryDirectory

from compare import DATA, ROOT, as_day, keyed, metric, primary, read, run, save, summary
from snapshot import delta

RESULTS = ROOT / "results"


class BenchmarkTests(unittest.TestCase):
    def test_frozen_replay(self):
        with TemporaryDirectory() as dest:
            out = Path(dest)
            report = run(DATA / "snapshot.csv", out)
            self.assertEqual(report["works"], 131)
            self.assertEqual(report["coverage"]["count_ready"], 42)
            self.assertEqual(report["comparisons"]["matched"]["pairs"], 4)
            self.assertEqual(report["repost_controls"]["matched"]["pairs"], 8)
            for path in out.iterdir():
                self.assertEqual(
                    path.read_bytes(), (RESULTS / path.name).read_bytes(), path.name
                )

    def test_artist_blocks_and_denominators(self):
        artists = defaultdict(set)
        works = keyed(read(DATA / "work.csv"), "case_id")
        for r in works.values():
            artists[r["primary_artist"]].add(r["split"])
        self.assertTrue(all(len(s) == 1 for s in artists.values()))
        self.assertEqual(
            set(works), {r["case_id"] for r in read(RESULTS / "coverage.csv")}
        )
        totals = Counter()
        for r in read(DATA / "queries.csv"):
            self.assertEqual(
                int(r["hits"]),
                sum(
                    int(r[i])
                    for i in (
                        "identified",
                        "song only",
                        "duplicate",
                        "format",
                        "length",
                        "song",
                        "style",
                        "other format",
                        "exclude",
                    )
                ),
            )
            totals[r["query_round"]] += 1
        self.assertEqual(totals, {"video": 131, "targeted": 65, "specific": 78})

    def test_metrics_abstain(self):
        r = {"status": "returned", "deleted": "False", "views": "2000", "likes": "5"}
        self.assertEqual(metric(r), (2000, 5, 2.5))
        for changes in [
            {"likes": "0"},
            {"views": "0"},
            {"likes": "2001"},
            {"deleted": "True"},
            {"status": "missing"},
            {"likes": ""},
        ]:
            self.assertIsNone(metric({**r, **changes})[-1])
        self.assertIsNone(as_day("1 month ago"))
        self.assertIsNone(as_day(""))
        self.assertIsNone(metric({})[-1])

    def test_picking_ignores_views(self):
        rows = [r for r in read(RESULTS / "uploads.csv") if r["credit"] == "Frexs"]
        self.assertEqual(len(rows), 3)
        winner = min(rows, key=primary)["video"]
        self.assertEqual(winner, "6Tc5zSiIC1c")
        for i, r in enumerate(rows):
            r.update(views=10 ** (i + 2), likes=i)
        self.assertEqual(min(rows, key=primary)["video"], winner)

    def test_no_duplicate_comparisons(self):
        uploads = keyed(read(RESULTS / "uploads.csv"), "video")
        self.assertEqual(len(uploads), 376)
        self.assertTrue(all(x["source_take"] == "unverified" for x in uploads.values()))
        self.assertEqual(uploads["4TxzeEZ3Qqc"]["per_1k"], "")
        work = defaultdict(list)
        for x in uploads.values():
            if x["primary"] == "True":
                work[x["case_id"]].append(x["video"])
        expected = {
            tuple(sorted(p)) for ids in work.values() for p in combinations(ids, 2)
        }
        seen = set()
        for control in (False, True):
            for p in read(RESULTS / ("reposts.csv" if control else "pairs.csv")):
                a, b = uploads[p["a"]], uploads[p["b"]]
                self.assertEqual(a["case_id"], b["case_id"])
                k = tuple(sorted((p["a"], p["b"])))
                self.assertNotIn(k, seen)
                seen.add(k)
                self.assertEqual(a["group"] == b["group"], control)
                self.assertEqual(k in expected, not control)
                if p["matched"] == "True":
                    self.assertEqual(p["exclusions"], "")
                    self.assertTrue(a["per_1k"] and b["per_1k"])
                    self.assertTrue(
                        all(r["basis"] not in ["unresolved", "channel"] for r in (a, b))
                    )
                    self.assertLessEqual(int(p["gap_days"]), 30)
                    self.assertEqual(a["style"], b["style"])
                    if control:
                        self.assertNotEqual(a["channel"], b["channel"])
        self.assertTrue(expected <= seen)

    def test_equal_work_weight(self):
        def observation(work, order):
            return {"case_id": work, "ordering": order, "rate_fold": 1, "reach_fold": 1}

        score = summary(
            [observation("a", "reversal")] * 9
            + [observation("b", "same direction"), observation("c", None)]
        )
        self.assertEqual(score["song_mean_reversal"], 0.5)
        self.assertEqual(score["directional_works"], 2)

    def test_one_day_is_not_growth(self):
        with TemporaryDirectory() as d:
            out = Path(d) / "delta.csv"
            src = DATA / "snapshot.csv"
            delta(src, src, out)
            self.assertTrue(all(not r["net_likes_per_1k"] for r in read(out)))
            # Perturb only a temporary copy to test the interval logic.
            tmp = Path(d) / "trial.csv"
            f = read(src)
            for r in f:
                r["observed"] = (
                    datetime.fromisoformat(r["observed"]) + timedelta(days=28)
                ).isoformat()
                r["views"] = str(int(r["views"]) + 2000)
                r["likes"] = str(int(r["likes"]) + 6)
            save(tmp, f)
            delta(src, tmp, Path(d) / "result.csv")
            self.assertEqual(
                {
                    float(r["net_likes_per_1k"])
                    for r in read(Path(d) / "result.csv")
                    if r["net_likes_per_1k"]
                },
                {3.0},
            )
            with self.assertRaises(ValueError):
                keyed(f + f[:1], "video")

    def test_independent_audio_tables(self):
        med = json.loads((RESULTS / "med.json").read_text())
        self.assertEqual(len(read(DATA / "med-features.csv")), med["mixes"])
        self.assertEqual(med["results"]["identical"]["accuracy"], 0.5)
        self.assertNotIn("lufs_i", med["model_features"])
        self.assertEqual(med["fold_checks"], med["artist_groups"] * 3)
        self.assertEqual(
            sum(int(r["pair_decisions"]) for r in read(RESULTS / "med-song.csv")),
            med["non_tied_decisions"],
        )
        scores = read(RESULTS / "retrieval-scores.csv")
        self.assertEqual(set(Counter(v["query"] for v in scores).values()), {8})
        features = keyed(read(RESULTS / "editions.csv"), "edition")
        self.assertEqual(len(features), 23)
        self.assertTrue(
            all("views" not in v and "video" not in v for v in features.values())
        )
        for r in read(RESULTS / "retrieval.csv"):
            self.assertEqual(r["sha256"], features[r["edition"]]["sha256"])
            self.assertEqual(r["rank"] == "1", r["case_id"] == r["top_work"])


if __name__ == "__main__":
    unittest.main()
