"""Replay full-file certification on committed outputs using only the submitted guide."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfiltfilt

from support import PROTOCOL, audio, digest, rows, write_rows
from recall_agent import Controls, RULES, residual_db
from run_recall import damage, make_guide, render


def assess_endpoint(output, guide):
    # A dual-mono band-limited guide cannot certify stereo width or treble.
    if np.array_equal(guide[:,0],guide[:,1]):
        sos=butter(6,2000,fs=48000,output="sos")
        signals=[sosfiltfilt(sos,x.mean(axis=1)) for x in (output,guide)]
        mode="full duration, common mono band"
    else:
        signals=[output,guide]
        mode="full duration, stereo"
    return residual_db(*signals), mode


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("run","recall","scores","out"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    ledger=rows(a.scores); results=[]
    for key in sorted({r["case_id"] for r in ledger}):
        src=a.run/key/"baseline/stems"
        stems={r:audio(src/(r+".wav")) for r in ("vocal","bass","kick")}
        stems["rest"]=sum(audio(src/(r+".wav")) for r in ("music","hats","snare"))
        target=render(stems,Controls())
        for row in (r for r in ledger if r["case_id"]==key):
            ep=row["episode"]
            rng=np.random.default_rng(int(digest(str(PROTOCOL["seed"])+"/"+ep)[:16],16))
            damage(stems,row["condition"],rng)
            guide=make_guide(target,int(row["guide"])-1,rng)
            wave=audio(a.recall/ep/"result.wav")
            diff,scope=assess_endpoint(wave,guide)
            claim=row["stop"]=="verified"
            final_claim=claim and diff<=RULES["maximum_final_stereo_residual_db"]
            results.append({"episode":ep,"case_id":key,"split":row["split"],"condition":row["condition"],
                "scope":scope,"guide_residual_db":round(diff,3),"original_certified":int(claim),
                "replay_certified":int(final_claim),"routed_to_review":int(claim and not final_claim),
                "grader_restoration_pass":row["agent_pass"]})
    write_rows(a.out,results)


if __name__=="__main__":
    main()
