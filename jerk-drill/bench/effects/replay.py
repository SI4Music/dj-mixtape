"""Render the nine original-only development sessions before any reference analysis."""

import argparse
import csv
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import dynamics, fx, fx_score
from producer.source import load, save
from write_answer import write


def build(sessions, work, bank):
    ids = [r["case_id"] for r in csv.DictReader((ROOT / "results/songs.csv").open())]
    subset = {
        r["case_id"] for r in csv.DictReader((ROOT / "results/relative.csv").open())
    }
    for key in ("scores", "changes", "prints", "shapes", "shaped"):
        (work / key).mkdir(parents=True, exist_ok=True)
    for c in ids:
        session = work / "baselines" / c
        brief = sessions / c / "brief.json"
        src = work / "scores" / (c + ".json")
        new = work / "changes" / (c + ".json")
        fx_score.plan(brief, session, src, bank)
        fx.revise(brief, session, src, new, bank)
        fx.render(brief, session, new, work / "prints" / c, bank)
        print("Printed", c, flush=True)
        if c in subset:
            shape = work / "shapes" / (c + ".json")
            dynamics.write(brief, new, shape)
            fx.render(brief, session, shape, work / "shaped" / c, bank)
    c = "db-6bbc63b179"
    session = work / "baselines" / c
    brief = sessions / c / "brief.json"
    score = work / "authored.json"
    save(score, write(load(work / "changes" / (c + ".json")), load(brief)))
    fx.render(brief, session, score, work / "authored", bank, stems=True)
    fx.render(
        brief, session, score, work / "isolated", bank, mute=["phrase"], keep_rides=True
    )
    fx.render(brief, session, work / "scores" / (c + ".json"), work / "first", bank)
    fx_score.swap(score, bank, fx_score.STOCK, work / "synthetic.json")
    fx.render(brief, session, work / "synthetic.json", work / "synthetic")
    dynamics.write(brief, score, work / "shapes/authored.json")
    fx.render(
        brief,
        session,
        work / "shapes/authored.json",
        work / "shaped/authored",
        bank,
        stems=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("sessions", type=Path)
    p.add_argument("work", type=Path)
    a = p.parse_args()
    build(a.sessions, a.work, a.work / "generated")
