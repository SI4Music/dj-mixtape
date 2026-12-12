"""Compare the printed vocal and backing around one submitted creative passage."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy.signal import resample_poly

from mdx_vocals import RATE, MODEL_SHA256, read_audio, separate
from note_salience import MODEL_SHA, salience
from vocal_activity import band_rms


def digest(audio):
    return hashlib.sha256(np.ascontiguousarray(audio.T, dtype="<f4").tobytes()).hexdigest()


def options():
    s=ort.SessionOptions()
    s.intra_op_num_threads=1
    s.inter_op_num_threads=1
    s.enable_cpu_mem_arena=False
    s.enable_mem_pattern=False
    return s


def estimate_features(mix, stem, note_model):
    times, voice=band_rms(stem.T)
    _, bed=band_rms((mix-stem).T)
    mono=resample_poly(stem.mean(axis=0,dtype=np.float32),1,2)
    note_t, probabilities=salience(note_model,mono)
    band=probabilities[:,43-21:85-21+1]
    choice=np.argmax(band,axis=1)
    return times,voice,bed,note_t,choice+43,band[np.arange(len(choice)),choice]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models",type=Path,required=True)
    p.add_argument("--reference",type=Path,required=True)
    p.add_argument("--previous",type=Path,required=True)
    p.add_argument("--print",dest="printed",type=Path,required=True)
    p.add_argument("--start",type=float,default=109.1)
    p.add_argument("--end",type=float,default=121.)
    p.add_argument("--margin",type=float,default=2.5)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--cache",type=Path,required=True)
    a=p.parse_args()
    a.cache.mkdir(parents=True,exist_ok=True)
    paths=[a.models/"UVR-MDX-NET-Voc_FT.onnx",a.models/"nmp.onnx"]
    if [hashlib.sha256(f.read_bytes()).hexdigest() for f in paths]!=[MODEL_SHA256,MODEL_SHA]:
        raise ValueError("Model SHA mismatch")
    mdx, notes=[ort.InferenceSession(str(f),sess_options=options(),providers=["CPUExecutionProvider"]) for f in paths]
    left=round((a.start-a.margin)*RATE);right=round((a.end+a.margin)*RATE)
    if left<0 or right<=left:raise ValueError("The comparison window needs both analysis margins")
    mixtures={k:read_audio(f)[:,left:right].copy() for k,f in
              [("previous",a.previous),("release",a.reference),("creative",a.printed)]}
    if any(x.shape[1]!=right-left for x in mixtures.values()):raise ValueError("Insufficient audio at right margin")
    # Keep a constant input scale for all eligible variants. Use the earlier and reference
    # crops to set the peak so that a revision reuses exactly the earlier baseline features.
    fixed_peak=max(float(np.abs(mixtures[k]).max()) for k in ["previous","release"])
    prefix=a.start-a.margin
    measurements={}
    stems={}
    hashes={}
    for label in ["previous","release","creative","quieter_vocal_control"]:
        if label=="quieter_vocal_control":
            mixtures[label]=mixtures["previous"]-.5*stems["previous"]
        x=mixtures[label];h=digest(x);hashes[label]=h
        key=hashlib.sha256((h+"-"+fixed_peak.hex()+"-"+MODEL_SHA256).encode()).hexdigest()
        cache_file=a.cache/(key+".npy")
        if cache_file.exists():
            v=np.load(cache_file)
        else:
            v=separate(mdx,x,common_peak=fixed_peak)
            np.save(cache_file,v,allow_pickle=False)
        stems[label]=v
        measurements[label]=estimate_features(x,v,notes)
        print(label,"analysed",flush=True)
    ft,prev,bed,pt,p0,s0=measurements["previous"]
    fr,ref,_,_,_,_=measurements["release"]
    valid=(ft+prefix>=a.start)&(ft+prefix<a.end)
    pvalid=(pt+prefix>=a.start)&(pt+prefix<a.end)
    # Freeze the active-vocal comparison set using only the earlier and reference estimates.
    active=valid&(prev>=np.percentile(prev[valid],90)-16)&(ref>=np.percentile(ref[valid],90)-16)
    active_note=np.interp(pt,ft,active.astype(float))>=.5
    admitted=pvalid&active_note&(s0>=.4)
    input_hashes={}
    for label, file in [("previous",a.previous),("release",a.reference),("creative",a.printed)]:
        with file.open("rb") as source:
            input_hashes[label]=hashlib.file_digest(source,"sha256").hexdigest()
    result={"start_s":a.start,"end_s":a.end,"margin_s":a.margin,"common_input_peak":fixed_peak,
            "full_file_sha256":input_hashes,
            "sample_rate":RATE,"crop_pcm_sha256":hashes,"active_frames":int(active.sum()),"all_frames":int(valid.sum()),
            "eligible_pitch_frames_from_earlier_vocal":int(admitted.sum()),"labels":{}}
    prv_vb=prev-bed
    # The released room may be mastered to a different gain. Shape is relative to each passage's p90.
    ref_norm=ref-np.percentile(ref[valid],90)
    def rounded(x):return round(float(x),3)
    for label, m in measurements.items():
        _,voice,back,_,pp,ss=m
        cur_vb=voice-back
        delta=cur_vb[active]-prv_vb[active]
        normalized=voice-np.percentile(voice[valid],90)
        pitch_comparable=admitted&(ss>=.4)
        result["labels"][label]={"median_voice_over_bed_db":rounded(np.median(cur_vb[active])),
             "median_voice_over_bed_change_from_earlier_db":rounded(np.median(delta)),
             "p10_voice_over_bed_change_from_earlier_db":rounded(np.percentile(delta,10)),
             "median_abs_vocal_shape_error_vs_release_db":rounded(np.median(np.abs(normalized[active]-ref_norm[active]))),
             "median_abs_vocal_level_change_from_earlier_db":rounded(np.median(np.abs(voice[active]-prev[active]))),
             "shared_high_salience_pitch_frames":int(pitch_comparable.sum()),
             "pitch_retained_vs_earlier_fraction_where_both_confident":rounded(np.mean(pp[pitch_comparable]==p0[pitch_comparable])) if pitch_comparable.any() else None}
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result),flush=True)


if __name__=="__main__":
    main()
