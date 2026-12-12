"""Check a second, source-selected phrase when the first cross-recording cue is uncertain."""
import argparse
import csv
import json
from pathlib import Path
import subprocess

import soundfile as sf

from evaluate import HERE, audio_features, match_recording
from add_trials import add
from run_baseline import BARS, decode, pulse, produce
from render import write_json


def measure_later_trials(session, report, destination):
    by_case = {r["case_id"]:r for r in report}
    rows = []
    for trial in json.loads((session/"pilot.json").read_text()):
        if trial["kind"] != "Published drill vs harness" or trial["id"] != trial.get("case_id","")+"-late":
            continue
        if trial["case_id"] not in by_case:
            continue
        row = {**by_case[trial["case_id"]],"match_spread_lu":trial["spreadLU"]}
        stats = {}
        for track,role in (("source","original"),("left","candidate"),("right","reference")):
            asset = session/trial[track]
            meter = next(level for level in trial["levels"] if level["file"]==asset.name)
            audio,_ = sf.read(asset,dtype="float32")
            stats[role] = audio_features(audio,meter)
        for metric in stats["candidate"]:
            for role,measurements in stats.items():
                row[role+"_"+metric] = measurements[metric]
            row["delta_"+metric] = round(stats["candidate"][metric]-stats["reference"][metric],3)
        rows.append(row)
    if rows:
        with destination.open("w",newline="") as f:
            writer = csv.DictWriter(f,fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    for key in ("media","primary","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--separator-python",required=True)
    p.add_argument("--session",type=Path,help="Add newly proposed cues to an existing listening session")
    args=p.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    jobs,rows,report,trials=[],[],[],[]
    for r in csv.DictReader(args.corpus.open()):
        key=r["case_id"]
        primary=args.primary/key/"phrase-proposal.json"
        if not primary.exists() or json.loads(primary.read_text())["proposal"]["cue_status"]!="needs manual cue":
            continue
        path=args.media/(r["original_media_page"].split("/")[-1]+".mp3")
        info=json.loads(path.with_suffix(".json").read_text())
        # Select the later passage using the original recording only.
        start=min(.55*info["duration_s"],max(0,info["duration_s"]-34))
        bpm,phase=pulse(decode(path,start=start,length=32)[:,0])
        cue=start+phase+4*60/bpm
        length=BARS*240/bpm
        folder=args.out/key
        folder.mkdir(exist_ok=True)
        sf.write(folder/"source.wav",decode(path,rate=44100,channels=2,start=cue,length=length),44100,subtype="FLOAT")
        job={"id":key,"folder":str(folder.resolve()),"source_start_s":cue,"source_duration_s":length,
             "source_bpm_estimate":bpm,"file_sha256":info["sha256"]}
        jobs.append(job);rows.append(r)
        write_json(folder/"source.json",job)
    queue=args.out/"queue.json"
    write_json(queue,jobs)
    subprocess.run([args.separator_python,str(HERE/"separate.py"),str(queue)],check=True)
    for job,r in zip(jobs,rows):
        folder=Path(job["folder"])
        produce(job)
        ref=args.media/(r["drill_media_page"].split("/")[-1]+".mp3")
        m=match_recording(folder,ref,job["source_duration_s"])
        report.append({"case_id":job["id"],"song":r["song"],"source_start_s":round(job["source_start_s"],4),
                       "source_duration_s":round(job["source_duration_s"],4),**m})
        if m["cue_status"] == "proposed":
            candidate = folder/"baseline/mix.wav"
            trials.append({"id":job["id"]+"-late","case_id":job["id"],"song":r["song"],
                "artist":r["primary_artist"],"kind":"Published drill vs harness","label":"Later source phrase",
                "cue":f"Original at {job['source_start_s']:.1f} s. Follow the lyric and confirm the phrase.",
                "leftName":"Frozen harness","rightName":"Published drill mix",
                "original":{"file":str((folder/"source.wav").resolve()),"start_s":0,"duration_s":job["source_duration_s"]},
                "left":{"file":str(candidate.resolve()),"start_s":0,"duration_s":sf.info(candidate).duration},
                "right":{"file":str(ref.resolve()),"start_s":m["reference_start_s"],"duration_s":m["reference_duration_s"]}})
    if report:
        with (args.out/"second-pass.csv").open("w",newline="") as f:
            writer=csv.DictWriter(f,fieldnames=report[0]);writer.writeheader();writer.writerows(report)
    if trials:
        manifest = args.out/"listening.json"
        write_json(manifest,trials)
        if args.session:
            prior = args.session/"pilot.json"
            known = {t["id"] for t in json.loads(prior.read_text())} if prior.is_file() else set()
            additions = [t for t in trials if t["id"] not in known]
            if additions:
                pending = args.out/"new-listening.json"
                write_json(pending,additions)
                add(pending,args.session,args.corpus)
            measure_later_trials(args.session,report,args.out/"late-sections.csv")
    print(sum(r["cue_status"]=="proposed" for r in report),"additional cue proposals from",len(report),"later passages")


if __name__=="__main__":
    main()
