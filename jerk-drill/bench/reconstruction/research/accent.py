"""Exploratory check of accent ordering using independent MIDI velocities and same-time foils."""
import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import mido
import numpy as np
from scipy.stats import spearmanr

from audio_common import SR,RATE,db,decode,match,mono8,table
from evaluation import power_grid
from experiment import sources
from kick_meter import Meter,bass_challenge
from controls import lowpass


def notes(path):
    times=[];vel=[];now=0
    for msg in mido.MidiFile(path):
        now+=msg.time
        if msg.type=='note_on' and msg.note in (35,36) and msg.velocity>0:
            times.append(now);vel.append(msg.velocity)
    return np.array(times),np.array(vel)


def attacks(mono,times):
    power=power_grid(mono)[:,:3].sum(axis=1)
    values=[]
    for t in (times*100).round().astype(int):
        a=power[t+1:t+7].mean();prev=power[t-7:t-1].mean()
        values.append(float(db(max(.05*a,a-.55*prev,1e-12))))
    return np.asarray(values)


def rank_metric(times,r,o,threshold,windows):
    idx=np.arange(len(times)-1)
    keep=(np.diff(times)>=.16)&(np.diff(times)<=1.20)&(abs(np.diff(r))>=threshold)
    allowed=np.zeros(len(idx),bool)
    for a,b in windows:allowed|=(times[idx]>=a+.1)&(times[idx+1]<b-.2)
    use=keep&allowed
    a,b=np.diff(r)[use],np.diff(o)[use]
    n=len(a);right=int(np.sum(np.sign(a)==np.sign(b)))
    return n,right,round(right/n,4) if n else None


def kit(corpus,out,meter):
    material=json.loads((corpus/'manifest.json').read_text())['episodes']
    rows=[]
    for it in material:
        if it['role']!='test':continue
        d=corpus/it['local_id'];s=decode(d/'kit.wav');x=mono8(s);dur=len(x)/RATE
        t,v=notes(d/'events.mid');keep=(t>.12)&(t<dur-.2);t,v=t[keep],v[keep]
        low=mono8(lowpass(s,210));bed=bass_challenge(len(x),int(it['local_id'][:8],16),np.sqrt(np.mean(x**2))*.95)
        delta=np.zeros(len(x),'float32')
        # Change attack amplitude according to MIDI velocity without moving any note.
        for tt,vv in zip(t,v):
            a=round(tt*RATE);n=min(round(.095*RATE),len(x)-a)
            z=np.arange(n)/RATE
            w=np.interp(z,[0,.007,.052,.094],[0,1,1,0])
            cut_db=float(np.clip((np.median(v)-int(vv))*.55,-10,10))
            delta[a:a+n]+=(low[a:a+n]*(10**(cut_db/20)-1)*w).astype('float32')
        for case,base in [('original_kit',x),('kit_with_bass',x+bed),('same_times_inverted_accents',x+delta)]:
            lev=attacks(base,t);n,right,ratio=rank_metric(t,v.astype(float),lev,10,[(0,dur)])
            y=meter.detect(base);y=y[(y>.12)&(y<dur-.2)]
            rows.append(dict(performance=it['id'],condition=case,eligible_pairs=n,correct_pairs=right,
                             louder_hit_accuracy=ratio,velocity_spearman=round(float(spearmanr(v,lev).statistic),4),
                             labelled_onset_f1_20ms=match(t,y,.020)['f1']))
    table(out/'midi-accent-controls.csv',rows)


def release(task):
    room,work,model,row,suite=task
    meter=Meter(json.loads(model.read_text()));case=row['case_id'];folder=work/suite/case
    target,base,_=sources(room,row,suite)
    receipt=json.loads((folder/'receipt.json').read_text());chosen=receipt['decisions'][0]['picked']
    ref=mono8(decode(target))
    times=meter.detect(ref);dur=len(ref)/RATE;times=times[(times>.12)&(times<dur-.2)]
    levels=attacks(ref,times)
    wins=[(i*10.,(i+1)*10.) for i in range(1,int(dur//10),2)]
    rows=[]
    for phase,path in [('earlier',base),('policy',folder/(chosen+'.wav'))]:
        x=mono8(decode(path))
        n,right,ratio=rank_metric(times,levels,attacks(x,times),3,wins)
        rows.append(dict(suite=suite,case_id=case,song=row['song'],split=row['catalogue_split'],phase=phase,
                         eligible_pairs=n,correct_pairs=right,relative_accent_agreement=ratio))
    return rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','model','corpus','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();kit(a.corpus,a.out,Meter(json.loads(a.model.read_text())))
    with (a.room/'full-recordings.csv').open() as stream:items=list(csv.DictReader(stream))
    tasks=[(a.room,a.work,a.model,row,s) for row in items for s in
           (['release-reconstruction','current-vpop'] if row['source_genre']=='V-pop' else ['release-reconstruction'])]
    with ProcessPoolExecutor(max_workers=2) as pool:data=list(pool.map(release,tasks))
    table(a.out/'release-accents.csv',[r for group in data for r in group])
