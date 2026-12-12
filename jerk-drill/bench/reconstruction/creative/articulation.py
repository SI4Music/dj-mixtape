"""Print three alternatives for a reed whose upper octave activates too often."""
import argparse
import json
from pathlib import Path
import numpy as np
from scipy import signal
from scipy.io import wavfile


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("score","prints","out"):p.add_argument("--"+k,required=True,type=Path)
    a=p.parse_args();a.out.mkdir(exist_ok=True,parents=True)
    rows=json.loads(a.score.read_text())["transcribed_line"]
    rate,base=wavfile.read(a.prints/"space.wav",mmap=True)
    sr,line=wavfile.read(a.prints/"line.wav",mmap=True)
    if rate!=44100 or sr!=rate or base.shape!=line.shape:raise ValueError("Misaligned prints")
    for variant in ("short","fundamental","combined"):
        audio=np.array(base)
        for e in rows:
            first,stop=round(e["at"]*rate),round(e["stop"]*rate)
            sound=line[first:stop].astype(float)
            if variant in {"fundamental","combined"}:
                hz=440*2**((e["midi"]-69)/12)
                # The band is tuned to the written frequency. Keep a dry path
                # through the transient so that it still sounds like the reed.
                root=signal.sosfilt(signal.butter(3,[.84*hz,1.22*hz],btype="bandpass",fs=rate,output="sos"),sound,axis=0)
                root*=min(4.,np.sqrt(np.sum(sound**2)/max(np.sum(root**2),1e-12)))
                sound=.24*sound+.76*root
            if variant in {"short","combined"}:
                sound=sound[:round(len(sound)*.55)]*10**(-4/20)
            length=min(round(.012*rate),len(sound))
            sound[-length:]*=np.linspace(1,0,length)[:,None]**2
            audio[first:first+len(sound)]+=sound.astype(np.float32)
        wavfile.write(a.out/(variant+".wav"),rate,audio)
    print("Printed three full, independent reed articulations",flush=True)
if __name__=="__main__":main()
