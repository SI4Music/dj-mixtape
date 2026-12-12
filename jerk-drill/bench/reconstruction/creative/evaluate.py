"""Grade rendered music separately for note evidence, dynamics and vocal exposure."""
import argparse
import csv
import json
from pathlib import Path

import numpy as np
from scipy.fft import rfft, rfftfreq

from phrases import SR, band_frames, contrast, decode


def prom_at(x,t,note):
    # Measure high-register note energy against other pitches at the same time.
    # The release supplies the reference prominence at each note.
    span=x[round((t+.03)*SR):round((t+.19)*SR)].mean(axis=1)
    mag=abs(rfft(span*np.hanning(len(span)),n=8192))**2
    freq=rfftfreq(8192,1/SR)
    values=[]
    for p in range(note-6,note+6):
        f=440*2**((p-69)/12)
        val=0.
        for h,w in ((1,1),(2,.45),(3,.2)):
            sel=abs(freq-h*f)<(h*f*.018)
            if np.any(sel):val+=w*np.mean(mag[sel])
        values.append(val)
    return float(10*np.log10((1e-10+values[6])/(1e-10+np.median(values))))


def exposure(path, activity):
    data=decode(path,SR,2)
    intervals=np.arange(0,len(data),SR//100)
    energy=np.add.reduceat(np.sum(data.astype(float)**2,axis=1),intervals)
    times=intervals/SR+.005
    vox=np.interp(times,activity[:,0],activity[:,1])
    threshold=np.percentile(activity[:,1],90)-16
    total=sum(energy);dense=float(np.sum(energy[vox>threshold])/max(total,1e-20))
    window=(times>=109.08)&(times<116.16)
    return dict(share_in_active_vocal=round(dense,4),share_in_sung_run=round(float(energy[window].sum()/max(total,1e-20)),5))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release","previous","prints","analysis","score","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    score=json.loads(a.score.read_text());notes=score["transcribed_line"]
    paths={"release":a.release,"previous":a.previous,**{k:a.prints/(k+".wav") for k in ("space","score","glass","straight")}}
    cues=[72.0,74.18,106.9,109.09,117.81,144.0,176.72]
    pitches={};landmarks={}
    for name,path in paths.items():
        x=decode(path,SR,2)
        pitches[name]=np.array([prom_at(x,e["at"],e["midi"]) for e in notes])
        power=band_frames(x)
        landmarks[name]={str(t):{k:round(v,2) for k,v in contrast(power,t,.54545).items()} for t in cues}
    result={}
    for name in paths:
        error=abs(pitches[name]-pitches["release"])
        result[name]={"median_note_prominence_error_db":round(float(np.median(error)),3),
                      "mean_note_prominence_error_db":round(float(np.mean(error)),3),
                      "median_low_contrast_error_db":round(float(np.median([abs(landmarks[name][str(t)]["low"]-landmarks["release"][str(t)]["low"]) for t in cues])),3)}
    note_rows=[dict(at=e["at"],midi=e["midi"],**{k:round(float(v[i]),3) for k,v in pitches.items()}) for i,e in enumerate(notes)]
    a.out.mkdir(parents=True,exist_ok=True)
    with (a.out/"note-prominence.csv").open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=note_rows[0]);w.writeheader();w.writerows(note_rows)
    with (a.analysis/"revised-activity.csv").open() as f:
        rr=csv.reader(f);hdr=next(rr);activity=np.array([(float(row[0]),float(row[1])) for row in rr])
    exposures={k:exposure(a.prints/(k+".wav"),activity) for k in ("effects","straight-effects")}
    summary=dict(note_count=len(notes),first_note_at=notes[0]["at"],last_note_at=notes[-1]["at"],
                 outcomes=result,landmarks=landmarks,effect_energy=exposures)
    (a.out/"measurements.json").write_text(json.dumps(summary,indent=2)+"\n")
    print(json.dumps({k:v for k,v in summary.items() if k!="landmarks"},indent=1))


if __name__=="__main__":main()
