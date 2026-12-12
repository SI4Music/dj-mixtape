"""Estimate candidate/reference vocal-to-bed balance on corresponding, frozen excerpts."""
import argparse
import csv
import json
from pathlib import Path
import subprocess

import soundfile as sf

from evaluate import HERE, RATE, decode, match_recording
from review_mix import lead_bed_overlap
from render import write_json


def evaluate(corpus, media, run, out, interpreter):
    out.mkdir(parents=True, exist_ok=True)
    jobs, comparisons = [], []
    with corpus.open() as f:
        cases = list(csv.DictReader(f))
    for r in cases:
        key = r["case_id"]
        folder = run/key
        target = media/(r["drill_media_page"].split("/")[-1]+".mp3")
        candidate = folder/"baseline/mix.wav"
        if not r["drill_media_page"] or not target.exists() or not candidate.exists():
            continue
        origin = json.loads((folder/"source.json").read_text())
        match = match_recording(folder,target,origin["source_duration_s"])
        if match["cue_status"] != "proposed":
            continue
        comparisons.append((key,r["song"]))
        for role, path, cue, length in (("candidate",candidate,0,None),
                 ("reference",target,match["reference_start_s"],match["reference_duration_s"])):
            name = key+"-"+role
            dest = out/name
            dest.mkdir(exist_ok=True)
            data = decode(path, rate=44100, channels=2, start=cue,length=length)
            sf.write(dest/"source.wav", data, 44100, subtype="FLOAT")
            jobs.append({"id":name,"folder":str(dest)})
    queue=out/"queue.json"
    write_json(queue,jobs)
    subprocess.run([interpreter,str(HERE/"separate.py"),str(queue),"--threads","2"],check=True)
    scores = []
    for key,song in comparisons:
        row={"case_id":key,"song":song}
        estimates={}
        for role in ("candidate","reference"):
            folder=out/(key+"-"+role)
            if not (folder/"separated/vocals.wav").exists():
                continue
            voice=decode(folder/"separated/vocals.wav", rate=RATE, channels=2)
            mix=decode(folder/"source.wav", rate=RATE, channels=2)
            n=min(len(voice),len(mix))
            stats=lead_bed_overlap(voice[:n],mix[:n]-voice[:n],0)
            if stats:
                estimates[role]=stats
                row[role+"_p10_db"]=stats["p10_db"]
                row[role+"_median_db"]=stats["median_db"]
                row[role+"_active_frames"]=stats["active_overlap_frames"]
        if len(estimates)==2:
            row["delta_p10_db"]=round(row["candidate_p10_db"]-row["reference_p10_db"],3)
            row["delta_median_db"]=round(row["candidate_median_db"]-row["reference_median_db"],3)
        scores.append(row)
    if scores:
        fields=list(dict.fromkeys(k for row in scores for k in row))
        with (out/"vocal.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(scores)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    for key in ("media","run","out"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--separator-python",required=True)
    a=p.parse_args()
    evaluate(a.corpus,a.media,a.run,a.out,a.separator_python)
