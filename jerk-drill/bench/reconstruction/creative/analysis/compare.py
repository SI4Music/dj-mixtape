"""Compare measured release, reconstruction and original timelines after source edits."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np


def grid(path):
    a = np.genfromtxt(path,delimiter=",",names=True)
    return a["seconds"], a["seconds"][a["downbeat"]==1]


def match(a, b, tol=.07):
    m,n = len(a),len(b)
    i = j = 0
    diffs=[]
    while i<m and j<n:
        dt=a[i]-b[j]
        if dt < -tol:
            i+=1
        elif dt > tol:
            j+=1
        else:
            diffs.append(dt)
            i+=1
            j+=1
    return {"left_count":m,"right_count":n,"matched":len(diffs),"window_ms":round(tol*1000),
            "f1":round(2*len(diffs)/(m+n),4) if m+n else None,
            "median_abs_ms":round(float(np.median(np.abs(diffs)))*1000,1) if diffs else None}


def source_time(span, t):
    src=span["original_s"]+(t-span["at_s"])*span["original_seconds_per_target_second"]
    anchors=np.asarray(span["offset_anchors"])
    return src+np.interp(t,anchors[:,0],anchors[:,1]) if anchors.size else src


def mapping(spans, release, original):
    # Exclude 0.4 s at both sides of each edit on both signals to remove ambiguous cut transients.
    mapped, included = [], []
    for span in spans:
        t=np.arange(span["at_s"]+.4,span["end_s"]-.4,.005)
        source=source_time(span,t)
        admitted=original[(original>=source[0])&(original<=source[-1])]
        mapped.extend(np.interp(admitted,source,t))
        included.extend(release[(release>=t[0])&(release<=t[-1])])
    return match(included,mapped)


def nearest(source, t):
    index=np.searchsorted(source,t).clip(1,len(source)-1)
    return np.where(abs(source[index-1]-t)<abs(source[index]-t),index-1,index)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data",type=Path,required=True)
    p.add_argument("--arrangement",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    d=a.data
    def read(label, kind):
        return np.genfromtxt(d/(label+"-"+kind+".csv"),names=True,delimiter=",")
    b={key:grid(d/f) for key,f in [("release","release-beats.csv"),("revised","revised-beats.csv"),("original","source/original-beats.csv")]}
    spans=json.loads(a.arrangement.read_text())["source_map"]["spans"]
    out={"note":"Pairwise model agreement on one song. No MIDI beat or vocal ground truth exists for these mixes.",
         "median_eight_beat_bpm":{label:round(float(np.median(480/(v[0][8:]-v[0][:-8]))),2) for label,v in b.items()},
         "beat_this_release_vs_revised":{},"beat_this_release_vs_mapped_original":{},
         "cross_model_madmom_vs_beat_this":{}}
    for i,kind in enumerate(["beats","downbeats"]):
        out["beat_this_release_vs_revised"][kind]=match(b["release"][i],b["revised"][i])
        out["beat_this_release_vs_mapped_original"][kind]=mapping(spans,b["release"][i],b["original"][i])
        for label,file in [("release","release-music.json"),("revised","previous-music.json")]:
            if (d/file).is_file():
                mad=json.loads((d/file).read_text())["beats"]
                times=[t for t,pos in mad if not i or pos==1]
                out["cross_model_madmom_vs_beat_this"].setdefault(label,{})[kind]=match(times,b[label][i])
    if all((d/(s+"-activity.csv")).exists() and (d/(s+"-pitch.csv")).exists() for s in ["release","original","revised"]):
        activity={k:read(k,"activity") for k in b}
        pitch={k:read(k,"pitch") for k in b}
        mapped,release_t=[],[]
        for span in spans:
            t=np.arange(span["at_s"]+.4,span["end_s"]-.4,.1)
            release_t.extend(t)
            mapped.extend(source_time(span,t))
        release_t=np.array(release_t)
        result={}
        rel=activity["release"]
        vr=np.interp(release_t,rel["time_s"],rel["vocal_rel90_db"])
        pr=pitch["release"][nearest(pitch["release"]["time_s"],release_t)]
        for label,lookup in [("mapped original",np.array(mapped)),("revised",release_t)]:
            key="original" if label=="mapped original" else label
            cur=activity[key]
            v=np.interp(lookup,cur["time_s"],cur["vocal_rel90_db"])
            pp=pitch[key][nearest(pitch[key]["time_s"],lookup)]
            q=(pr["salience"]>=.4)&(pp["salience"]>=.4)&(vr>=-16)&(v>=-16)
            result[label]={"activity_pearson_r":round(float(np.corrcoef(v,vr)[0,1]),3),
                "median_abs_vocal_level_discrepancy_db_relative_to_own_p90":round(float(np.median(abs(v-vr))),2),
                "pitch_admitted_100ms_samples":int(q.sum()), "all_100ms_samples":len(q),
                "same_semitone_fraction_when_admitted":round(float(np.mean(pr["candidate_midi"][q]==pp["candidate_midi"][q])),3) if q.any() else None}
        out["vocal_estimate_release_vs"]=result
    a.out.write_text(json.dumps(out,indent=2)+"\n")
    print(a.out)


if __name__=="__main__":
    main()
