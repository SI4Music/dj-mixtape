"""Compare the stock kick pattern with a source-vocal-guided edit on selected cases."""
import argparse
import copy
import csv
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from add_trials import add
from run_baseline import GROOVES, HERE
from render import render, write_json


def revise(plan, vocal):
    audio, rate = sf.read(vocal, always_2d=True)
    voice = sosfilt(butter(3, (1000,4000), fs=rate, btype="bandpass", output="sos"), audio, axis=0)
    power = np.mean(voice**2, axis=1)
    phrase_power = max(np.mean(power), 1e-12)
    beat_s = 60/plan["bpm"]
    originals = json.loads(GROOVES.read_text())
    section = plan["sections"][0]
    order = section["patterns"]
    revised, edits = [], []

    def presence(beat):
        t = beat*beat_s
        window = power[max(0, round((t-.02)*rate)):round((t+.06)*rate)]
        return 10*np.log10(max(1e-12,float(np.mean(window)))/phrase_power)

    for bar in range(section["bars"]):
        pattern = copy.deepcopy(originals[order[bar % len(order)]])
        kicks = pattern["kick"]
        bass_starts = {note[0] for note in pattern["bass"]}
        snares = {note[0] for note in pattern["snare"]}
        choices = []
        for idx,(pos,velocity,*_) in enumerate(kicks):
            if pos == 0 or pos not in bass_starts or velocity > .90:
                continue
            old = presence(4*bar+pos)
            if old < -8:
                continue
            for alt in (pos-.25,pos+.25):
                if not .25 <= alt <= 3.75 or alt in bass_starts or alt in snares:
                    continue
                if any(abs(alt-hit[0]) < .45 for j,hit in enumerate(kicks) if j != idx):
                    continue
                new = presence(4*bar+alt)
                if old-new >= 3:
                    choices.append((old-new, idx, pos, alt, old, new))
        name = "bar-"+str(bar+1)
        if choices:
            _, idx, pos, alt, old, new = max(choices)
            kicks[idx][0] = alt
            edits.append({"bar":bar+1,"original_beat_in_bar":pos,"revision_beat_in_bar":alt,
                          "original_time_s":round((4*bar+pos)*beat_s,3),
                          "revision_time_s":round((4*bar+alt)*beat_s,3),
                          "voice_change_at_kick_db":round(float(new-old),2)})
        plan.setdefault("patterns",{})[name] = pattern
        revised.append(name)
    section["patterns"] = revised
    return edits


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("run","out","session"):
        p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    p.add_argument("cases",nargs="+")
    a = p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True)
    with a.corpus.open() as f:
        catalogue = {row["case_id"]:row for row in csv.DictReader(f)}
    manifests, rows = [], []
    for key in a.cases:
        case = catalogue[key]
        base = a.run/key
        path = a.out/key
        path.mkdir(exist_ok=True)
        plan = json.loads((base/"baseline-input.json").read_text())
        voice = base/"baseline/stems/vocal.wav"
        edits = revise(plan,voice)
        for edit in edits:
            rows.append({"case_id":key,"song":case["song"],**edit})
        plan_file = path/"plan.json"
        write_json(plan_file,plan)
        revision = path/"revision"
        if not revision.exists():
            render(plan_file,revision)
        # Published stems share the premaster's common gain. Compare shapes after a scalar fit.
        original_voice,sr = sf.read(voice)
        revised_voice,_ = sf.read(revision/"stems/vocal.wav")
        scale = float(np.sum(original_voice*revised_voice)/np.sum(original_voice**2))
        residual = np.max(np.abs(revised_voice-scale*original_voice))
        if not .01 < scale < 100 or residual > 2e-6:
            raise ValueError("Edit changed the vocal waveform beyond common gain")
        write_json(path/"check.json",{"moved_kicks":len(edits),"vocal_scalar":scale,
                   "peak_vocal_residual":float(residual),"vocal_frames":len(original_voice)})
        if not edits:
            continue
        cue = json.loads((base/"source.json").read_text())
        length = len(original_voice)/sr
        manifests.append({"id":key+"-kick","case_id":key,"artist":case["primary_artist"],"song":case["song"],
            "kind":"Vocal-guided kick experiment","label":"Kick placement, two harness versions",
            "cue":f"Switch near {edits[0]['original_time_s']:.2f} s. Follow the kick, bass release and the vocal attack.",
            "leftName":"Frozen harness","rightName":"Vocal-guided kick placement",
            "original":{"file":str((base/"source.wav").resolve()),"start_s":0,"duration_s":cue["source_duration_s"]},
            "left":{"file":str((base/"baseline/mix.wav").resolve()),"start_s":0,"duration_s":length},
            "right":{"file":str((revision/"mix.wav").resolve()),"start_s":0,"duration_s":length}})
    if rows:
        with (a.out/"kick-experiment.csv").open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    extra = a.session/"pilot.json"
    known = {x["id"] for x in json.loads(extra.read_text())} if extra.is_file() else set()
    manifest = a.out/"new-listening.json"
    write_json(manifest,[m for m in manifests if m["id"] not in known])
    add(manifest,a.session,a.corpus)


if __name__ == "__main__":
    main()
