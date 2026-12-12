"""Write a new 110 BPM session for db-731eb26433. Bar and sixteenth indices start at 0."""
from pathlib import Path
import argparse
import json

BEAT = 60/110
BAR = 4*BEAT
HOOK = [32,34,31,24]
SOLO = [32,32,31,31,29,34,27,27,32,32,31,31,29,31,24,24]
SWITCHES = (16,24,57,65,81)
TONES = {32:[48,55,60,63],34:[50,53,58,62],31:[50,55,58,65],24:[48,55,62,63],
         29:[48,53,56,63],27:[50,55,58,63]}
RESPONSES = [
    [(0,3,72),(3,2,67),(6,3,75),(10,2,72),(12,3,70)],
    [(2,3,68),(6,2,67),(10,3,63)],
    [(0,3,70),(3,2,67),(6,2,74),(9,1,72),(11,3,70)],
    [(1,2,67),(4,3,62),(10,3,65),(14,1,67)],
    [(0,3,68),(3,2,65),(6,4,72),(12,2,68),(14,2,67)],
    [(0,3,65),(4,3,62),(10,2,65),(12,3,70)],
    [(0,4,67),(6,2,70),(9,3,75),(13,2,74)],
    [(0,5,70),(7,2,67),(10,3,63)]
]


def rhythm(style):
    notes=[]
    def hit(role,s,v,**kwargs):
        notes.append(dict(bar=b,slot=s,voice=role,velocity=v,**kwargs))

    for b in range(89):
        if b==0:
            for s in (0,3,4,7,8,10,12,14):
                hit("kick",s,.8 if s%4==0 or s in (10,14) else .43)
                hit("hat",s,.62)
            continue
        if 1<=b<=7:
            hit("sub",0,.265,key=HOOK[(b-1)%4],gate=11,bend=0)
            for s in ([0,3,6,10,14] if b>4 else [4,12]):
                hit("hat",s,.31 if s!=10 else .46)
            continue
        if b in (8,33,49) or 74<=b<81:
            continue
        solo = 34<=b<=48
        root = SOLO[b-34] if solo else HOOK[(b-(82 if b>81 else 50 if b>=50 else 9))%4]
        k = b-(82 if b>81 else 50 if b>=50 else 9)
        if style=="even":
            low=[0,4,8,12]
            sn=[4,12]
            hats=[0,2,4,6,8,10,12,14]
            line=[(s,3,0) for s in low]
        elif solo:
            low = [0,6,10] if b%2==0 else [0,3,8,11]
            sn = [4,12]
            hats = [2,6,10,11,14] if b<42 else [0,2,3,6,9,10,12,14]
            line = [(0,15.7,0)]
            if b in (41,48):
                low=[0,3,6]
                line=[(0,7,0)]
                sn=[4,10,11,12,14]
        elif b in SWITCHES:
            root = 32
            low=[0,3,4,7,8,10,12,14]
            line=[(s,1.43,0) for s in low]
            sn=[4,12]
            hats=[0,3,4,7,8,10,11,12,14,15]
        elif style=="skip":
            low=[0,3,6]
            length={32:2.93,34:2.48,31:2.95,24:3.0}[root]
            line=[(s,length,0) for s in low]
            line+=([(10,5.7,0)],[],[(10,3.9,0),(14,1.93,0)],[])[k%4]
            if root==24:
                line[-1]=(6,5.1,0)
            sn=[4,12]
            hats=[0,3,6,10,11,12,14] if k%4!=3 else [0,3,6,10,12,13,14,15]
            if b in (32,73,88):
                hats=[0,3,6,10,12,13,14,14.5,15]
        else:
            # Hold a pocket open under the sustained syllable, then move the answer.
            low=([0,6,11],[0,3,9,14],[0,6,10],[0,3,7,12])[k%4]
            line=([(0,4.9,0),(6,3,0),(11,3.8,0)],[(0,2,0),(3,4,0),(9,3.9,-2),(14,1.42,0)],
                  [(0,5.6,0),(6,2.3,0),(10,5.55,5)],[(0,2.45,0),(3,3.6,0),(7,3.4,0),(12,2.4,0)])[k%4]
            sn=[4,12] if k%4!=3 else [4,11,13.5]
            hats=([0,2,3,6,9,10,13,14],[0,3,5,7,10,12,14,14.67,15.33],
                  [0,3,6,10,11,12,14],[0,3,6,7,9,11,13,14,15])[k%4]
            if k%8==6:
                hit("rim",8.5,.5,pan=-.25)
            if b in (32,73,88):
                low=low[:2]
                line=line[:2]
                sn=[4]
                hats=[0,3,5,6,10]
        if b in (16,24,57,65,81):
            root=32
        if b==41:
            for s in (8,9,12,13,14,15):
                hit("kick",s,.81 if s%2==0 else .59)
        for s in low:
            hit("kick",s,(1 if s==0 else .89 if s%2==0 else .79)*(.245 if solo else 1))
        for s,d,glide in line:
            shape="hold"
            weight=1 if s==0 else .95 if s==6 else .88
            if solo:
                weight=.247
                shape="octave"
            elif style=="skip" and b not in SWITCHES:
                shape="reply" if s>=10 else "pluck"
                weight=(.56 if s==10 else .37) if s>=10 else 1.18 if root==24 else 1.28
            hit("sub",s,weight,shape=shape,
                gate=d,key=root,bend=glide,octave=solo)
        for s in sn:
            hit("clap",s,(1 if s in (4,12) else .65)*(.68 if solo else 1),
                lag=0 if style=="even" else .005 if s==4 else .009)
        for j,s in enumerate(hats):
            hit("hat",s,(.96 if s in (0,3,6,14) else .70 if s%1==0 else .47)*(.72 if solo else 1),
                lag=.008 if style=="turn" and s%2==1 else 0,pan=(-.16,.18,.04,-.12)[j%4])
        if b in (12,20,28,53,61,69,85):
            hit("rim",14.5,.42,pan=.32)
    return notes


