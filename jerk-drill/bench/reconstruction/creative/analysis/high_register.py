"""Evaluate high-register agreement on the printed stereo mixes with Spotify Basic Pitch."""
import argparse
import csv
import gzip
import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort

from note_salience import MODEL_SHA, RATE, salience

CROP = (99.0, 124.0)
PASSAGE = (99.26, 109.0)
LOW_MIDI, HIGH_MIDI = 79, 96
THRESHOLDS = (0.40, 0.25, 0.55)


def crop_mono(path):
    # Resample both channels together before selecting the same samples from the song timeline.
    result = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                                      "-af", "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(RATE),
                                      "-f", "f32le", "pipe:1"])
    audio = np.frombuffer(result, np.float32)[round(CROP[0]*RATE):round(CROP[1]*RATE)]
    if len(audio) != round((CROP[1]-CROP[0])*RATE) or not np.isfinite(audio).all():
        raise ValueError(f"Incomplete or non-finite excerpt in {path}")
    return audio


def compare(reference, candidate):
    r, c = reference.astype(np.float64), candidate.astype(np.float64)
    rtop, ctop = LOW_MIDI + np.argmax(r, axis=1), LOW_MIDI + np.argmax(c, axis=1)
    rpeak, cpeak = r.max(axis=1), c.max(axis=1)
    def ratio(x, y):
        return round(float(x/y), 5) if y else None
    union = np.maximum(r, c).sum()
    result = {"frames": len(r), "pitch_bins": r.shape[1], "mean_abs_error": round(float(np.abs(r-c).mean()), 6),
              "root_mean_square_error": round(float(np.sqrt(np.mean((r-c)**2))), 6),
              "soft_jaccard": ratio(np.minimum(r,c).sum(), union),
              "salience_cosine": ratio(np.sum(r*c), np.sqrt(np.sum(r*r)*np.sum(c*c))),
              "candidate_over_reference_summed_salience": ratio(c.sum(),r.sum()), "thresholds": {}}
    for threshold in THRESHOLDS:
        active = rpeak >= threshold
        predicted = cpeak >= threshold
        both = active & predicted
        correct = both & (rtop == ctop)
        pitch_class = both & ((rtop - ctop) % 12 == 0)
        rbits, cbits = r >= threshold, c >= threshold
        tp = int((rbits & cbits).sum())
        result["thresholds"][f"{threshold:.2f}"] = {
            "release_active_frames": int(active.sum()), "candidate_active_frames": int(predicted.sum()),
            "jointly_active_frames": int(both.sum()), "candidate_active_with_reference_below_threshold": int((predicted&~active).sum()),
            "same_top_note_frames": int(correct.sum()), "same_top_note_fraction_of_release_active": ratio(correct.sum(), active.sum()),
            "same_top_pitch_class_frames": int(pitch_class.sum()), "same_top_pitch_class_fraction_of_release_active": ratio(pitch_class.sum(), active.sum()),
            "one_octave_high_frames": int((both & (ctop - rtop == 12)).sum()),
            "one_octave_low_frames": int((both & (ctop - rtop == -12)).sum()),
            "release_active_note_bins": int(rbits.sum()), "candidate_active_note_bins": int(cbits.sum()),
            "coincident_active_note_bins": tp, "multipitch_bin_f1": ratio(2*tp, rbits.sum()+cbits.sum())}
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", required=True, type=Path)
    for label in ["release", "previous", "score", "glass"]:
        p.add_argument("--"+label, required=True, type=Path)
    p.add_argument("--out", required=True, type=Path)
    a = p.parse_args()
    if hashlib.sha256(a.model.read_bytes()).hexdigest() != MODEL_SHA:
        raise ValueError("Unexpected Basic Pitch checkpoint")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(a.model), sess_options=opts, providers=["CPUExecutionProvider"])
    labels = ["release","previous","score","glass"]
    tracks = {label:crop_mono(getattr(a,label)) for label in labels}
    energy = {k:float(np.sqrt(np.mean(x.astype(float)**2))) for k,x in tracks.items()}
    if min(energy.values()) < 1e-7:
        raise ValueError("Near-silent analysis input")
    report = {"model":"Spotify Basic Pitch ICASSP 2022", "model_sha256":MODEL_SHA, "runtime":ort.__version__,
              "time_origin":"Published release start, seconds.", "crop_seconds":CROP, "scored_seconds":PASSAGE,
              "first_midi":LOW_MIDI,"last_midi":HIGH_MIDI, "primary_mode":"crop_rms_matched", "primary_threshold":0.4,
              "eligible_inputs":{}, "measurements":{}}
    a.out.mkdir(parents=True, exist_ok=True)
    rows_file = a.out/"high-register-frames.csv.gz"
    with gzip.open(rows_file,"wt",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["absolute_s","level_mode","edition"]+["midi_"+str(i) for i in range(LOW_MIDI,HIGH_MIDI+1)])
        reference_reuse = None
        for mode in ["crop_rms_matched", "native_gain"]:
            maps={}
            for label,x in tracks.items():
                gain=energy["release"]/energy[label] if mode=="crop_rms_matched" else 1.
                if label=="release" and reference_reuse is not None:
                    times, values = reference_reuse
                else:
                    times, full=salience(session,np.asarray(x*gain,np.float32))
                    times=times+CROP[0]
                    selected=(times>=PASSAGE[0])&(times<PASSAGE[1])
                    times=times[selected]
                    values=full[selected,LOW_MIDI-21:HIGH_MIDI-21+1]
                    if label=="release": reference_reuse=(times,values)
                maps[label]=values
                writer.writerows([[f"{t:.5f}",mode,label]+[f"{v:.5f}" for v in frame] for t,frame in zip(times,values)])
                if label not in report["eligible_inputs"]:
                    with getattr(a,label).open("rb") as audio:
                        rawsha=hashlib.file_digest(audio,"sha256").hexdigest()
                    report["eligible_inputs"][label]={"full_file_sha256":rawsha,"mono_crop_rms":round(energy[label],7),
                                                      "matched_gain_db":round(20*np.log10(energy["release"]/energy[label]),4)}
            release=maps["release"]
            mode_result={label:compare(release,v) for label,v in maps.items()}
            # Diagnostic controls alter the reference salience array AFTER model inference.
            # Zeros mark unobserved leading frames or bins. No wrap-around.
            shifted=np.zeros_like(release)
            delay=round(.273/np.median(np.diff(times)))
            shifted[delay:]=release[:-delay]
            repitched=np.zeros_like(release)
            repitched[:,3:]=release[:,:-3]
            mode_result["reference_map_delayed_273ms"]=compare(release,shifted)
            mode_result["reference_map_raised_3_semitones"]=compare(release,repitched)
            report["measurements"][mode]=mode_result
            print(mode,"done",flush=True)
    (a.out/"high-register.json").write_text(json.dumps(report,indent=2)+"\n")


if __name__=="__main__":
    main()
