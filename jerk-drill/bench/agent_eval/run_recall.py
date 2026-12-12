"""Inject concealed faults, execute the agent, and independently grade rendered audio."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict
import hashlib
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.signal import butter, sosfiltfilt
import soundfile as sf

from support import HERE, PROTOCOL, audio, catalogue, digest, write_json, write_rows
from recall_agent import Controls, RULES, decide, residual_db, shift

RATE = 48000


def damage(clean, kind, rng):
    amount = float(rng.choice([4.5,5.5,6.5,7.5,8.5]))
    voice = {"voice quiet":-amount,"voice loud":amount,"two faders":-amount}.get(kind,0.)
    bass = {"bass quiet":-amount,"bass loud":amount,"two faders":float(rng.choice([5.,7.,8.]))}.get(kind,0.)
    timing = int(rng.choice([-35,-25,20,30])) if kind=="kick displaced" else 0
    parts = {**clean,"vocal":clean["vocal"]*10**(voice/20),"bass":clean["bass"]*10**(bass/20),
             "kick":shift(clean["kick"],round(timing*RATE/1000))}
    if kind=="unsupported vocal filtering":
        cutoff = float(rng.choice([650,850,1050]))
        parts["vocal"] = sosfiltfilt(butter(5,cutoff,fs=RATE,output="sos"),parts["vocal"],axis=0).astype(np.float32)
    return parts,Controls(voice,bass,timing)


def make_guide(target, rep, rng):
    guide=target*float(10**(rng.uniform(-9,3)/20))
    if rep==1:
        mono=guide.mean(axis=1)
        mono=sosfiltfilt(butter(6,4000,fs=RATE,output="sos"),mono)
        noise=rng.normal(0,np.sqrt(np.mean(mono**2))*10**(-40/20),size=len(mono))
        guide=np.column_stack([mono+noise,mono+noise])
    return guide.astype(np.float32)


def render(parts, controls):
    return (parts["vocal"]*10**(controls.vocal_db/20)+parts["bass"]*10**(controls.bass_db/20)+
            shift(parts["kick"],round(controls.kick_ms*RATE/1000))+parts["rest"]).astype(np.float32)


def grade(mixed, target, applied, hidden):
    level=max(abs(applied.vocal_db+hidden.vocal_db),abs(applied.bass_db+hidden.bass_db))
    timing=abs(applied.kick_ms+hidden.kick_ms)
    error=residual_db(mixed,target)
    passed = level<=RULES["fader_tolerance_db"] and timing<=RULES["kick_tolerance_ms"] and error<=RULES["maximum_final_stereo_residual_db"]
    return passed,round(error,3),round(level,3),timing


def run_song(job):
    case,rank,base,work = job
    k=case["case_id"]
    src=base/k/"baseline/stems"
    parts={r:audio(src/(r+".wav")) for r in ("vocal","bass","kick")}
    parts["rest"]=audio(src/"music.wav")+audio(src/"hats.wav")+audio(src/"snare.wav")
    target=render(parts,Controls())
    reports=[]
    for rep in range(RULES["replicates_per_song"]):
        ep=f"{k}-{rep+1}"
        kind=RULES["conditions"][(rank+rep*RULES["replicate_offset"])%len(RULES["conditions"])]
        rng=np.random.default_rng(int(digest(str(PROTOCOL["seed"])+"/"+ep)[:16],16))
        damaged,hidden=damage(parts,kind,rng)
        guide=make_guide(target,rep,rng)
        started=perf_counter()
        history,trace,status=decide(damaged,guide)
        elapsed=perf_counter()-started
        final=history[-1]
        dest=work/ep
        dest.mkdir(parents=True,exist_ok=True)
        wav=dest/"result.wav"
        sf.write(wav,render(damaged,final),RATE,subtype="FLOAT")
        final_audio=audio(wav)
        okay,error,lvl,ms=grade(final_audio,target,final,hidden)
        unedited,base_error,_,_=grade(render(damaged,Controls()),target,Controls(),hidden)
        once=history[min(1,len(history)-1)]
        first,_,_,_=grade(render(damaged,once),target,once,hidden)
        oracle=Controls(-hidden.vocal_db,-hidden.bass_db,-hidden.kick_ms)
        ceiling,_,_,_=grade(render(damaged,oracle),target,oracle,hidden)
        supported=kind!="unsupported vocal filtering"
        file_hash=hashlib.sha256(wav.read_bytes()).hexdigest()
        write_json(dest/"trace.json",{"episode":ep,"agent":"bounded console recall","observations_and_actions":trace,
                   "stop":status,"wall_s":round(elapsed,5),"output_sha256":file_hash})
        reports.append({"episode":ep,"case_id":k,"artist":case["primary_artist"],"split":case["split"],
            "guide":rep+1,"condition":kind,"supported":int(supported),"damage_vocal_db":hidden.vocal_db,
            "damage_bass_db":hidden.bass_db,"damage_kick_ms":hidden.kick_ms,"applied_vocal_db":round(final.vocal_db,3),
            "applied_bass_db":round(final.bass_db,3),"applied_kick_ms":final.kick_ms,"commits":len(history)-1,
            "diagnostic_calls":sum(t["tool"]=="inspect_console" for t in trace),"stop":status,
            "initial_residual_db":base_error,"final_residual_db":error,"max_fader_error_db":lvl,
            "kick_error_ms":ms,"no_edit_pass":int(unedited) if supported else "",
            "one_commit_pass":int(first) if supported else "","agent_pass":int(okay) if supported else "",
            "known_inverse_pass":int(ceiling) if supported else "",
            "unsupported_untouched_abstention":int(status=="outside controls" and len(history)==1) if not supported else "",
            "wall_s":round(elapsed,5),"output_sha256":file_hash})
    return reports


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("run","work","out"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--workers",type=int,default=2)
    args=p.parse_args()
    args.work.mkdir(parents=True,exist_ok=True)
    cases=catalogue()
    tag={name:hashlib.sha256((HERE/name).read_bytes()).hexdigest() for name in
         ("protocol.json","run_recall.py","recall_agent.py","support.py")}
    lock=args.work/"lock.json"
    if lock.is_file() and json.loads(lock.read_text())!=tag:
        p.error("Choose a new work directory for a different evaluation version.")
    write_json(lock,tag)
    jobs=[]
    for split in ("development","holdout"):
        available=[c for c in cases if c["split"]==split and (args.run/c["case_id"]/"baseline/mix.wav").is_file()]
        available.sort(key=lambda c:digest("recall-episodes/"+c["case_id"]))
        jobs.extend((c,i,args.run,args.work) for i,c in enumerate(available))
    reports=[]
    with ThreadPoolExecutor(max_workers=args.workers) as pool:
        for pair in pool.map(run_song,jobs):
            reports.extend(pair)
    write_rows(args.out,reports)
    with args.out.with_name("recall-traces.jsonl").open("w") as f:
        for row in reports:
            trace=json.loads((args.work/row["episode"]/"trace.json").read_text())
            f.write(json.dumps(trace,separators=(",",":"))+"\n")
    write_json(args.out.with_name("recall-lock.json"),tag)
    print(f"{len(reports)} real-audio console trials across {len(jobs)} songs")


if __name__=="__main__":
    main()