def score():
    melody=[]
    def note(role,bar,s,key,gate,v,pan=0):
        melody.append(dict(voice=role,bar=bar,slot=s,key=key,gate=gate,velocity=v,pan=pan))
    for i,root in enumerate(SOLO):
        for j,key in enumerate(TONES[root]):
            note("keys",34+i,.04*j,key,15.8,.64,(-.56,.38,-.18,.58)[j])
        if i<=10:
            for s,d,key in RESPONSES[i%8]:
                if i==10 and s>=6:
                    break
                note("vowel",34+i,s,key,d,1 if s==0 else .83,(-.18,.17)[i%2])
        if 8<=i<=14:
            for s in ([3,6,10] if i<12 else [6,10]):
                note("pluck",34+i,s,TONES[root][2]+12,1.8,.55,(-.4,.38)[s%2])
    # The published high line informs the response. Keep a low body an octave below.
    lab=Path(__file__).resolve().parents[1]/"reconstruction/creative/models/passages/target-99/melody_instrumental.lab"
    for i,line in enumerate(lab.read_text().splitlines()):
        _,__,key=line.split()
        pos=45*16+8+i*2
        note("lead",pos//16,pos%16,int(key)-12,1.83,.94 if i%4==0 else .77,(-.18,.14)[i%2])
    for b,s,p in [(12,10,67),(18,5,74),(26,5,74),(28,5,72),(53,10,67),(57,6,72),(65,6,72),(85,10,67)]:
        for d,key in [(0,p),(1,p-2)]:
            note("pluck",b,s+d,key,1.45,.42 if d==0 else .29,.26 if d==0 else -.28)
    return dict(case_id="db-731eb26433",bpm=110,key="C minor",meter="4/4",rate=44100,frames=8888405,
                unit="sixteenth",bar_origin=0,sections={"0":"tease","1":"pickup","9":"hook",
                "33":"pivot","34":"vowel solo","42":"answer","50":"return","74":"filter break",
                "81":"roll","82":"last hook","89":"tail"},melody=melody,
                variations={name:rhythm(name) for name in ("skip","turn","even")})


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out",type=Path,required=True)
    p.parse_args().out.write_text(json.dumps(score(),indent=1)+"\n")
