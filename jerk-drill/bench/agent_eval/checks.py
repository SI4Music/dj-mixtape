"""Verify measurement invariants, recorded traces, sealed files and deterministic replay."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf

from support import HERE, catalogue, digest, rows, write_json, write_rows
from decomposition import event_f1, si_sdr
from recall_agent import residual_db
from run_recall import run_song
from review_mix import lead_bed_overlap


def require(value, message):
    if not value:
        raise ValueError(message)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("run","work","results","recall","session"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args(); a.work.mkdir(parents=True,exist_ok=True)
    rng=np.random.default_rng(123)
    lead=rng.normal(0,.05,(96000,2))
    bed=rng.normal(0,.03,lead.shape)
    x=lead+.3*bed
    require(abs(si_sdr(x,lead)-si_sdr(.5*x,lead))<1e-7,"SI-SDR gain invariance")
    require(residual_db(.5*x,x)<-120,"Common gain fit")
    m1=lead_bed_overlap(lead,bed,0); m2=lead_bed_overlap(lead*10**(-6/20),bed,0)
    require(abs(m2["p10_db"]-m1["p10_db"]+6)<.01,"Known vocal margin gain step")
    f1,matched=event_f1([1.,2.],[.99,1.01,2.02])
    require(matched==2 and abs(f1-.8)<1e-9,"One-to-one onset matching")
    ledger=rows(a.results/"recall.csv")
    traces={r["episode"]:r for r in (json.loads(line) for line in (a.results/"recall-traces.jsonl").read_text().splitlines())}
    audio_hashes={}
    for row in ledger:
        out=a.recall/row["episode"]/"result.wav"
        require(hashlib.sha256(out.read_bytes()).hexdigest()==row["output_sha256"]==traces[row["episode"]]["output_sha256"],str(out))
        decoded=sf.read(out,dtype="float32",always_2d=True)[0].astype("<f4",copy=False)
        audio_hashes[row["episode"]]=hashlib.sha256(decoded.tobytes()).hexdigest()
        require(int(row["commits"])<=2,"Commit budget")
    write_rows(a.results/"recall-audio-hashes.csv",[{"episode":r["episode"],"container_sha256":r["output_sha256"],
              "decoded_float32le_sha256":audio_hashes[r["episode"]]} for r in ledger])
    cases=catalogue()
    held=sorted((c for c in cases if c["split"]=="holdout" and (a.run/c["case_id"]/"baseline/mix.wav").is_file()),
                key=lambda c:digest("recall-episodes/"+c["case_id"]))
    jobs=sorted(enumerate(held),key=lambda pair:digest("exact-replay/"+pair[1]["case_id"]))[:4]
    reference={r["episode"]:r for r in ledger}; repeats=[]
    for rank,c in jobs:
        for trial in run_song((c,rank,a.run,a.work)):
            expected=reference[trial["episode"]]
            # Float WAV PEAK chunks carry a writing timestamp. Hash the decoded samples for exact reruns.
            file=a.work/trial["episode"]/"result.wav"
            samples=sf.read(file,dtype="float32",always_2d=True)[0].astype("<f4",copy=False)
            require(hashlib.sha256(samples.tobytes()).hexdigest()==audio_hashes[trial["episode"]],"Audio repeatability")
            require(trial["stop"]==expected["stop"] and int(trial["commits"])==int(expected["commits"]),"Decision repeatability")
            repeats.append(trial["episode"])
    rounds=json.loads((a.session/"pilot.json").read_text())
    require(len(rounds)==21,"Expected 14 stock and seven release comparisons")
    for t in rounds:
        for name in ("source","left","right"):
            info=sf.info(a.session/t[name])
            require(info.format=="FLAC" and info.subtype=="PCM_24" and info.channels==2 and info.samplerate==48000,"Audition format")
        require(t["spreadLU"]<=.2 and max(l["true_peak_dbtp"] for l in t["levels"])<=-1.2,"Audition tolerance")
        require("Arrangement and transitions" not in t["dimensions"],"Eight-bar score scope")
    actions=rows(a.results/"creative-actions.csv")
    sham_case=next(r["case_id"] for r in actions if r["action"]=="keep")
    sham=next(t for t in rounds if t["case_id"]==sham_case and t["kind"]=="Agent vs unchanged harness")
    identical=np.array_equal(sf.read(a.session/sham["left"],dtype="int32")[0],sf.read(a.session/sham["right"],dtype="int32")[0])
    require(identical,"Hidden unchanged trial is sample-identical")
    lock=json.loads((a.results/"recall-lock.json").read_text())
    for name,sha in lock.items():
        require(hashlib.sha256((HERE/name).read_bytes()).hexdigest()==sha,"Frozen policy or protocol hash")
    locked=json.loads((a.results/"creative-decision-lock.json").read_text())
    require(hashlib.sha256((HERE/"planner-decisions.json").read_bytes()).hexdigest()==locked["decisions"],"Planner decision hash")
    write_json(a.results/"checks.json",{"measurement_controls_passed":4,"waveform_and_trace_hashes_verified":len(ledger),
           "heldout_episode_replays_matching_audio_and_decisions":repeats,"audition_sets":len(rounds),
           "audition_tracks":3*len(rounds),"largest_loudness_spread_lu":max(t["spreadLU"] for t in rounds),
           "highest_true_peak_dbtp":max(l["true_peak_dbtp"] for t in rounds for l in t["levels"]),
           "identical_audio_trial":sham["id"],"whole_arrangement_questions_omitted":True})


if __name__=="__main__":
    main()
