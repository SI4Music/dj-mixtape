"""Stress-test the frozen detectors with known electronic hits mixed under a real vocal."""
import argparse
from pathlib import Path
import numpy as np
from scipy.io import wavfile
from calibrate import electronic, trim, detect, extract_drums, decode, match, times, table, RATE
from drum_roles import NAMES


def overlay(kits,source,destination):
    base=decode(source/"vocal.wav")+decode(source/"music.wav")
    full=[]
    for k in range(16,24):
        audio,events=electronic(kits,k)
        backing=base[(k-16)*len(audio):(k-15)*len(audio)]
        audio*=np.sqrt(np.mean(backing**2)/np.mean(audio**2))*10**(-5/20)
        full.append(backing+audio)
    master=np.vstack(full)
    wavfile.write(destination,RATE,(master*(.84/abs(master).max())).astype("float32"))


def evaluate(kits,drums,dest):
    full=decode(drums)
    rows=[]
    assert len(full)==8*24*RATE
    for k in range(16,24):
        _,gold=electronic(kits,k)
        x = full[(k-16)*24*RATE:(k-15)*24*RATE]
        for method,guesses in [("old",extract_drums(x)[0]),("roles",detect(x))]:
            estimated=times(guesses)
            for name in NAMES:
                for ms in (20,50):
                    q=match(trim(gold[name],24),trim(estimated[name],24),ms/1000)
                    rows.append(dict(case=k,version=method,role=name,ms=ms,**q))
    table(dest/"separation-by-track.csv",rows)
    for method in ("old","roles"):
        for name in NAMES:
            selected = [r for r in rows if r["version"]==method and r["role"]==name and r["ms"]==20]
            a,b,h=[sum(r[k] for r in selected) for k in ("n_reference","n_predicted","hits")]
            print(method,name,a,b,h,round(2*h/(a+b),4))


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--kits",type=Path,required=True)
    p.add_argument("--source",type=Path)
    p.add_argument("--drums",type=Path)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if a.source:
        overlay(a.kits,a.source,a.out)
    else:
        evaluate(a.kits,a.drums,a.out)
