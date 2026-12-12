"""Check the frozen cue finder on known edits, repeated phrases and unrelated artists."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import resample_poly
import soundfile as sf

from support import catalogue, digest, write_rows
from evaluate import chroma, locate
from run_baseline import RATE as ANALYSIS_RATE


def excerpt(path):
    data,rate=sf.read(path,always_2d=True,dtype="float32")
    if rate!=44100:
        raise ValueError("Expected source excerpt at 44.1 kHz")
    return resample_poly(data.mean(axis=1),1,4).astype(np.float32)


def transform(x,speed,semitones):
    cmd=["ffmpeg","-v","error","-f","f32le","-ar",str(ANALYSIS_RATE),"-ac","1","-i","pipe:0",
         "-af",f"rubberband=tempo={speed}:pitch={2**(semitones/12):.9f}",
         "-f","f32le","-ar",str(ANALYSIS_RATE),"pipe:1"]
    return np.frombuffer(subprocess.check_output(cmd,input=x.tobytes()),dtype="<f4")


def test_case(arguments):
    i,case,other,run=arguments
    original=excerpt(run/case["case_id"]/"source.wav")
    distractor=excerpt(run/other["case_id"]/"source.wav")
    query=original[round(1.4*ANALYSIS_RATE):round(6.4*ANALYSIS_RATE)]
    speed=(.85,1.,1.2)[i%3]; pitch=(-2,0,2,1)[i%4]
    warped=transform(query,speed,pitch)
    filler=np.resize(distractor,len(warped))
    scaled=filler*(np.sqrt(np.mean(warped**2))/max(np.sqrt(np.mean(filler**2)),1e-8))
    inserted=(warped+.25*scaled).astype(np.float32)
    cut=round((2.25+(i%5)*.47)*ANALYSIS_RATE)
    prefix=distractor[:cut]; tail=distractor[cut:]
    positive=np.r_[prefix,inserted,tail]
    offsets=[len(prefix)/ANALYSIS_RATE]
    if i%4==0:
        offsets.append(len(positive)/ANALYSIS_RATE)
        positive=np.r_[positive,inserted,distractor[:ANALYSIS_RATE]]
    source_chroma=chroma(query)
    results=[]
    # Preserve duration and repeat structure for the wrong-artist control.
    negative=np.resize(distractor,len(positive))
    for present,target in ((True,positive),(False,negative)):
        found=locate(source_chroma,chroma(target),len(query)/ANALYSIS_RATE)
        distance=min(abs(found["reference_start_s"]-s) for s in offsets) if present else None
        proposed=found["cue_status"]=="proposed"
        accepted_at_correct_time=bool(proposed and present and distance<=.40)
        results.append({"case_id":case["case_id"],"split":case["split"],"wrong_artist_case":other["case_id"],
                "control":"inserted phrase" if present else "unrelated recording","occurrences":len(offsets) if present else 0,
                "known_starts_s":" | ".join(f"{s:.3f}" for s in offsets) if present else "",
                "known_pitch_st":pitch if present else "","nominal_duration_ratio":round(1/speed,4) if present else "",
                **found,"nearest_time_error_s":round(distance,3) if present else "",
                "localized_within_400_ms":int(accepted_at_correct_time) if present else "",
                "false_positive":int(proposed) if not present else ""})
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--run",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    cases=[c for c in catalogue() if (args.run/c["case_id"]/"source.wav").exists()]
    cases.sort(key=lambda c:digest("cue-check-v2/"+c["case_id"]))
    chosen=[c for s in ("development","holdout") for c in [x for x in cases if x["split"]==s][:12]]
    jobs=[]
    for i,c in enumerate(chosen):
        candidates=cases[i+1:]+cases[:i+1]
        other_artists=[x for x in candidates if x["primary_artist"]!=c["primary_artist"]]
        other=next((x for x in other_artists if x["source_genre"]==c["source_genre"]),other_artists[0])
        jobs.append((i,c,other,args.run))
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=[x for pair in pool.map(test_case,jobs) for x in pair]
    write_rows(args.out,results)


if __name__=="__main__":
    main()
