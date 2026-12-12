"""Test one 808 level change selected on development passages, then check held-out passages."""
import argparse
import csv
import json
from pathlib import Path
import statistics

import soundfile as sf

from evaluate import HERE, RATE, audio_features, measure
from add_trials import add
from render import DEFAULT_GAINS, render, write_json


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("run","session","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    args=p.parse_args()
    with (args.session/"runs.csv").open() as file:
        eligible=[r for r in csv.DictReader(file) if r.get("delta_low_energy_pct")]
    dev=[float(r["delta_low_energy_pct"]) for r in eligible if r["split"]=="development"]
    if not dev:
        p.error("No paired development passages are available")
    median=statistics.median(dev)
    change=2.0 if median<0 else -2.0 if median>0 else 0.0
    args.out.mkdir(parents=True,exist_ok=True)
    write_json(args.out/"decision.json",{"development_cases":[r["case_id"] for r in eligible if r["split"]=="development"],
               "development_median_candidate_minus_reference_pp":median,"bass_gain_change_db":change,
               "decision_rule":"Move the 808 fader by 2 dB in the direction of the development median deficit. Keep the groove and vocal fixed."})
    with args.corpus.open() as f: catalog={r["case_id"]:r for r in csv.DictReader(f)}
    report, listening = [], []
    for r in sorted(eligible, key=lambda x:x["split"]!="development"):
        key=r["case_id"]; work=args.run/key; project=args.out/key
        project.mkdir(exist_ok=True)
        plan=json.loads((work/"baseline-input.json").read_text())
        gains=plan.setdefault("beat_gains_db",{})
        gains["bass"]=gains.get("bass",DEFAULT_GAINS["bass"])+change
        plan_path=project/"plan.json"
        write_json(plan_path,plan)
        out=project/"revision"
        if not out.exists():
            render(plan_path,out)
        audio=sf.read(out/"mix.wav",dtype="float32")[0]
        features=audio_features(audio,measure(out/"mix.wav"))
        signed=features["low_energy_pct"]-float(r["reference_low_energy_pct"])
        before=float(r["delta_low_energy_pct"])
        report.append({"case_id":key,"song":r["song"],"split":r["split"],"gain_change_db":change,
                       "baseline_error_pp":before,"revision_error_pp":round(signed,3),
                       "change_in_absolute_error_pp":round(abs(signed)-abs(before),3)})
        duration=len(audio)/RATE;source_len=float(r["source_duration_s"])
        listening.append({"id":key+"-bass","case_id":key,"song":r["song"],"artist":catalog[key]["primary_artist"],
            "kind":"808 gain experiment","label":"808 balance, two harness versions",
            "cue":"Follow the 808 release under the same word. Listen again for any consonant that becomes harder to follow.",
            "leftName":"Frozen harness","rightName":f"808 {change:+g} dB",
            "original":{"file":str((work/"source.wav").resolve()),"start_s":0,"duration_s":source_len},
            "left":{"file":str((work/"baseline/mix.wav").resolve()),"start_s":0,"duration_s":duration},
            "right":{"file":str((out/"mix.wav").resolve()),"start_s":0,"duration_s":duration}})
    with (args.out/"bass-experiment.csv").open("w",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=report[0]);writer.writeheader();writer.writerows(report)
    existing=args.session/"pilot.json"
    ids={x["id"] for x in json.loads(existing.read_text())} if existing.exists() else set()
    manifest=args.out/"listening.json"
    write_json(manifest,[trial for trial in listening if trial["id"] not in ids])
    add(manifest,args.session,args.corpus)
    print("808 experiment",change,"dB on",len(report),"cases")


if __name__=="__main__":
    main()
