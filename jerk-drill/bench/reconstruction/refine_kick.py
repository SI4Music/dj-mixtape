"""Audition a score edit that increases the contrast between strong and weak kick hits."""
import argparse
import json
from pathlib import Path
import sys
import tempfile


def selected_rendition(folder):
    receipt = folder / "kick-contrast" / "selection.json"
    if receipt.is_file():
        choice = json.loads(receipt.read_text())
        baseline = json.loads((folder / "completed.json").read_text())
        if choice.get("selected") and choice["base_signature"] == baseline["signature"]:
            return receipt.parent
    return folder


def refine(work, item):
    from audition import prepare_listening
    from grade import grade
    from rebuild import rebuild
    from support import write_json

    base = work / item["case_id"]
    baseline = json.loads((base / "completed.json").read_text())
    dest = base / "kick-contrast"
    if dest.exists():
        receipt = json.loads((dest / "selection.json").read_text())
        if receipt["base_signature"] != baseline["signature"]:
            raise ValueError(f"Archived kick experiment belongs to an earlier base render: {base.name}")
        return receipt

    with tempfile.TemporaryDirectory(dir=base) as scratch:
        stage = Path(scratch) / "candidate"
        stage.mkdir()
        (stage / "target").symlink_to(base / "target", target_is_directory=True)
        score = json.loads((base / "score.json").read_text())
        for hit in score["drums"]["kick"]:
            hit[1] = round(min(1.45, hit[1] ** 2), 4)
        write_json(stage / "score.json", score)
        rebuild(base / "original/separated", score, stage / "render")
        result = grade(stage)
        original = json.loads((base / "scores.json").read_text())
        def measures(report):
            master = report["master_scores"]["reconstruction"]
            return {"mel_db": master["time_aligned_log_mel_mae_db"], "master_low_attack_f1": master["low_attack_f1_50ms"],
                    "isolated_drum_f1": report["drum_attacks"]["f1"]}
        before, after = measures(original), measures(result)
        # The master spectrum and both transient checks must all move toward the target.
        selected = (None not in [*before.values(), *after.values()]
                    and after["mel_db"] < before["mel_db"]
                    and after["master_low_attack_f1"] >= before["master_low_attack_f1"]
                    and after["isolated_drum_f1"] > before["isolated_drum_f1"])
        receipt = {"case_id": item["case_id"], "song": item["song"], "change": "square kick velocity",
                   "base_signature": baseline["signature"], "before": before, "after": after, "selected": selected}
        if selected:
            old_listening = json.loads((base / "listening.json").read_text())
            cue = {"reference_start_s": old_listening["cue_s"]}
            write_json(stage / "listening.json", prepare_listening(stage, item, cue))
        write_json(stage / "selection.json", receipt)
        stage.rename(dest)
    return receipt


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    parser.add_argument("--case", action="append", required=True)
    args = parser.parse_args()
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent_eval"))
    from support import write_rows
    items = {r["case_id"]: r for r in json.loads((args.work / "manifest.json").read_text())}
    for key in args.case:
        result = refine(args.work, items[key])
        print(key, result["selected"], result["before"], result["after"], flush=True)
    rows = []
    for path in sorted(args.work.glob("*/kick-contrast/selection.json")):
        r = json.loads(path.read_text())
        row = {k: r[k] for k in ("case_id", "song", "change", "selected")}
        row.update({phase + "_" + k: v for phase in ("before", "after") for k, v in r[phase].items()})
        rows.append(row)
    write_rows(args.results / "kick-refinement.csv", rows)


if __name__ == "__main__":
    main()
