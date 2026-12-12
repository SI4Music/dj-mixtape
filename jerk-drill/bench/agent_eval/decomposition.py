"""Test stem and transient measurements against the known parts of real benchmark renders."""
import argparse
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.signal import find_peaks
import soundfile as sf

from support import BENCH, PROTOCOL, audio, catalogue, digest, write_json, write_rows
from groove_review import envelope
from review_mix import lead_bed_overlap
from run_baseline import decode


def si_sdr(estimate, target):
    e = estimate.astype(np.float64).ravel()
    t = target.astype(np.float64).ravel()
    e -= e.mean()
    t -= t.mean()
    if t @ t <= 1e-10 or e @ e <= 1e-10:
        return None
    projection = ((e @ t) / (t @ t)) * t
    residual = e - projection
    return float(10*np.log10(max(projection @ projection,1e-12) / max(residual @ residual,1e-12)))


def onset_times(signal, rate):
    hop = round(.01*rate)
    level = np.sqrt(envelope(signal, rate, (45,170), hop))
    scale = np.percentile(level,95)-np.percentile(level,10)
    peaks, _ = find_peaks(level, distance=10, prominence=max(.30*scale,1e-6))
    times = peaks * hop / rate
    edge = PROTOCOL["decomposition"]["event_exclusion_at_edges_s"]
    return times[(times>=edge) & (times < len(signal)/rate-edge)]


def event_f1(expected, observed, tolerance=.05):
    i = j = matched = 0
    while i < len(expected) and j < len(observed):
        difference = observed[j] - expected[i]
        if abs(difference) <= tolerance:
            matched += 1
            i += 1
            j += 1
        elif difference < 0:
            j += 1
        else:
            i += 1
    return (2*matched/(len(expected)+len(observed)) if len(expected)+len(observed) else None), matched


def evaluate(case, folder, dest):
    rate = 44100
    mix = audio(dest/"source.wav", rate)
    reference = {}
    gain = 10**(json.loads((folder/"audit.json").read_text())["master_gain_db"]/20)
    for key in ("vocal","bass","kick","snare","hats"):
        reference[key] = gain*decode(folder/"stems"/(key+".wav"),rate=rate,channels=2)
    estimated = {name:audio(dest/"separated"/(key+".wav"),rate) for name,key in
                 (("vocal","vocals"),("bass","bass"),("music","other"))}
    reference["drums"] = reference["kick"]+reference["snare"]+reference["hats"]
    estimated["drums"] = mix-estimated["vocal"]-estimated["bass"]-estimated["music"]
    result = {"case_id":case["case_id"],"split":case["split"]}
    for key in ("vocal","bass","drums"):
        true, estimate = reference[key], estimated[key]
        score, baseline = si_sdr(estimate,true), si_sdr(mix,true)
        result[key+"_si_sdr_db"] = round(score,3) if score is not None else None
        result[key+"_si_sdri_db"] = round(score-baseline,3) if score is not None and baseline is not None else None
        result[key+"_rms_bias_db"] = round(float(10*np.log10(max(np.mean(estimate**2),1e-14)/max(np.mean(true**2),1e-14))),3)
    # lead_bed_overlap uses the renderer's 48 kHz analysis clock.
    mix48 = audio(folder/"mix.wav")
    known = audio(folder/"stems/vocal.wav") * gain
    inferred = decode(dest/"separated/vocals.wav",rate=48000,channels=2)[:len(mix48)]
    n = min(len(inferred),len(mix48))
    for name,lead in (("known",known[:n]),("estimated",inferred[:n])):
        margin = lead_bed_overlap(lead, mix48[:n]-lead, 0)
        result[name+"_vocal_p10_db"] = margin["p10_db"] if margin else None
    if all(result[x+"_vocal_p10_db"] is not None for x in ("known","estimated")):
        result["vocal_p10_error_db"] = round(result["estimated_vocal_p10_db"]-result["known_vocal_p10_db"],3)
    expected, observed = onset_times(reference["kick"],rate), onset_times(estimated["drums"],rate)
    score, matched = event_f1(expected,observed,PROTOCOL["decomposition"]["onset_tolerance_ms"]/1000)
    result.update(expected_kick_peaks=len(expected),estimated_low_drum_peaks=len(observed),
                  matched_kick_peaks=matched,onset_f1=round(score,4) if score is not None else None)
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("run","work","out","separator-python"):
        p.add_argument("--"+key,type=Path,required=True)
    args = p.parse_args()
    available = [c for c in catalogue() if (args.run/c["case_id"]/"baseline/mix.wav").is_file()]
    selected = []
    for split in ("development","holdout"):
        group = sorted((c for c in available if c["split"]==split),key=lambda c:digest("calibrate-v2/"+c["case_id"]))
        selected.extend(group[:PROTOCOL["decomposition"]["hash_selected_cases_per_split"]])
    args.work.mkdir(parents=True,exist_ok=True)
    jobs = []
    for case in selected:
        key = case["case_id"]
        dest = args.work/key
        dest.mkdir(exist_ok=True)
        if not (dest/"source.wav").exists():
            samples=decode(args.run/key/"baseline/mix.wav",rate=44100,channels=2)
            sf.write(dest/"source.wav",samples,44100,subtype="FLOAT")
        jobs.append({"id":key,"folder":str(dest.resolve())})
    queue = args.work/"queue.json"
    write_json(queue,jobs)
    subprocess.run([str(args.separator_python),str(BENCH/"separate.py"),str(queue),"--threads","2"],check=True)
    results = [evaluate(c,args.run/c["case_id"]/"baseline",args.work/c["case_id"]) for c in selected]
    write_rows(args.out,results)


if __name__=="__main__":
    main()
