"""Audio I/O, independent onset matching and stable benchmark primitives."""
import csv
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
import soundfile as sf
import soxr
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, find_peaks, sosfilt

HERE = Path(__file__).resolve().parent
POLICY = json.loads((HERE/'protocol.json').read_text())
SR = 44100
RATE = 8000
STEP = .005
EDGES = (30, 72, 148, 300, 650, 1500, 3550)
EPS = 1e-12


def sha(path):
    with Path(path).open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()


def save(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.partial')
    tmp.write_text(json.dumps(data,ensure_ascii=False,separators=(',',':'),allow_nan=False))
    tmp.replace(path)


def table(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    keys=list(dict.fromkeys(k for row in data for k in row))
    with path.open('w',newline='',encoding='utf8') as f:
        out=csv.DictWriter(f,fieldnames=keys);out.writeheader();out.writerows(data)


def decode(path):
    if path.suffix.lower()=='.wav':
        x,rate=sf.read(path,dtype='float32',always_2d=True)
        if rate!=SR:x=soxr.resample(x,rate,SR)
    else:
        b=subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(path),'-map','0:a:0',
                                   '-ar',str(SR),'-ac','2','-f','f32le','-'])
        x=np.frombuffer(b,dtype='<f4').reshape(-1,2)
    if not len(x) or not np.isfinite(x).all():raise ValueError(path)
    return x


def mono8(x,sr=SR):
    return soxr.resample(np.asarray(x.mean(1) if x.ndim==2 else x,dtype='float32'),sr,RATE)


def channels(mono,edges=EDGES,step=STEP):
    hop=round(step*RATE)
    full=(len(mono)//hop)*hop
    result=[]
    for lo,hi in zip(edges,edges[1:]):
        y=sosfilt(butter(2,[lo,hi],fs=RATE,btype='bandpass',output='sos'),mono)
        power=np.mean(y[:full].reshape(-1,hop)**2,axis=1)
        result.append(gaussian_filter1d(power,.8))
    return np.asarray(result,dtype='float32').T


def db(p):
    return 10*np.log10(np.maximum(p,EPS))


def match(gold, observed, tolerance):
    gold,observed=np.asarray(gold),np.asarray(observed)
    i=j=0;errors=[]
    while i<len(gold) and j<len(observed):
        diff=observed[j]-gold[i]
        if diff < -tolerance:j+=1
        elif diff > tolerance:i+=1
        else:
            errors.append(float(diff)*1000);i+=1;j+=1
    n,m=len(gold),len(observed);hit=len(errors)
    return dict(n_reference=n,n_predicted=m,hits=hit,missed=n-hit,surplus=m-hit,
                f1=round(2*hit/(n+m),5) if n+m else None,
                abs_timing_ms=round(float(np.median(np.abs(errors))),2) if errors else None)


def legacy(x):
    from sys import path
    path.insert(0,str(HERE.parents[1]))
    from groove_review import envelope
    arr=x if x.ndim==2 else x[:,None]
    hop=round(.01*SR)
    level=np.sqrt(envelope(arr,SR,(45,170),hop))
    spread=np.percentile(level,95)-np.percentile(level,10)
    hit=find_peaks(level,distance=10,prominence=max(.30*spread,1e-6))[0]*.01
    return hit[(hit>=.10)&(hit<len(x)/SR-.10)]


def gain_for_ref(reference, base):
    # Use jointly active programme energy above the region being edited.
    p,q=(channels(mono8(x),(300,1600,3550)).sum(axis=1) for x in (reference,base))
    use=(p>np.percentile(p,65)*.20)&(q>np.percentile(q,65)*.20)
    return float(10**(np.clip(np.median(db(q[use])-db(p[use])),-15,15)/20)) if use.any() else 1.
