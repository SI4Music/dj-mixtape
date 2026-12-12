"""Transcribe reference stems into notes, hits, coarse mix automation and source edits."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import parselmouth
import soundfile as sf
import soxr
from scipy.ndimage import gaussian_filter1d, median_filter, percentile_filter
from scipy.signal import butter, find_peaks, sosfilt, stft, welch

from align import map_performance
from tone import broad_shape
from drum_roles import detect, score_grid

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent_eval"))
from support import write_json

RATE = 44100
AUTOMATION_S = .5


def read(path):
    data, rate = sf.read(path, dtype="float32", always_2d=True)
    if rate != RATE or data.shape[1] != 2 or not np.all(np.isfinite(data)):
        raise ValueError(f"Expected finite stereo input at {RATE} Hz: {path}")
    return data


def power_db(p):
    return 10*np.log10(np.maximum(p, 1e-12))


def frame_power(x, hop):
    n = len(x)
    if n % hop:
        x = np.pad(x, ((0,hop-n%hop), *((0,0) for _ in x.shape[1:])))
    return np.mean(x.reshape((-1,hop)+x.shape[1:])**2, axis=1)


def mix_profile(x):
    hop = round(AUTOMATION_S*RATE)
    mid = x.mean(axis=1)
    side = .5*(x[:,0]-x[:,1])
    mid_power, side_power = frame_power(mid,hop), frame_power(side,hop)
    level = np.maximum(-78, power_db(mid_power+side_power))
    return {"rms_db":np.round(level.astype(float),1).tolist(),
            "octave_band_db":np.round(broad_shape(x,RATE),2).tolist(),
            "side_mid_db":round(float(np.clip(power_db(side_power.mean())-power_db(mid_power.mean()),-45,6)),2)}


def extract_drums(drums):
    mono = drums.mean(axis=1)
    hop = round(.005*RATE)
    timings, palette = {}, {}
    for name, lo, hi, distance in (("kick",42,155,.098),("snare",180,3000,.105),("hat",5400,14500,.043)):
        band = sosfilt(butter(3,(lo,hi),fs=RATE,btype="bandpass",output="sos"),mono).astype("float32")
        rms = np.sqrt(frame_power(band,hop))
        floor = percentile_filter(rms,25,size=47)
        smooth = gaussian_filter1d(rms, .9)
        lag = np.r_[np.zeros(5),smooth[:-5]]
        novelty = np.maximum(0, smooth-.50*lag-.50*floor)
        q = max(float(np.percentile(novelty,97)),1e-7)
        peaks,_ = find_peaks(novelty,distance=max(1,round(distance*RATE/hop)),
                             prominence=q*(.22 if name=="hat" else .31),height=q*.25)
        if float(np.max(rms)) < 2e-5:
            peaks = np.array([],dtype=int)
        ceiling=max(1e-6,float(np.percentile(rms[peaks],92))) if len(peaks) else 1.
        events=[]
        for k in peaks:
            onset=k
            while onset>max(k-7,0) and smooth[onset-1]>.23*smooth[k] and smooth[onset-1]<=1.025*smooth[onset]:
                onset-=1
            events.append([round(onset*hop/RATE,4),round(float(np.clip(rms[k]/ceiling,.09,1.25)),3)])
        timings[name]=events
        if len(peaks):
            tails=[]
            for k in peaks:
                cut=np.flatnonzero(smooth[k+1:k+45]<.30*smooth[k])
                if len(cut):tails.append((cut[0]+1)*hop/RATE)
            palette[name+"_tail_s"]=round(float(np.median(tails)),4) if tails else distance
        if name=="kick":
            freq,powr=welch(band,fs=RATE,nperseg=8192)
            selected=(freq>=38)&(freq<=100)
            palette["kick_hz"]=round(float(freq[selected][np.argmax(powr[selected])]),1)
    return timings,palette


def bass_notes(audio):
    sr, step = 6000, .02
    mono=soxr.resample(audio.mean(axis=1),RATE,sr)
    pitch=parselmouth.Sound(mono,sr).to_pitch_ac(time_step=step,pitch_floor=28,pitch_ceiling=235,
                                                voicing_threshold=.38)
    hz=pitch.selected_array["frequency"]
    times=pitch.xs()
    rms=np.sqrt(frame_power(mono,round(step*sr)))
    amp=np.interp(times,(np.arange(len(rms))+.5)*step,rms)
    active=(hz>0)&(amp>max(np.percentile(amp,90)*.06,2e-5))
    midi=np.zeros(len(hz))
    midi[active]=69+12*np.log2(hz[active]/440)
    if not np.any(active): return []
    midi=np.interp(np.arange(len(hz)),np.flatnonzero(active),midi[active])
    midi=median_filter(midi,size=3)
    attack=np.diff(power_db(amp**2),prepend=power_db(amp[0]**2))>5
    split=np.flatnonzero((active[1:]!=active[:-1]) |
                         ((abs(np.diff(midi))>2.6) & active[1:]) | (attack[1:] & active[1:]))+1
    edges=np.r_[0,split,len(hz)]
    upper=max(np.percentile(amp[active],92),1e-6)
    notes=[]
    for a,b in zip(edges,edges[1:]):
        if not active[a] or b-a<2: continue
        t=max(0,times[a]-.5*step); length=(b-a)*step
        indices=np.unique(np.r_[np.arange(a,b,4),b-1])
        points=[[round(float(times[k]-times[a]),3),round(float(midi[k]*2)/2,1)] for k in indices]
        notes.append({"at":round(float(t),4),"length":round(float(length),4),"pitches":points,
                      "velocity":round(float(np.clip(np.mean(amp[a:b])/upper,.04,1.4)),3)})
    return notes


def annotate_dynamics(audio,notes):
    """Estimate the attack and tail of each bass note as a few relative gain knots."""
    hop=round(.01*RATE)
    p=frame_power(audio,hop).mean(axis=1)
    level=np.sqrt(gaussian_filter1d(p,1.45))
    centres=(np.arange(len(level))+.5)*hop/RATE
    for note in notes:
        d=note["length"]
        if d<.085:
            continue
        times=np.unique(np.round(np.r_[.015,.05,np.arange(.105,d-.015,.075),d-.012],3))
        a=np.interp(note["at"]+times,centres,level)
        reference=max(1e-6,float(np.mean(a)))
        relative=np.clip(a/reference,.06,2.3)
        note["gain_knots"]=[[float(t),round(float(g),3)] for t,g in zip(times,relative)]


def harmonic_notes(audio):
    sr, hop = 12000, 720
    mono=soxr.resample(audio.mean(axis=1), RATE,sr)
    f,_,z=stft(mono,sr,nperseg=4096,noverlap=4096-hop)
    mag=np.abs(z)
    pitches=np.arange(47,89)
    fundamental=440*2**((pitches-69)/12)
    score=np.zeros((len(pitches),mag.shape[1]),dtype="float32")
    for harmonic,weight in ((1,1.),(2,.34),(3,.18)):
        bins=np.rint(fundamental*harmonic/(f[1]-f[0])).astype(int)
        score+=weight*np.maximum(0,mag[bins]-.25*(mag[bins-3]+mag[bins+3]))
    ceiling=max(np.percentile(score.max(0),93),1e-7)
    picked=np.zeros(score.shape,dtype=bool)
    for i, frame in enumerate(score.T):
        top=frame.max()
        if top<.08*ceiling: continue
        used=[]
        for j in np.argsort(frame)[::-1]:
            if frame[j]<max(.28*top,.06*ceiling) or len(used)==3: break
            if all(abs(j-k)>2 and abs(j-k)!=12 for k in used):
                used.append(j);picked[j,i]=True
    notes=[]
    for j,seq in enumerate(picked):
        edges=np.flatnonzero(np.diff(np.r_[False,seq,False].astype(int)))
        for a,b in zip(edges[::2],edges[1::2]):
            if b-a>=3:
                notes.append([round(a*hop/sr,3),round((b-a)*hop/sr,3),int(pitches[j]),
                              round(float(min(1.1,score[j,a:b].mean()/ceiling)),3)])
    return sorted(notes)


def analyze(folder, legacy=False):
    orig=folder/"original"; ref=folder/"target"
    lead=read(ref/"separated/vocals.wav")
    alignment=map_performance(read(orig/"separated/vocals.wav"),lead,RATE)
    master=read(ref/"source.wav")
    drums=master-lead
    profiles={"vocal":mix_profile(lead)}
    del lead
    bass=read(ref/"separated/bass.wav")
    drums-=bass
    profiles["bass"]=mix_profile(bass)
    notes=bass_notes(bass)
    if not legacy:
        annotate_dynamics(bass,notes)
    del bass
    music=read(ref/"separated/other.wav")
    drums-=music
    profiles["music"]=mix_profile(music)
    harmony=harmonic_notes(music)
    del music
    direct=ref/"separated/drums.wav"
    isolated=not legacy and direct.is_file()
    if isolated:
        drums=read(direct)
        if len(drums)!=len(master):
            raise ValueError("Drum estimate length differs from release")
    profiles["drums"]=mix_profile(drums)
    hits,kit=extract_drums(drums)
    score={"schema":1,"case_id":folder.name,"sample_rate":RATE,"frames":len(master),
           "original_sha256":json.loads((orig/"input.json").read_text())["sha256"],
           "target_sha256":json.loads((ref/"input.json").read_text())["sha256"],
           "source_map":alignment,"drums":hits,"kit":kit,"bass_notes":notes,"harmony_notes":harmony,
           "automation_step_s":AUTOMATION_S,"mix":profiles}
    if not legacy:
        proposals=detect(drums)
        clock=score_grid(proposals,ref/"grid.json")
        score.update(schema=2, drums=proposals, alternative_band_peaks=hits,
                     drum_method="multi-label-v1", rhythm_grid=clock,
                     drum_source="direct" if isolated else "residual",
                     harmony_mode="original-only")
        if clock is None:
            score["rhythm_grid"]=score_grid(hits,ref/"grid.json")
    write_json(folder/"score.json",score)
    return score


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("case_folder",type=Path)
    p.add_argument("--legacy",action="store_true",help="Replay the archived band-peak analysis")
    a=p.parse_args()
    analyze(a.case_folder,legacy=a.legacy)
