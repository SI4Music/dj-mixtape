"""Measure reopened renders against the published master on its native timeline."""
import json
from pathlib import Path
import sys

import numpy as np
import parselmouth
import soundfile as sf
import soxr
from scipy.fft import rfft
from scipy.signal import windows

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"agent_eval"))
from decomposition import event_f1, onset_times
from support import write_json

SR=44100


def read(path):
    x,sr=sf.read(path,always_2d=True,dtype="float32")
    if sr!=SR or x.shape[1]!=2 or not np.isfinite(x).all():raise ValueError(f"Invalid audio at {path}")
    return x


def mel_power(x, size):
    rate=16000;hop=320
    f=np.fft.rfftfreq(size,1/rate)
    mel=lambda hz:2595*np.log10(1+hz/700)
    edges=700*(10**(np.linspace(mel(30),mel(7800),50)/2595)-1)
    bank=np.stack([np.maximum(0,np.minimum((f-lo)/(mid-lo),(hi-f)/(hi-mid)))
                   for lo,mid,hi in zip(edges,edges[1:],edges[2:])]).astype("float32")
    bank/=np.maximum(bank.sum(1,keepdims=True),1e-8)
    x=np.pad(x,(size//2,size//2))
    frames=np.lib.stride_tricks.sliding_window_view(x,size)[::hop]
    window=windows.hann(size,sym=False).astype("float32")
    out=[]
    for i in range(0,len(frames),256):
        spectrum=np.abs(rfft(frames[i:i+256]*window,axis=-1))**2
        out.append(spectrum@bank.T)
    return np.vstack(out)


def features(master):
    # A common broadband RMS removes mastering gain. Events keep their release timestamps.
    master=master/max(np.sqrt(np.mean(master**2,dtype="float64")),1e-7)
    mono=soxr.resample(master.mean(1),SR,16000)
    mel=[mel_power(mono,n) for n in (1024,4096)]
    attacks=onset_times(master,SR)
    env=[10*np.log10(max(1e-9,float(np.mean(master[i:i+2*SR]**2)))) for i in range(0,len(master),2*SR)]
    return mel,attacks,np.asarray(env)


def distance(x,y):
    floor=max(float(np.percentile(y,99))*1e-6,1e-9)
    use=(x>floor)|(y>floor)
    return float(np.mean(abs(10*np.log10(np.maximum(x[use],floor)/np.maximum(y[use],floor)))))


def compare(candidate,target):
    cm,ct,ce=candidate;rm,rt,re=target
    f1,_=event_f1(rt,ct,.05)
    corr=np.corrcoef(ce,re)[0,1] if min(ce.std(),re.std())>1e-6 else None
    return {"time_aligned_log_mel_mae_db":round(float(np.mean([distance(x,y) for x,y in zip(cm,rm)])),3),
            "low_attack_f1_50ms":round(float(f1),4) if f1 is not None else None,
            "low_attack_count":len(ct),"reference_low_attack_count":len(rt),
            "two_second_level_correlation":round(float(corr),4) if corr is not None else None}


def pitch_track(stereo, voice):
    rate=12000 if voice else 6000
    x=soxr.resample(stereo.mean(1),SR,rate)
    pitch=parselmouth.Sound(x,rate).to_pitch_cc(time_step=.04,pitch_floor=75 if voice else 28,
                                              pitch_ceiling=750 if voice else 235,voicing_threshold=.48)
    hz=pitch.selected_array["frequency"].copy()
    # Remove quiet separator residue from each stem before comparing its voiced frames.
    power=np.convolve(x[::12]**2,np.ones(31)/31,mode="same")
    level=np.interp(pitch.xs(),np.arange(len(power))*12/rate,power)
    hz[level<max(1e-9,np.percentile(level,90)*.008)]=0
    return hz


def pitch_scores(c,t):
    if len(c)!=len(t):raise ValueError("Pitch timelines differ")
    active=t>0;both=active&(c>0)
    if not np.any(active):return None
    errors=abs(12*np.log2(c[both]/t[both]))
    return {"target_voiced_frames":int(active.sum()),"jointly_voiced_frames":int(both.sum()),
            "within_semitone_on_target_voiced_pct":round(float((errors<=1).sum()/active.sum()*100),2)}


def grade(folder):
    master=read(folder/"target/source.wav")
    reference=features(master)
    identity=compare(reference,reference)
    shifted=np.zeros_like(master)
    delay=round(.37*SR);shifted[delay:]=master[:-delay]
    controls={"identity":identity,"target_delayed_370ms":compare(features(shifted),reference)}
    del shifted
    candidates={}
    for kind in ("reconstruction","stock-rhythm"):
        x=read(folder/"render"/(kind+".wav"))
        if x.shape!=master.shape:raise ValueError(f"{kind} timeline differs from target")
        candidates[kind]=compare(features(x),reference)
    pitch={}
    for role,target in (("vocal","vocals"),("bass","bass")):
        pitch[role]=pitch_scores(pitch_track(read(folder/"render/stems"/(role+".wav")),role=="vocal"),
                                 pitch_track(read(folder/"target/separated"/(target+".wav")),role=="vocal"))
    residual=master.copy()
    for role in ("vocals","bass","other"):residual-=read(folder/"target/separated"/(role+".wav"))
    rt=onset_times(residual,SR)
    ct=onset_times(read(folder/"render/stems/drums.wav"),SR)
    drum_f1,n_matched=event_f1(rt,ct,.05)
    out={"controls":controls,"master_scores":candidates,"stem_scores":pitch,
         "drum_attacks":{"target":len(rt),"candidate":len(ct),"matched_within_50ms":n_matched,
                         "f1":round(float(drum_f1),4) if drum_f1 is not None else None}}
    if identity["time_aligned_log_mel_mae_db"]!=0 or (identity["low_attack_f1_50ms"] not in (1.,None)):
        raise ValueError("Self comparison failed")
    write_json(folder/"scores.json",out)
    return out
