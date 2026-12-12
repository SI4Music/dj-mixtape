"""Create anonymous mix briefs, apply a planner's decisions and verify the real masters."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

from support import BENCH, PROTOCOL, audio, catalogue, digest, rows, write_json, write_rows
from kick_experiment import revise as propose_kicks
from render import GROOVES, RATE, measure, render


def band_power(x, low=1000, high=4000):
    band = sosfilt(butter(3,(low,high),fs=RATE,btype="bandpass",output="sos"),x,axis=0)
    return np.mean(band**2,axis=1)


def power_db(power):
    return 10*np.log10(np.maximum(power,1e-14))


def average(power, start, end):
    a,b = max(0,round(start*RATE)),min(len(power),round(end*RATE))
    return float(np.mean(power[a:b])) if b>a else 0.


def unique_windows(options, quantity, separation):
    selected=[]
    for item in sorted(options,key=lambda x:-x["strength"]):
        if all(abs(item["time_s"]-s["time_s"])>=separation for s in selected):
            selected.append(item)
        if len(selected)==quantity:
            break
    return sorted(selected,key=lambda x:x["time_s"])


def inspect(project):
    folder=project/"baseline"
    plan=json.loads((project/"baseline-input.json").read_text())
    paths=folder/"stems"
    v=audio(paths/"vocal.wav"); music=audio(paths/"music.wav")
    voice=band_power(v); bed=band_power(audio(folder/"premaster.wav")-v)
    music_power=band_power(music)
    bass_power=band_power(audio(paths/"bass.wav"),35,130)
    duration=len(v)/RATE
    starts=np.arange(.10,duration-.4,.06)
    lead=np.array([average(voice,t,t+.12) for t in starts])
    backing=np.array([average(bed,t,t+.12) for t in starts])
    active=power_db(lead)>=np.percentile(power_db(lead),90)-15
    margins=power_db(lead)-power_db(backing)
    p10,median=np.percentile(margins[active],[10,50])
    bed_options=[]
    for i,t in enumerate(starts):
        share=average(music_power,t,t+.12)/max(backing[i],1e-12)
        if active[i] and margins[i]<min(5.,median-4) and share>.40:
            bed_options.append({"time_s":round(float(t),3),"margin_db":round(float(margins[i]),2),
                "strength":round(float((median-margins[i])*min(share,1)),2)})
    bed_options=unique_windows(bed_options,2,.65)
    candidates=propose_kicks(copy.deepcopy(plan),paths/"vocal.wav")
    kicks=sorted(sorted(candidates,key=lambda x:x["voice_change_at_kick_db"])[:3],key=lambda x:x["bar"])
    patterns=json.loads(GROOVES.read_text())
    section=plan["sections"][0]; order=section["patterns"]
    beat_s=60/plan["bpm"]
    tails=[]
    for bar in range(section["bars"]):
        for idx,note in enumerate(patterns[order[bar%len(order)]]["bass"]):
            beat,length=note[:2]
            if length<.65:
                continue
            t=(bar*4+beat+length-.25)*beat_s
            before=average(voice,t-.13,t-.03); after=average(voice,t,t+.10)
            rise=float(power_db(after)-power_db(before))
            if rise<4 or after<np.percentile(lead,60) or average(bass_power,t,t+.08)<.25*np.mean(bass_power):
                continue
            tails.append({"bar":bar+1,"note_index":idx,"new_length_beats":round(length-.25,4),
                          "time_s":round(t,3),"strength":round(rise,2)})
    tails=unique_windows(tails,2,.8)
    return {"duration_s":round(duration,4),"vocal_margin_p10_db":round(float(p10),2),
            "vocal_margin_median_db":round(float(median),2),
            "kick":kicks,"bed":bed_options,"bass_short":tails}


def prepare(base, later, work):
    cases=catalogue()
    known={c["case_id"]:c for c in cases}
    pairs={r["case_id"]:"first" for r in rows(BENCH/"results/runs.csv") if r["cue_status"]=="proposed"}
    pairs.update({r["case_id"]:"later" for r in rows(BENCH/"results/second-pass.csv") if r["cue_status"]=="proposed"})
    roster=dict(pairs)
    artists={known[k]["primary_artist"] for k in pairs}
    for split,n in (("development",3),("holdout",4)):
        pool=sorted((c for c in cases if c["split"]==split and (base/c["case_id"]/"baseline/mix.wav").exists()),
                    key=lambda c:digest("anonymous-controls-v2/"+c["case_id"]))
        added=0
        for c in pool:
            if c["primary_artist"] not in artists:
                roster[c["case_id"]]="control"
                artists.add(c["primary_artist"]); added+=1
            if added==n:
                break
    cards,registry=[],[]
    for k,phase in roster.items():
        token="P"+digest("listening-card-v2/"+k)[:6].upper()
        project=((later if phase=="later" else base)/k).resolve()
        detail=inspect(project)
        cards.append({"card":token,**detail})
        registry.append({"card":token,"case_id":k,"phase":phase,"project":str(project)})
    work.mkdir(parents=True,exist_ok=True)
    write_json(work/"cards.json",sorted(cards,key=lambda r:r["card"]))
    write_json(work/"registry.json",registry)


def revise_plan(plan,card,action):
    options=card.get(action,[])
    if not options:
        raise ValueError(f"No {action} opportunity on {card['card']}")
    if action=="bed":
        plan["gain_rides"]=[{"track":"music","start_s":max(0,w["time_s"]-.045),"end_s":w["time_s"]+.225,
                             "gain_db":-1.8,"ramp_ms":40} for w in options]
        return
    section=plan["sections"][0]; order=section["patterns"]
    stock=json.loads(GROOVES.read_text())
    expanded=[copy.deepcopy(stock[order[b%len(order)]]) for b in range(section["bars"])]
    for edit in options:
        pat=expanded[edit["bar"]-1]
        if action=="kick":
            hit=next(v for v in pat["kick"] if v[0]==edit["original_beat_in_bar"])
            hit[0]=edit["revision_beat_in_bar"]
        elif action=="bass_short":
            pat["bass"][edit["note_index"]][1]=edit["new_length_beats"]
        else:
            raise ValueError(action)
    keys=[f"agent-bar-{b+1}" for b in range(len(expanded))]
    plan["patterns"]=dict(zip(keys,expanded)); section["patterns"]=keys


def execute(work,decision_file,results):
    cards={c["card"]:c for c in json.loads((work/"cards.json").read_text())}
    selections=json.loads(decision_file.read_text())
    decisions={c["card"]:c for c in selections}
    if set(decisions)!=set(cards) or len(decisions)!=len(selections):
        raise ValueError("Expected exactly one decision on every presented card")
    records=[]
    lock={"protocol":hashlib.sha256((Path(__file__).with_name("protocol.json")).read_bytes()).hexdigest(),
          "cards":hashlib.sha256((work/"cards.json").read_bytes()).hexdigest(),
          "decisions":hashlib.sha256(decision_file.read_bytes()).hexdigest(),
          "executor":hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}
    prior=work/"decision-lock.json"
    if prior.is_file() and json.loads(prior.read_text())!=lock:
        raise ValueError("Use a fresh run directory for changed decisions or tools")
    write_json(prior,lock)
    for item in json.loads((work/"registry.json").read_text()):
        token=item["card"]; card=cards[token]; decision=decisions[token]
        action=decision["action"]; project=Path(item["project"]); before=project/"baseline"
        if action not in PROTOCOL["creative"]["choice"] or not decision["reason"].strip():
            raise ValueError(f"Invalid decision on {token}")
        dest=work/token; dest.mkdir(exist_ok=True)
        selected=before; stop="kept baseline"; proposed=before
        if action!="keep":
            plan=json.loads((project/"baseline-input.json").read_text())
            revise_plan(plan,card,action)
            write_json(dest/"edit.json",plan)
            proposed=dest/"proposal"
            if not (proposed/"audit.json").exists():
                render(dest/"edit.json",proposed)
        a=audio(before/"stems/vocal.wav"); b=audio(proposed/"stems/vocal.wav")
        after=audio(proposed/"mix.wav")
        scalar=float(np.sum(a.astype(np.float64)*b)/max(np.sum(a.astype(np.float64)**2),1e-15))
        voice_error=float(np.max(np.abs(b-scalar*a)))
        measurements=measure(proposed/"mix.wav")
        accepted=(after.shape==a.shape and .01<scalar<100 and voice_error<2e-6
                  and measurements["true_peak_dbtp"] is not None and measurements["true_peak_dbtp"]<=-1.2)
        if action!="keep":
            selected=proposed if accepted else before
            stop="committed" if accepted else "reverted"
        wav=selected/"mix.wav"
        write_json(dest/"output.json",{"directory":str(selected),"sha256":hashlib.sha256(wav.read_bytes()).hexdigest()})
        records.append({"card":token,"case_id":item["case_id"],"phase":item["phase"],"action":action,
                "reason":decision["reason"],"stop":stop,"edits":len(card.get(action,[])),
                "vocal_peak_residual":voice_error,"vocal_scalar":round(scalar,6),
                "proposal_true_peak_dbtp":measurements["true_peak_dbtp"],"output_sha256":hashlib.sha256(wav.read_bytes()).hexdigest()})
    write_rows(results/"creative-actions.csv",records)
    write_json(results/"creative-decision-lock.json",lock)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    commands=p.add_subparsers(dest="command",required=True)
    generate=commands.add_parser("prepare")
    for key in ("run","later","work"):
        generate.add_argument("--"+key,type=Path,required=True)
    apply=commands.add_parser("execute")
    for key in ("work","decisions","results"):
        apply.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    if a.command=="prepare":
        prepare(a.run,a.later,a.work)
    else:
        execute(a.work,a.decisions,a.results)
