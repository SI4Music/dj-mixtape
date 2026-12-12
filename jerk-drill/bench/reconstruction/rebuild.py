"""Render a release score using original stems, a synthesized kit and oscillators."""
import argparse
import json
from pathlib import Path
import subprocess
import sys

import numpy as np
from scipy.ndimage import gaussian_filter1d
import soundfile as sf
import soxr
from tone import broad_eq

sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from render import drum_kit, GROOVES

SR=44100


def warp(path, speed, semitones):
    filt=f"rubberband=tempo={speed:.7f}:pitch={2**(semitones/12):.8f}:pitchq=quality:channels=together"
    cmd=["ffmpeg","-nostdin","-v","error","-i",str(path),"-af",filt,"-ar",str(SR),
         "-ac","2","-f","f32le","-"]
    return np.frombuffer(subprocess.check_output(cmd),dtype="<f4").reshape(-1,2)


def edit_source(path, score):
    mapping=score["source_map"]
    speed=mapping["global_speed"]
    audio=warp(path,speed,mapping["pitch_semitones"])
    n=score["frames"]
    out=np.zeros((n,2),dtype="float32");weights=np.zeros(n,dtype="float32")
    for span in mapping["spans"]:
        start,end=span["at_s"],span["end_s"]
        left=max(0,round((start-.032)*SR)); right=min(n,round((end+.032)*SR))
        for a in range(left,right,2*SR):
            b=min(right,a+2*SR)
            t=np.arange(a,b)/SR
            original_t=span["original_s"]+(t-start)*span["original_seconds_per_target_second"]
            if span.get("offset_anchors"):
                knots=np.asarray(span["offset_anchors"])
                original_t+=np.interp(t,knots[:,0],knots[:,1])
            pos=original_t*SR/speed
            valid=(pos>=0)&(pos<len(audio)-1)
            idx=np.clip(pos.astype(int),0,len(audio)-2)
            frac=(pos-idx).clip(0,1).astype("float32")[:,None]
            fade=np.ones(len(t))
            if start>0:fade*=np.clip((t-start+.032)/.064,0,1)
            if end<(n/SR)-.001:fade*=np.clip((end+.032-t)/.064,0,1)
            w=(fade*valid).astype("float32")
            out[a:b]+=(audio[idx]*(1-frac)+audio[idx+1]*frac)*w[:,None]
            weights[a:b]+=w
    out/=np.maximum(weights,1e-5)[:,None]
    return out


def add(layer, at, sound, velocity=1.):
    i=round(at*SR)
    if i<0 or i>=len(layer):return
    n=min(len(sound),len(layer)-i)
    layer[i:i+n]+=sound[:n]*velocity


def kit_from_score(palette):
    default=drum_kit(313,{})
    out={}
    for role,key,base in (("kick","kick",.058),("snare","snare",.073),("hat","hats",.035)):
        sound=default[key]
        pitch=np.clip(palette.get("kick_hz",50)/50,.73,1.5) if role=="kick" else 1.
        wave=soxr.resample(sound,48000*pitch,SR).astype("float32")
        t=np.arange(len(wave))/SR
        tail=np.clip(palette.get(role+"_tail_s",base),.018,.22)
        shape=np.exp(np.clip(t*(1/base-1/tail)*.65,-8,1.0)).astype("float32")
        wave*=shape[:,None]
        out[role]=wave/max(np.max(abs(wave)),1e-6)
    return out


def drums_track(n, events, kit):
    out=np.zeros((n,2),dtype="float32")
    for role,notes in events.items():
        gain={"kick":1.,"snare":.72,"hat":.30}[role]
        for at,vel in notes:add(out,at,kit[role],vel*gain)
    return out


def bass_track(n, notes):
    out=np.zeros((n,2),dtype="float32")
    for note in notes:
        length=note["length"]
        t=np.arange(round(length*SR))/SR
        if not len(t):continue
        control=np.asarray(note["pitches"])
        midi=np.interp(t,control[:,0],control[:,1])
        cycle=np.cumsum(440*2**((midi-69)/12))*2*np.pi/SR
        envelope=np.minimum(1,t/.007)*np.minimum(1,(length-t)/.025)*np.exp(-.48*t)
        if note.get("gain_knots"):
            knots=np.asarray(note["gain_knots"])
            envelope*=np.interp(t,knots[:,0],knots[:,1])
        wave=(np.tanh(1.42*(np.sin(cycle)+.15*np.sin(2*cycle)+.042*np.sin(3*cycle)))*envelope).astype("float32")
        add(out,note["at"],wave[:,None],note["velocity"])
    return out


def tonal_layer(n, notes):
    out=np.zeros((n,2),dtype="float32")
    for at,length,pitch,velocity in notes:
        t=np.arange(round((length+.085)*SR))/SR
        fade=np.minimum(1,t/.021)*np.exp(-.78*t)*np.clip(1-(t-length)/.085,0,1)
        angle=2*np.pi*440*2**((pitch-69)/12)*t
        channels=[]
        for detune in (.9991,1.0009):
            a=angle*detune
            channels.append((np.sin(a)+.27*np.sin(2*a)+.10*np.sin(3*a))*fade)
        add(out,at,np.column_stack(channels).astype("float32"),velocity)
    return out


def level_curve(stereo, step):
    hop=round(step*SR)
    return np.asarray([10*np.log10(max(1e-12,float(np.mean(stereo[i:i+hop]**2))))
                       for i in range(0,len(stereo),hop)])


