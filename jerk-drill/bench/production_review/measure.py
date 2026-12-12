"""Reopen printed audio, compare musical sections and independent stem estimates."""
from pathlib import Path
import argparse
import json
import numpy as np
from scipy.signal import sosfilt, butter, welch

from audit import table, decode, times, RECON, paired
from grade import pitch_track, pitch_scores, compare, features
from drum_roles import detect
from transcribe import extract_drums

SR=44100
CUES={"song":(0,201.5511),"intro":(2.182,19.62),"hook":(19.63,37.09),
      "third_cycle":(54.545,71.3),"solo":(74.18,106),"return":(109.09,126.545),
      "bridge":(162,176.5),"last":(176.74,194.18)}
BANDS=[(28,95),(95,220),(220,500),(500,1600),(1600,4500),(4500,10000),(10000,17500)]


def db(p):
    return 10*np.log10(np.maximum(1e-13,p))


def chunk(x,l,r):
    return x[round(l*SR):round(r*SR)]


def describe(x):
    mid=x.mean(axis=1)
    side=.5*(x[:,0]-x[:,1])
    f,p=welch(mid,fs=SR,nperseg=8192)
    rms=db(np.mean(x*x))
    return dict(crest_db=db(abs(x).max()**2)-rms,rms_db=rms,
                side_mid_db=db(np.mean(side**2))-db(np.mean(mid**2)),
                **{f"from_{l}_hz":db(np.sum(p[(f>=l)&(f<h)])/np.sum(p)) for l,h in BANDS})


def envelope(x):
    y=sosfilt(butter(3,[28,115],btype="bandpass",output="sos",fs=SR),x.mean(1))
    count=len(y)//441
    return db(np.mean(y[:count*441].reshape(count,441)**2,axis=1))


def master_report(paths,out):
    sections=[]
    songs=[]
    ref=decode(paths["release"])
    judge=features(ref)
    for name,path in paths.items():
        x=decode(path)
        assert x.shape==ref.shape
        whole=compare(features(x),judge)
        songs.append(dict(name=name,**whole))
        for cue,(l,r) in CUES.items():
            q=chunk(x,l,r)
            y=chunk(ref,l,r)
            a,b=envelope(q),envelope(y)
            active=b>np.percentile(b,90)-27
            err=abs(np.maximum(a-np.mean(a[active]),-40)-np.maximum(b-np.mean(b[active]),-40))
            data=describe(q)
            data.update(low_curve_mae_db=err.mean(),low_curve_correlation=np.corrcoef(a,b)[0,1])
            sections.append(dict(name=name,cue=cue,**{k:round(float(v),3) for k,v in data.items()}))
        print(songs[-1],flush=True)
    table(out/"sections.csv",sections)
    table(out/"masters.csv",songs)


def stems(root,out):
    rows=[]
    for name in ("vocals","bass"):
        voice = name=="vocals"
        reference=decode(root/"release"/(name+".wav"))
        expected=pitch_track(reference,voice)
        for edition in ("glass","skip"):
            estimate=decode(root/edition/(name+".wav"))
            found=pitch_track(estimate,voice)
            for cue,(l,r) in CUES.items():
                sl=slice(round(l/.04),round(r/.04))
                stats=pitch_scores(found[sl],expected[sl])
                if stats:
                    rows.append(dict(name=edition,track=name,cue=cue,**stats))
    table(out/"estimated-pitch.csv",rows)
    x=decode(root/"release/drums.wav")
    rows=[]
    for kind,proposal in (("old",extract_drums(x)[0]),("roles",detect(x))):
        q=times(proposal)
        for b in [9,10,11,12,50,51,52,53]:
            start=b*240/110
            data={}
            for role,events in q.items():
                positions=(events-start)*110/15
                data[role]=" ".join("%.1f"%v for v in positions if -.4<=v<15.6)
            rows.append(dict(method=kind,bar=b,**data))
    table(out/"drum-inspection.csv",rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("release","glass","prints","out","separated"):
        p.add_argument("--"+key,required=True,type=Path)
    a=p.parse_args()
    master_report(dict(release=a.release,glass=a.glass,**{n:a.prints/(n+".wav") for n in ("skip","turn","even")}),a.out)
    stems(a.separated,a.out)
