"""Print from a previous original-derived mix, its own stem estimate and isolated instruments."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy import signal
from scipy.io import wavfile

from phrases import decode

SR = 44100


def sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def add_to(total, layer, start):
    end=min(len(total),start+len(layer))
    if end>max(0,start):
        total[max(0,start):end]+=layer[max(0,-start):end-start]


def pan(mono, position):
    angle=(np.clip(position,-1,1)+1)*np.pi/4
    return np.column_stack((np.cos(angle)*mono,np.sin(angle)*mono))*np.sqrt(2)


def note_audio(event, sample, beat, sustain=False):
    source=sample.astype(float)
    if event["midi"] is not None:
        ratio=2**((event["midi"]-69)/12)
        # Plain sample transposition keeps the attack and resonances of this one-shot.
        place=np.arange(0,len(source)-1,ratio)
        if sustain:
            frames=round((event["stop"]-event["at"])*SR)
            place=np.arange(frames)*ratio
            # Sustain the generated reed's pitched waveform between upward
            # zero crossings, then release at the duration in the score.
            crossings=np.flatnonzero((source[:-1]<=0)&(source[1:]>0))
            a=crossings[np.argmin(abs(crossings-.16*SR))]
            b=crossings[np.argmin(abs(crossings-(a+8*SR/440)))]
            if b<=a: raise ValueError("Invalid sustain loop")
            place=np.where(place<b,place,a+(place-a)%(b-a))
        source=np.interp(place,np.arange(len(source)),source)
        if sustain:
            source*=np.linspace(1,.6,len(source))
            tail=min(round(.035*SR),len(source))
            source[-tail:]*=np.linspace(1,0,tail)**2
    active=abs(source)>np.max(np.abs(source))*.02
    gain=10**(event["rms_db"]/20)/max(1e-6,np.sqrt(np.mean(source[active]**2)))
    source*=min(gain,.31/max(np.max(abs(source)),1e-8))
    if event["echo"]:
        taps=[(0,1.,event["pan"]),(.50,.20,-event["pan"]-.08),(.75,.106,event["pan"]*.75)]
    else:
        taps=[(0,1.,event["pan"])]
    layer=np.zeros((len(source)+round(taps[-1][0]*beat*SR),2),np.float32)
    dark=signal.sosfilt(signal.butter(2,(550,3300),btype="bandpass",fs=SR,output="sos"),source) if len(taps)>1 else source
    for delay,level,p in taps:
        add_to(layer,pan(source if delay==0 else dark,p)*level,round(delay*beat*SR))
    if event["stop"] is not None:
        n=max(0,round((event["stop"]-event["at"])*SR))
        layer=layer[:n]
    edge=min(len(layer),round(.012*SR))
    if edge:
        layer[-edge:]*=np.linspace(1,0,edge,dtype=np.float32)[:,None]**2
    return layer


def shape_bed(output, bed, control):
    times=np.array(control["times"])
    first=max(0,round(times[0]*SR));last=min(len(bed),round(times[-1]*SR))
    margin=round(.2*SR)
    start=max(0, first-margin); end=min(len(bed), last+margin)
    local=bed[start:end]
    split=[]
    for hz,side in ((180,"lowpass"),(3100,"highpass")):
        split.append(signal.sosfiltfilt(signal.butter(3,hz,btype=side,fs=SR,output="sos"),local,axis=0).astype(np.float32))
    low,air=split
    samples=np.arange(first,last)/SR
    for band,pcm in (("low",low),("mid",local-low-air),("air",air)):
        db=np.interp(samples,times,control["gain_db"][band])
        gain=(10**(db/20)-1).astype(np.float32)
        output[first:last]+=pcm[first-start:last-start]*gain[:,None]


def render(previous, vocal, folder, score, out):
    mix=decode(previous,SR,2)
    lead=decode(vocal,SR,2)
    if len(mix)!=len(lead): raise ValueError("Stem and mix must have identical frames")
    out.mkdir(exist_ok=True,parents=True)
    bed=mix-lead
    space=mix.copy()
    effects=np.zeros_like(mix)
    straight=np.zeros_like(mix)
    files=sorted({e["sound"] for scene in score["scenes"] for e in scene["events"]}|{e["sound"] for e in score["transcribed_line"]})
    instruments={name:decode(folder/(name+".wav"),SR,1)[:,0] for name in files}
    placements=[]
    for scene in score["scenes"]:
        shape_bed(space,bed,scene["control"])
        for i,e in enumerate(sorted(scene["events"],key=lambda x:x["at"])):
            layer=note_audio(e,instruments[e["sound"]],scene["beat"])
            scheduled=e["at"]
            fixed=scene["anchor"]+i*.5*scene["beat"]
            add_to(effects,layer,round(scheduled*SR))
            add_to(straight,layer,round(fixed*SR))
            placements.append(dict(scene=scene["name"],sound=e["sound"],midi=e["midi"],at=scheduled,straight_at=round(fixed,4),duration=round(len(layer)/SR,4)))
    line=np.zeros_like(mix)
    fragment=np.zeros_like(mix)
    for event in score["transcribed_line"]:
        layer=note_audio(event,instruments[event["sound"]],.545,sustain=True)
        first=round(event["at"]*SR)
        add_to(line,layer,first)
        if event["at"]<score["creative_line_ends_before"]:
            add_to(fragment,layer*.74,first)
    receipt={"inputs":{"previous":sha(previous),"estimated_previous_vocal":sha(vocal),"instruments":{n:sha(folder/(n+".wav")) for n in files}},
             "sr":SR,"frames":len(mix),"placements":placements,"renders":{}}
    for name,arr in (("space",space),("score",space+line),("glass",space+fragment+effects),("straight",space+fragment+straight),("effects",effects),("line",line),("straight-effects",straight)):
        path=out/(name+".wav")
        wavfile.write(path,SR,arr.astype("<f4",copy=False))
        receipt["renders"][name]={"pcm_sha256":hashlib.sha256(arr.tobytes()).hexdigest(),"peak":float(np.max(np.abs(arr))),"file_sha256":sha(path)}
    (out/"print.json").write_text(json.dumps(receipt,indent=2)+"\n")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("previous","vocal","instruments","score","out"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args()
    render(a.previous,a.vocal,a.instruments,json.loads(a.score.read_text()),a.out)


if __name__=="__main__": main()
