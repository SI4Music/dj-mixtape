"""Check signed artifacts, keep the two baselines, and summarize real runs."""

import argparse
import csv
import sys
import shutil
from pathlib import Path
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.source import load, digest, read

HERE = Path(__file__).resolve().parent
CASES = {
    r["case_id"]: r
    for r in csv.DictReader(
        (HERE.parent / "reconstruction/results/coverage.csv").open()
    )
}


def table(path, rows):
    with path.open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def creative(work, out):
    songs = []
    searches = []
    for session in sorted((work / "sessions").glob("db-*")):
        key = session.name
        dest = session / "new"
        case = CASES[key]
        plan = load(session / "brief.json")
        r = load(dest / "receipt.json")
        rec = load(work / "originals" / key / "receipt.json")
        assert digest(session / "brief.json") == r["brief_sha256"]
        assert rec["files"] == plan["stems"]
        trials = list(csv.DictReader((dest / "search.csv").open()))
        assert len(trials) == r["trials"] == 72
        assert len({v["signature"] for v in trials}) == r["unique"]
        searches.extend(dict(case_id=key, **row) for row in trials)

        def describe(k):
            route = r["routes"][k]
            return "/".join([route["pocket"], route["bass"], str(route["kit"])])

        first, other, before, edit = [
            r["routes"][k] for k in ("first", "other", "prior", "edit")
        ]
        assert (
            first["kit"] == other["kit"]
            and first["pocket"] != other["pocket"]
            and first["bass"] != other["bass"]
        )
        audio = dest / "edit.flac"
        assert digest(audio) == edit["master"]["sha256"]
        x = read(audio)
        assert len(x) == plan["frames"] == rec["frames"]
        assert edit["master"]["true_peak_dbtp"] <= -1
        del x
        a, b = read(dest / "prior-hook.wav"), read(dest / "edit-hook.wav")
        ratio = (a * b).sum(dtype=float) / (a * a).sum(dtype=float)
        residual = float(np.linalg.norm(b - a * ratio) / np.linalg.norm(b))
        assert residual > 0.05
        notes = load(dest / "answer.json")
        cue = plan["bars"][plan["hook"]]
        vocal = notes["instrument"]
        full = edit["master"]
        beats = work / "grids" / (key + "-beats.csv")
        assert digest(beats) == plan["clock"]["sha256"]
        (out / "grids").mkdir(exist_ok=True)
        shutil.copyfile(beats, out / "grids" / beats.name)
        songs.append(
            dict(
                case_id=key,
                genre=case["source_genre"],
                archive_split=case["split"],
                scope="additional source"
                if case["status"] != "paired audio"
                else "exploratory",
                source_matches_archive=rec["input_sha256"] == case["original_sha256"]
                if case["original_sha256"]
                else "unpinned",
                frames=full["frames"],
                bars=len(plan["bars"]),
                bar_s=plan["clock"]["median_bar_s"],
                downbeat_phase_agreement=plan["clock"]["phase_agreement"],
                review=" | ".join(plan["clock"]["flags"]),
                unresolved_bars=sum(b["root"] is None for b in plan["bars"]),
                hook_s=cue["start"],
                unique=r["unique"],
                prior=describe("prior"),
                first=describe("first"),
                other=describe("other"),
                gain_null_residual=round(residual, 5),
                pitched_replies=sum(e["lane"] != "swell" for e in notes["events"]),
                vowel_hz=vocal.get("frequency_hz", ""),
                changes=len(load(dest / "changes.json")),
                before_upper_drums_db=before["stats"]["snare_mask"],
                after_upper_drums_db=edit["stats"]["snare_mask"],
                lufs=full["lufs_i"],
                dbtp=full["true_peak_dbtp"],
                source_sha256=rec["input_sha256"],
                grid_sha256=plan["clock"]["sha256"],
                master_sha256=full["sha256"],
            )
        )
    table(out / "creative.csv", songs)
    table(out / "search.csv", searches)


def isolated(release, skip, balance, out):
    sys.path.insert(0, str(HERE.parent / "reconstruction"))
    from grade import pitch_track, pitch_scores

    rows = []
    for role in ("vocals", "bass"):
        ref = pitch_track(read(release / (role + ".wav")), role == "vocals")
        for name, folder in [("skip", skip), ("balance", balance)]:
            est = pitch_track(read(folder / (role + ".wav")), role == "vocals")
            for section, (l, r) in {
                "full": (0, 201.55),
                "hook": (19.63, 37.09),
                "return": (109.09, 126.54),
                "last": (176.74, 194.18),
            }.items():
                sl = slice(round(l / 0.04), round(r / 0.04))
                stats = pitch_scores(est[sl], ref[sl])
                if stats:
                    rows.append(dict(take=name, role=role, section=section, **stats))
    table(out / "pitch.csv", rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work", type=Path)
    p.add_argument("--release", type=Path)
    p.add_argument("--skip", type=Path)
    p.add_argument("--balance", type=Path)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    a.out.mkdir(exist_ok=True, parents=True)
    if a.work:
        creative(a.work, a.out)
    if a.balance:
        isolated(a.release, a.skip, a.balance, a.out)
