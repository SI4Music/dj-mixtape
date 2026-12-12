"""Test how a source-selected tempo affects stretch and published phrase-duration error."""
import argparse
import csv
import json
from pathlib import Path

from run_baseline import produce


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for name in ("run","session","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--later",type=Path,help="Include second_pass.py outputs")
    args = p.parse_args()
    panels = [(args.session/"runs.csv",args.run)]
    if args.later:
        panels.append((args.later/"late-sections.csv",args.later))
    results = []
    for table,parent in panels:
        with table.open() as f:
            cases = [r for r in csv.DictReader(f) if r.get("cue_status")=="proposed"]
        for row in cases:
            key = row["case_id"]
            folder = parent/key
            job = json.loads((folder/"source.json").read_text())
            job["folder"] = str(folder)
            baseline = json.loads((folder/"baseline/audit.json").read_text())
            alternative = produce(job,adaptive=True)
            ref = float(row["reference_duration_s"])
            before = abs(baseline["duration_s"]-ref)
            after = abs(alternative["duration_s"]-ref)
            results.append({"case_id":key,"song":row["song"],"baseline_bpm":baseline["bpm"],
                "source_guided_bpm":alternative["bpm"],"baseline_stretch":round(baseline["clips"][0]["tempo_ratio"],4),
                "source_guided_stretch":round(alternative["clips"][0]["tempo_ratio"],4),
                "reference_phrase_s":ref,"baseline_abs_duration_error_s":round(before,3),
                "source_guided_abs_duration_error_s":round(after,3),"change_abs_duration_error_s":round(after-before,3)})
    if results:
        with args.out.open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=results[0])
            writer.writeheader()
            writer.writerows(results)


if __name__ == "__main__":
    main()