def apply_mix(x, profile, step):
    x=broad_eq(x,profile,SR)
    mid=x.mean(1)
    side=(x[:,0]-x[:,1])*.5
    width=10*np.log10((float(np.mean(side**2))+1e-12)/(float(np.mean(mid**2))+1e-12))
    side*=10**(np.clip(profile["side_mid_db"]-width,-10,8)/20)
    x[:,0],x[:,1]=mid+side,mid-side
    actual=level_curve(x,step)
    target=np.asarray(profile["rms_db"])
    if len(actual)!=len(target):raise ValueError("Automation and audio durations differ")
    audible=(target>max(-65,float(np.percentile(target,90))-26)) & (actual>-75)
    if not np.any(audible):return x*0
    delta=target-actual
    common=np.median(delta[audible])
    changes=np.where(target<-61,np.clip(delta,common-45,common+4),np.clip(delta,common-16,common+10))
    changes=gaussian_filter1d(changes,.53)
    frames=(np.arange(len(changes))+.5)*step*SR
    for i in range(0,len(x),2*SR):
        j=min(len(x),i+2*SR)
        gain=np.interp(np.arange(i,j),frames,changes)
        x[i:j]*=(10**(gain/20)).astype("float32")[:,None]
    return x


def stock_score(score):
    presets=json.loads(GROOVES.read_text())
    order=("bounce-a","bounce-b","bounce-a","turnaround")
    # Schema 1 is the immutable historical baseline. New controls share a tempo.
    grid=score.get("rhythm_grid")
    if not grid and score.get("schema",1)>=2:
        # Sparse material has no defensible fixed control clock. Keep a labelled
        # identity control instead of quietly introducing another tempo.
        return score["drums"],score["bass_notes"]
    beat=60/(grid["bpm"] if grid else 148)
    downbeat=grid["downbeat_s"] if grid else 0.
    events={k:[] for k in ("kick","snare","hat")}; notes=[]
    reference=score["bass_notes"]
    times=np.array([k["at"] for k in reference]); last=33.
    for bar in range(int(np.ceil(score["frames"]/SR/(beat*4)))):
        start=downbeat+bar*4*beat
        if start>=score["frames"]/SR:break
        pitches=[k["pitches"][0][1] for k in reference[np.searchsorted(times,start):np.searchsorted(times,start+4*beat)]]
        if pitches:last=float(np.median(pitches))
        pat=presets[order[bar%4]]
        for role,src in (("kick","kick"),("snare","snare"),("hat","hats")):
            for pos,vel,*offset in pat[src]:
                events[role].append([start+pos*beat+(offset[0]/1000 if offset else 0),vel])
        for pos,length,interval,vel,*slide in pat["bass"]:
            end=last+interval+(slide[0] if slide else 0)
            notes.append({"at":start+pos*beat,"length":length*beat,"velocity":vel,
                          "pitches":[[0,last+interval],[length*beat*.75,last+interval],[length*beat,end]]})
    return events,notes


def write_master(path, mixed):
    if not np.isfinite(mixed).all() or np.max(abs(mixed))<1e-6:raise ValueError("Invalid master")
    gain=min(.80/np.max(np.abs(mixed)),4.)
    sf.write(path,mixed*gain,SR,subtype="PCM_24")


def rebuild(original, score, destination):
    if score["sample_rate"]!=SR:raise ValueError("Unsupported score sample rate")
    n=score["frames"]; step=score["automation_step_s"]
    destination.mkdir(parents=True,exist_ok=True)
    stems=destination/"stems";stems.mkdir(exist_ok=True)
    vocal=apply_mix(edit_source(original/"vocals.wav",score),score["mix"]["vocal"],step)
    music=edit_source(original/"other.wav",score)
    mode=score.get("harmony_mode","archive")
    if mode not in ("original-only","reviewed","archive"):
        raise ValueError("Unknown accompaniment mode")
    if mode=="reviewed" and "reviewed_notes" not in score:
        raise ValueError("Add reviewed_notes to the score")
    notes=score["harmony_notes"] if mode=="archive" else score.get("reviewed_notes",[]) if mode=="reviewed" else []
    tones=tonal_layer(n,notes)
    for track in (music,tones):
        scale=np.sqrt(np.mean(track**2,dtype="float64"))
        if scale>1e-5:track/=scale
    music=apply_mix(.70*music+.36*tones,score["mix"]["music"],step)
    del tones
    sf.write(stems/"vocal.wav",vocal,SR,subtype="FLOAT")
    sf.write(stems/"music.wav",music,SR,subtype="FLOAT")
    fixed=vocal+music
    del vocal,music
    kit=kit_from_score(score["kit"])
    for label,(events,notes) in (("reconstruction",(score["drums"],score["bass_notes"])),
                                 ("stock-rhythm",stock_score(score))):
        drums=apply_mix(drums_track(n,events,kit),score["mix"]["drums"],step)
        bass=apply_mix(bass_track(n,notes),score["mix"]["bass"],step)
        if label=="reconstruction":
            sf.write(stems/"drums.wav",drums,SR,subtype="FLOAT")
            sf.write(stems/"bass.wav",bass,SR,subtype="FLOAT")
        write_master(destination/(label+".wav"),fixed+drums+bass)
        del drums,bass


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--original-stems",type=Path,required=True)
    parser.add_argument("--score",type=Path,required=True)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    rebuild(args.original_stems,json.loads(args.score.read_text()),args.out)
