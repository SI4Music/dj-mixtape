"""Score committed edits against locked musical passages and build hidden-label auditions."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt
from scipy.stats import wasserstein_distance

from support import BENCH, audio, catalogue, rows, write_json, write_rows
from creative import average, band_power, power_db
from decomposition import onset_times
from add_trials import add
from build_player import build
from review_mix import lead_bed_overlap, read_window, spectrum
from run_baseline import decode

EXCERPT_DIMENSIONS=["Song identity","Drill pocket","Vocal integration","Low end","Overall preference"]


def finish_session(session):
    manifest=session/"pilot.json"
    trials=json.loads(manifest.read_text())
    for t in trials:
        if t["kind"] in ("Agent vs unchanged harness","Agent vs published drill"):
            t["dimensions"]=EXCERPT_DIMENSIONS
    write_json(manifest,trials)
    build(BENCH/"corpus.csv",session)


def features(mix, separated):
    spec=spectrum(mix)
    mid=(mix[:,0]+mix[:,1])*.5
    side=(mix[:,0]-mix[:,1])*.5
    band=sosfilt(butter(3,(300,5000),fs=48000,btype="bandpass",output="sos"),np.column_stack((mid,side)),axis=0)
    powers=np.mean(band**2,axis=0)
    width=float(np.clip(10*np.log10(max(powers[1],1e-14)/max(powers[0],1e-14)),-60,60))
    voice=decode(separated/"vocals.wav",rate=48000,channels=2)
    n=min(len(mix),len(voice))
    if abs(len(mix)-len(voice))>2:
        raise ValueError("The mix and vocal estimate have different durations")
    margin=lead_bed_overlap(voice[:n],mix[:n]-voice[:n],0)
    source=audio(separated.parent/"source.wav",44100)
    for role in ("vocals","other","bass"):
        source-=audio(separated/(role+".wav"),44100)
    events=onset_times(source,44100)/(len(source)/44100)
    return {"low_share_pct":spec["25-60"]["energy_pct"]+spec["60-120"]["energy_pct"],
            "width_db":width,"vocal_p10_db":margin["p10_db"] if margin else None},events


def local_changes(item,card,before,after):
    action=item["action"]
    if action=="keep":
        return []
    a=audio(before/"stems/vocal.wav"); b=audio(after/"stems/vocal.wav")
    scale=float(np.sum(a.astype(np.float64)*b)/max(np.sum(a.astype(np.float64)**2),1e-14))
    voice=band_power(a)
    if action=="bed":
        old=band_power(audio(before/"premaster.wav")-a)
        new=band_power((audio(after/"premaster.wav")-b)/scale)
    elif action=="bass_short":
        old=band_power(audio(before/"stems/bass.wav"),35,130)
        new=band_power(audio(after/"stems/bass.wav")/scale,35,130)
    changes=[]
    for edit in card[action]:
        if action=="kick":
            t,u=edit["original_time_s"],edit["revision_time_s"]
            previous=average(voice,t-.02,t+.06); current=average(voice,u-.02,u+.06)
            metric="vocal energy at moved kick"
        else:
            t=edit["time_s"]; u=t
            window=.12 if action=="bed" else .08
            previous=average(old,t,t+window); current=average(new,t,t+window)
            metric="bed under active vocal" if action=="bed" else "bass tail at vocal entry"
        changes.append({"card":item["card"],"case_id":item["case_id"],"action":action,"metric":metric,
                        "before_cue_s":t,"after_cue_s":u,"local_change_db":round(float(power_db(current)-power_db(previous)),3)})
    return changes


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("creative","work","media","session","results","separator-python"):
        p.add_argument("--"+name,type=Path,required=True)
    p.add_argument("--reuse-first",type=Path)
    p.add_argument("--reuse-later",type=Path)
    a=p.parse_args()
    actions=rows(a.results/"creative-actions.csv")
    registry={r["card"]:r for r in json.loads((a.creative/"registry.json").read_text())}
    if len(actions)!=len(registry) or not (a.results/"creative-decision-lock.json").exists():
        raise ValueError("Finish and lock every creative decision before grading")
    cases={r["case_id"]:r for r in catalogue()}
    cards={c["card"]:c for c in json.loads((a.creative/"cards.json").read_text())}
    starts={r["case_id"]:r for r in rows(BENCH/"results/runs.csv") if r["cue_status"]=="proposed"}
    starts.update({r["case_id"]:r for r in rows(BENCH/"results/second-pass.csv") if r["cue_status"]=="proposed"})
    a.work.mkdir(parents=True,exist_ok=True)
    a.session.mkdir(parents=True,exist_ok=True)
    shutil.copyfile(BENCH/"results/runs.csv",a.session/"runs.csv")
    write_json(a.session/"trials.json",[])
    queue=[]; manifests=[]; local=[]; panels=[]
    for act in actions:
        token,case_id=act["card"],act["case_id"]
        item=registry[token]; origin=Path(item["project"])
        baseline=origin/"baseline"
        final=Path(json.loads((a.creative/token/"output.json").read_text())["directory"])
        if hashlib.sha256((final/"mix.wav").read_bytes()).hexdigest()!=act["output_sha256"]:
            raise ValueError("The committed master changed")
        local.extend(local_changes(act,cards[token],baseline,final))
        cue=json.loads((origin/"source.json").read_text())
        def record(path,duration,start=0):
            return {"file":str(path.resolve()),"start_s":start,"duration_s":duration}
        length=sf.info(final/"mix.wav").duration
        base={"case_id":case_id,"song":cases[case_id]["song"],"artist":cases[case_id]["primary_artist"],
              "left":record(final/"mix.wav",length),"leftName":"Mix agent",
              "dimensions":EXCERPT_DIMENSIONS,
              "original":record(origin/"source.wav",cue["source_duration_s"])}
        edit=next((r for r in local if r["card"]==token),None)
        listen=(f"Check the vocal and rhythm near {edit['before_cue_s']:.2f} s." if edit else "Follow one whole vocal phrase.")
        manifests.append({**base,"id":case_id+"-agent-stock","kind":"Agent vs unchanged harness",
              "label":"Mix agent and unchanged harness","cue":listen,"right":record(baseline/"mix.wav",length),
              "rightName":"Unchanged harness"})
        if item["phase"]=="control":
            continue
        matches=starts[case_id]
        target=a.media/(cases[case_id]["drill_media_page"].rsplit("/",1)[-1]+".mp3")
        ref=record(target,float(matches["reference_duration_s"]),float(matches["reference_start_s"]))
        manifests.append({**base,"id":case_id+"-agent-release","kind":"Agent vs published drill",
              "label":"Mix agent and published drill mix","cue":"Confirm the lyric, then compare vocal integration and pocket.",
              "right":ref,"rightName":"Published drill mix"})
        paths={"stock":record(baseline/"mix.wav",length),"agent":record(final/"mix.wav",length),"release":ref}
        panels.append((case_id,act,paths))
        for role,spec in paths.items():
            folder=a.work/(case_id+"-"+role); folder.mkdir(exist_ok=True)
            source=folder/"source.wav"
            if not source.is_file():
                data=decode(Path(spec["file"]),rate=44100,channels=2,start=spec["start_s"] if role=="release" else None,
                            length=spec["duration_s"] if role=="release" else None)
                sf.write(source,data,44100,subtype="FLOAT")
            oldroot=a.reuse_later if item["phase"]=="later" else a.reuse_first
            if oldroot and role!="agent" and not (folder/"separated").exists():
                old=oldroot/(case_id+("-reference" if role=="release" else "-candidate"))
                if (old/"separated/vocals.wav").exists() and hashlib.sha256((old/"source.wav").read_bytes()).digest()==hashlib.sha256(source.read_bytes()).digest():
                    (folder/"separated").symlink_to((old/"separated").resolve(),target_is_directory=True)
            queue.append({"id":folder.name,"folder":str(folder.resolve())})
    write_rows(a.results/"local-edits.csv",local)
    write_json(a.work/"queue.json",queue)
    subprocess.run([str(a.separator_python),str(BENCH/"separate.py"),str(a.work/"queue.json"),"--threads","2"],check=True)
    results=[]
    for case_id,act,paths in panels:
        row={"case_id":case_id,"song":cases[case_id]["song"],"split":cases[case_id]["split"],"action":act["action"]}
        events={}; all_features={}
        for role,spec in paths.items():
            mix=read_window(Path(spec["file"]),spec["start_s"],spec["duration_s"])
            scores,onsets=features(mix,a.work/(case_id+"-"+role)/"separated")
            all_features[role]=scores; events[role]=onsets
            row[role+"_low_drum_peaks"]=len(onsets)
            for name,v in scores.items():
                row[role+"_"+name]=round(v,4) if v is not None else None
        for name,ref in all_features["release"].items():
            old,new=all_features["stock"][name],all_features["agent"][name]
            if None not in (old,new,ref):
                row["change_in_abs_error_"+name]=round(abs(new-ref)-abs(old-ref),4)
        if min(map(len,events.values()))>=3:
            for label in ("stock","agent"):
                row[label+"_attack_distance_phrase_fraction"]=round(float(wasserstein_distance(events[label],events["release"])),5)
        results.append(row)
    write_rows(a.results/"creative-published.csv",results)
    current=a.session/"pilot.json"
    prior={t["id"] for t in json.loads(current.read_text())} if current.exists() else set()
    path=a.work/"new-auditions.json"
    write_json(path,[m for m in manifests if m["id"] not in prior])
    add(path,a.session,BENCH/"corpus.csv")
    finish_session(a.session)


if __name__=="__main__":
    main()
