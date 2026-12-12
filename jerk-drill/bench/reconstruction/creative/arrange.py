"""Write two treatments on one song timeline. Only this analysis step opens the reference."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d

from phrases import SR, band_frames, chord_at, dbmean, decode

# Dates and letters are unnecessary for the score. Times identify the edition.
# Beat offsets name an entrance. A pattern supplies intervals in chord tones.
SCENES = [
    ("First entrance", 19.63, 1.5, 6, "seed", [0], [1.5], -8),
    ("First reply", 37.09, 2, 6, "two-note", [2,1], [0,.75], -6.8),
    ("Before the break", 52.36, 2, 6, "rim", [], [], -6.5),
    ("Vocal break", 72.00, 1.5, 8, "space", [1], [0], -8),
    ("Middle turnaround", 91.63, 2, 6, "reverse", [1,2], [0,1.25], -7),
    ("Glass answer", 109.09, 5.25, 8, "statement", [2,1,0], [0,.75,1.5], -4),
    ("Second ending", 117.81, 2, 7, "fragment", [1,0], [0,.5], -5.5),
    ("Offbeat reprise", 144.00, 2, 7, "inversion", [0,1,2], [0,.5,1.25], -6),
    ("Bridge", 161.45, 3, 8, "space", [1], [0], -9),
    ("Last return", 176.72, 3, 8, "statement", [2,1,0], [0,.75,1.5], -5),
    ("Final tag", 187.63, 2, 7, "resolve", [1,0], [0,1.5], -6),
]
PITCH_CLASSES = {"C":0,"C#":1,"D":2,"D#":3,"E":4,"F":5,"F#":6,"G":7,"G#":8,"A":9,"A#":10,"B":11}


def bed_bands(mix, vocal):
    x = decode(mix, SR, 2)
    v = decode(vocal, SR, 2)
    if abs(len(v)-len(x)) > 2:
        raise ValueError("Vocal estimate must be aligned to the complete edition")
    n = min(len(x),len(v))
    return band_frames(x[:n]-v[:n]), band_frames(v[:n]), band_frames(x[:n])


def gains_for_scene(target, previous, t, beat, pre, post):
    times = np.arange(-pre,post+.01,.25)*beat+t
    output = {}
    for band, limits, strength in (("low",(-16,3),.86),("mid",(-7,2),.55),("air",(-10,4),.69)):
        def level(arr, at): return dbmean(arr[band],at-.125*beat,at+.125*beat)
        context = np.r_[np.arange(t-(pre+6)*beat,t-(pre+1)*beat,beat/2),np.arange(t+(post+1)*beat,t+(post+5)*beat,beat/2)]
        bias = np.median([level(target,n)-level(previous,n) for n in context])
        delta = np.array([level(target,n)-level(previous,n)-bias for n in times])
        gain = np.clip(gaussian_filter1d(delta * strength,.5), *limits)
        gain[[0,-1]]=0.
        output[band]=np.round(gain,2).tolist()
    return dict(times=np.round(times,4).tolist(),gain_db=output)


def triad(chord):
    if ":" not in chord:
        return []
    letter,quality=chord.split(":")
    if letter not in PITCH_CLASSES or quality not in ("min","maj"):
        return []
    bass=60+PITCH_CLASSES[letter]
    if bass<65: bass+=12
    return [bass,bass+(3 if quality=="min" else 4),bass+7]


def choose_answer(t, beat, offsets, v, form):
    # Preserve the internal rhythm. Move the whole answer among musically
    # available subdivisions, using only the preceding version's vocal stem.
    options = [0.5,1.0,1.5,2.0,2.5,3.0]
    if form=="space": options=[3.5,4,4.5,5]
    if form=="inversion": options=[.75,1.75,2.75]
    return min(options, key=lambda shift: np.mean(
        [dbmean(v["mid"],t+(shift+d)*beat,t+(shift+d+.39)*beat) for d in offsets]))


def sheet_notes(directory, stem="vocal"):
    start=json.loads((directory/"inference.json").read_text())["absolute_start_s"]
    notes=np.atleast_2d(np.loadtxt(directory/("melody_"+stem+".lab")))
    return [(start+a,start+b,int(n)) for a,b,n in notes]


def centre_motif(lead):
    phrase=[]
    for start,end,note in lead:
        if start < 114.65 or start > 115.68: continue
        pitch=note%12
        if not phrase or phrase[-1]!=pitch: phrase.append(pitch)
    for i in range(len(phrase)-2):
        if phrase[i:i+3]==[0,10,7]:
            return [72,70,67]
    raise ValueError("The checked descending vocal figure is missing from the supplied edition")


def cross_checked_gaps(gaps, voices, bounds=(115.9,117.8)):
    result=[]
    for g in gaps:
        a,b=g["usable_after_s"],g["usable_before_s"]
        if not bounds[0]<a<bounds[1]: continue
        # Both SheetSage2 estimates and the MDX level estimate must allow the note.
        allowed=[(a,b)]
        for l,r,_ in voices:
            allowed=[part for x,y in allowed for part in ((x,min(y,l)),(max(x,r),y)) if part[1]-part[0]>.07]
        if allowed: result.append(max(allowed,key=lambda x:x[1]-x[0]))
    return result


def make_score(r, p, v, mix, rn, pn, target_lead, previous_lead, gaps, instrumental, late_lead):
    downbeats = [t for t,n in rn["beats"] if n==1]
    beats = np.array([t for t,_ in rn["beats"]])
    result=[]
    for label, approx, pre, post, form, degrees, offsets, level in SCENES:
        t=min(downbeats,key=lambda n:abs(n-approx))
        beat=float(np.median(np.diff(beats[np.abs(beats-t)<2.8])))
        entry=choose_answer(t,beat,offsets,v,form) if offsets else 0
        envelopes=gains_for_scene(r,p,t,beat,pre,post)
        if label=="Last return":
            # The pilot deepened a drop that the previous recording already
            # captured. Keep its backing intact and audition the answer alone.
            envelopes["gain_db"]={k:[0.0]*len(envelopes["times"]) for k in envelopes["gain_db"]}
        events=[]
        def add(kind, at, gain, pan, midi=None, echo=False,stop=None):
            local = dbmean(mix["mid"],t-1.5*beat,t+4*beat)
            # A bounded level relative to the prior mix keeps entries audible in
            # busy passages without turning a quiet break into a loud new hit.
            target_db=float(np.clip(local+gain,-43,-19))
            events.append(dict(sound=kind,at=round(at,4),rms_db=round(target_db,2),pan=pan,midi=midi,echo=echo,stop=round(stop,4) if stop else None))
        if form in ("reverse","statement","inversion"):
            add("air-pickup",t-.296,-9,-.32)
        if form in ("rim","resolve"):
            add("rim-answer",t-.25*beat+.012,-6,.27)
            add("rim-answer",t+1.50*beat+.016,-10,-.24)
        if form in ("rim","inversion","statement"):
            add("shutter",t+3.5*beat,-10,.46)
        source_chord=chord_at(pn,t+.6*beat)
        target_chord=chord_at(rn,t+.6*beat)
        if label=="Glass answer":
            motif=centre_motif(previous_lead)
            first=min(start for start,_,_ in target_lead+previous_lead if 108.5<start<110)
            entry=-2.5
            for i,(position,note) in enumerate(zip((-2.50,-1.65,-.80),motif)):
                add("glass-a4",t+position*beat,level-i*.8,[-.35,.30,-.12][i],note,False,first-.035)
            # Leave the incoming sung run exposed to its first genuine gap.
            events[:]=[e for e in events if e["at"]<first]
            for event in events:
                event["stop"]=round(first-.035,4)
        elif label=="Second ending":
            windows=cross_checked_gaps(gaps,target_lead+previous_lead)
            if len(windows)!=2: raise ValueError("Review the changing vocal estimates before printing the answer")
            for i,(a,b) in enumerate(windows):
                add("glass-a4",a+.008,level-i*.7,[.27,-.30][i],[70,67][i],False,b-.008)
            entry=round((windows[0][0]-t)/beat,3)
        elif label=="Offbeat reprise":
            # At the chorus return both stem estimates stay active. A single
            # short response fits the shared later rest over B-flat major.
            windows=cross_checked_gaps(gaps,late_lead,(146.5,146.96))
            if len(windows)!=1: raise ValueError("Review the second chorus gap")
            a,b=windows[0]
            events.clear()
            add("yue/latent-085",a+.009,-4.5,.28,74,False,b-.009)
            entry=round((a-t)/beat,3)
        else:
            for i,(degree,offset) in enumerate(zip(degrees,offsets)):
                at=t+(entry+offset)*beat
                chord=chord_at(pn,at+.05)
                pitches=triad(chord)
                if not pitches: continue
                note=pitches[degree]
                if form=="resolve" and i==len(degrees)-1: note-=12
                if form=="space": note-=12
                # Author the main answer against both the sung lead and current
                # harmony. The current bed owns tuning when the two estimates differ.
                sound="rave-bow-a4" if label in ("Vocal break","Final tag") else "glass-a4"
                if label=="Last return" and i>0:
                    sound="yue/latent-085"
                add(sound,at,level-(1.3*i),[-.36,.32,-.15][i%3],int(note),i==len(degrees)-1)
        result.append(dict(name=label,form=form,anchor=t,beat=round(beat,4),
                           release_chord=target_chord,previous_chord=source_chord,
                           answer_after_beats=entry,control=envelopes,events=events))
    line=[]
    for i,(a,b,n) in enumerate(instrumental):
        if not 99.24 <= a < 109.05: continue
        support=dbmean(mix["mid"],a-.3,a+.3)
        line.append(dict(at=round(a,4),stop=round(b-.014,4),midi=n,sound="rave-reed-a4",
                         rms_db=round(float(np.clip(support-3.1+(.8 if i%4==0 else 0),-34,-17)),2),
                         pan=[-.15,.08,.19,-.03][i%4],echo=False))
    return {"schema":1,"song":"Thương Nhau Đến Thế","sample_rate":44100,
            "transcribed_line":line,"creative_line_ends_before":106.89,
            "motif_midi":centre_motif(previous_lead),"source_of_motif":"Previous reconstruction's SheetSage2 vocal line at 114.65–115.68 s, voiced as C5, B-flat4 and G4",
            "vocal_gaps":cross_checked_gaps(gaps,target_lead+previous_lead),
            "late_vocal_gap":cross_checked_gaps(gaps,late_lead,(146.5,146.96)),"scenes":result}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("release","previous","release-vocal","previous-vocal","analysis","passages","out"):
        parser.add_argument("--"+name,type=Path,required=True)
    a=parser.parse_args()
    r,_,_=bed_bands(a.release,a.release_vocal)
    p,v,mix=bed_bands(a.previous,a.previous_vocal)
    models=[json.loads((a.analysis/(name+"-music.json")).read_text()) for name in ("release","previous")]
    leads=[sheet_notes(a.passages/(label+"-99")) for label in ("target","baseline")]
    v8_gaps,release_gaps=[json.loads((a.analysis/(name+"-gaps.json")).read_text())["gaps"] for name in ("revised","release")]
    gaps=[dict(usable_after_s=max(i["usable_after_s"],j["usable_after_s"]),usable_before_s=min(i["usable_before_s"],j["usable_before_s"]))
          for i in v8_gaps for j in release_gaps if min(i["usable_before_s"],j["usable_before_s"])-max(i["usable_after_s"],j["usable_after_s"])>.09]
    line=sheet_notes(a.passages/"target-99","instrumental")
    late=sheet_notes(a.passages/"target-138")
    score=make_score(r,p,v,mix,*models,*leads,gaps,line,late)
    a.out.write_text(json.dumps(score,ensure_ascii=False,indent=2)+"\n")


if __name__=="__main__":
    main()
