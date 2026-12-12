"""Choose a high-line articulation on 18 notes and check it on the other 18 notes."""
import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort

from high_register import CROP, HIGH_MIDI, LOW_MIDI, compare
from note_salience import MODEL_SHA, RATE, salience

ORDER = ["score", "short", "fundamental", "combined"]
RULE = {
    "register_midi": [LOW_MIDI, HIGH_MIDI], "salience_threshold": 0.4,
    "pitch_class_floor": "At least half the baseline count of correct scouting pitch classes.",
    "selection": "Prefer candidates that strictly improve exact top-note count and strictly reduce surplus frames relative to Score. Within this set, or among all eligible candidates if it is empty, maximize exact multipitch-bin F1, then top-note count, then fewer surplus frames. Ordered tie break: score, short, fundamental, combined.",
    "holdout": "Choose using the first 18 notes. Freeze the chosen candidate before opening audio from the last 18. Each window spans one note onset to the next, including its trailing rest. The final window ends at the last specified note stop.",
    "context": "For each phase, decode only the admitted time interval into a 25 s buffer starting at 99 s. Other times contain zero. Match each edition's mono RMS to the reference over the same phase only."}


def phase_mono(path, start, stop):
    first, last = round(start*RATE), round(stop*RATE)
    filt = f"pan=mono|c0=0.5*c0+0.5*c1,aresample={RATE},atrim=start_sample={first}:end_sample={last}"
    audio = subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map","0:a:0","-af",filt,"-f","f32le","pipe:1"])
    samples = np.frombuffer(audio,np.float32)
    if len(samples) != last-first:
        raise ValueError("Cut has the wrong sample count")
    return samples


def phase(session, labels, paths, start, stop):
    raw = {key:phase_mono(paths[key],start,stop) for key in labels}
    rms = {key:float(np.sqrt(np.mean(x.astype(float)**2))) for key,x in raw.items()}
    if min(rms.values()) <= 1e-7:
        raise ValueError("An analysis cut is near-silent")
    maps = {}
    receipt = {}
    for key, x in raw.items():
        gain = rms["release"]/rms[key]
        signal = np.zeros(round((CROP[1]-CROP[0])*RATE),np.float32)
        left = round(start*RATE)-round(CROP[0]*RATE)
        signal[left:left+len(x)] = x * gain
        times, notes = salience(session,signal)
        times += CROP[0]
        admitted = (times>=start)&(times<stop)
        maps[key] = notes[admitted,LOW_MIDI-21:HIGH_MIDI-21+1]
        receipt[key] = {"decoded_mono_phase_sha256":hashlib.sha256(x.tobytes()).hexdigest(),
                        "phase_gain_db":round(float(20*np.log10(gain)),4)}
    return {"start_s":start,"end_s":stop,"decoded_inputs":receipt,
            "scores":{k:compare(maps["release"],v) for k,v in maps.items()}}


def select(scores):
    obs = {key:scores[key]["thresholds"]["0.40"] for key in ORDER}
    base=obs["score"]
    eligible=[k for k,r in obs.items() if r["same_top_pitch_class_frames"]*2>=base["same_top_pitch_class_frames"]]
    better=[k for k in eligible if obs[k]["same_top_note_frames"]>base["same_top_note_frames"] and
            obs[k]["candidate_active_with_reference_below_threshold"]<base["candidate_active_with_reference_below_threshold"]]
    def rank(key):
        x=obs[key]
        return (x["multipitch_bin_f1"],x["same_top_note_frames"],-x["candidate_active_with_reference_below_threshold"],-ORDER.index(key))
    return max(better or eligible,key=rank), eligible, better


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("phase",choices=["scout","holdout"])
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--arrangement",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    for label in ["release"]+ORDER:
        p.add_argument("--"+label,type=Path,required=True)
    a=p.parse_args()
    if hashlib.sha256(a.model.read_bytes()).hexdigest()!=MODEL_SHA:
        raise ValueError("Wrong Basic Pitch checkpoint")
    a.out.mkdir(parents=True,exist_ok=True)
    spans = json.loads(a.arrangement.read_text())["transcribed_line"]
    if len(spans)!=36: raise ValueError("Expected the fixed 36-note score")
    left,cut,right=spans[0]["at"],spans[18]["at"],spans[-1]["stop"]
    paths={label:getattr(a,label) for label in ["release"]+ORDER}
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    session=ort.InferenceSession(str(a.model),sess_options=opts,providers=["CPUExecutionProvider"])
    scout=a.out/"articulation-scout.json"
    common={"model_sha256":MODEL_SHA,"protocol":RULE,"score_sha256":hashlib.sha256(a.arrangement.read_bytes()).hexdigest()}
    if a.phase=="scout":
        result=phase(session,["release"]+ORDER,paths,left,cut)
        selected,eligible,better=select(result["scores"])
        report={**common,"choice":selected,"eligible":eligible,"strict_improvements":better,"scout":result}
        scout.write_text(json.dumps(report,indent=2)+"\n")
        print("SCOUT",selected,flush=True)
    else:
        frozen=json.loads(scout.read_text())
        if common["score_sha256"]!=frozen["score_sha256"] or common["protocol"]!=frozen["protocol"]:
            raise ValueError("Holdout must use the scout protocol and score")
        selected=frozen["choice"]
        labels=list(dict.fromkeys(["release","score",selected]))
        result=phase(session,labels,paths,cut,right)
        report={**common,"choice":selected,"scout_sha256":hashlib.sha256(scout.read_bytes()).hexdigest(),"holdout":result}
        (a.out/"articulation-holdout.json").write_text(json.dumps(report,indent=2)+"\n")
        print("HOLDOUT",selected,flush=True)


if __name__=="__main__":
    main()
