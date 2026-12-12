"""Transcribe low-end articulations and replay them against an original-derived master."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import find_peaks, firwin, oaconvolve
import soundfile as sf

from audio_common import SR,RATE,STEP,channels,db,decode,gain_for_ref,mono8,sha

FIT_BANDS=(30,78,205)


def impulses(power):
    amp=np.sqrt(np.maximum(power,0))
    level=(amp[:,0]+amp[:,1]*1.35)
    scale=max(np.percentile(level,90),1e-7)
    prev=np.pad(amp,((6,0),(0,0)),mode='edge')[:-6]
    flux=gaussian_filter1d(np.maximum(amp-prev,0)@np.array([.85,1.30]),.8)
    hits=find_peaks(flux,height=.095*scale,prominence=.058*scale,distance=15)[0]
    return hits[(hits>12)&(hits<len(power)-46)]


def transcribe(base,target,case,label,known_kicks):
    if len(base)!=len(target):raise ValueError('Mismatched decoded timelines')
    factor=gain_for_ref(target,base)
    b,r=[channels(mono8(x),FIT_BANDS) for x in (base,target)]
    r*=factor**2
    guide,played=impulses(r),impulses(b)
    # Release events take precedence when the two onsets coincide. Real surplus notes
    # receive their own attenuation envelope when they are temporally separable.
    unique=[(int(i),True) for i in guide]
    unique.extend((int(i),False) for i in played if not len(guide) or np.min(abs(guide-i))>9)
    events=[]
    limit=np.percentile(r,92,axis=0)
    for idx,is_target in sorted(unique):
        a=max(0,idx-1)
        early=slice(a,a+12);tail=slice(a+15,a+36)
        er,eb=(x[early].mean(axis=0) for x in (r,b))
        tr,tb=(x[tail].mean(axis=0) for x in (r,b))
        floor=np.maximum(limit*.001,1e-10)
        attack=np.clip(db(er+floor)-db(eb+floor),-12,10)
        body=np.clip(db(tr+floor)-db(tb+floor),-5,5)
        # Limit correction of quiet bands and short, decaying noise leakage.
        confidence=np.minimum(1,np.maximum(er,eb)/np.maximum(limit*.05,1e-10))
        attack*=confidence;body*=confidence
        onset=max(0,(idx-1.5)*STEP)
        low_at=idx+int(np.argmax(r[idx:idx+14].sum(axis=1)))
        release_end=low_at+2
        level=r.sum(axis=1)
        while release_end<min(low_at+33,len(level)-1) and level[release_end]>max(level[low_at]*.20,level[max(0,idx-8)]*.72):
            release_end+=1
        length=float(np.clip((release_end-idx)*STEP,.070,.185))
        missing=float(np.sqrt(max(0,er.sum()-eb.sum()*1.5)))
        near_kick=len(known_kicks)>0 and np.min(abs(known_kicks-onset))<.075
        synthesis=0.
        if is_target and near_kick and attack.mean()>4.0 and missing>.008:
            # Leave most of a partially present pulse to the original-derived low band.
            synthesis=min(.21,missing*.95)*np.clip((attack.mean()-3)/7,0,1)
            attack=np.minimum(attack,5.5)
        if max(abs(attack).max(),abs(body).max())<1.5 and synthesis<.005:
            continue
        sub_ratio=er[0]/max(er.sum(),1e-9)
        events.append({'t':round(onset,3),'attack_db':np.round(attack,1).astype(float).tolist(),
                       'body_db':np.round(body,1).astype(float).tolist(),'decay_s':round(length,3),
                       'pulse_peak':round(float(synthesis),4),'tail_hz':round(float(78-34*sub_ratio)),
                       'kind':'release attack' if is_target else 'surplus attack'})
    return dict(schema=1,case_id=case,baseline=label,frames=len(base),rate=SR,score_events=events)


def bands(x):
    # Complementary, phase-aligned FIR bands. The analytic correction has unity
    # response outside the low end up to the transition bands of the FIR filters.
    center=x.mean(axis=1)
    def low(cut):
        kernel=firwin(1537,cut,fs=SR,window=('kaiser',6.0)).astype('float32')
        return oaconvolve(center,kernel,mode='same').astype('float32')
    sub,upper,floor=low(78),low(205),low(25)
    return sub-floor, upper-sub


def correction(x,score):
    if score['schema']!=1 or score['rate']!=SR or score['frames']!=len(x):
        raise ValueError('Invalid score or baseline timeline')
    gain=np.zeros((len(x),2),'float32')
    weight=np.zeros(len(x),'float32')
    pulse=np.zeros(len(x),'float32')
    for e in score['score_events']:
        pos=round(e['t']*SR)
        if not 0<=pos<len(x):raise ValueError('Invalid event')
        n=min(len(x)-pos,round(.213*SR))
        t=np.arange(n)/SR
        w=np.interp(t,[0,.007,.047,.084,.151,.212],[0,1,1,.88,.78,0]).astype('float32')
        bend=np.clip((t-.052)/.047,0,1)
        values=np.asarray(e['attack_db'])[None,:]*(1-bend[:,None])+np.asarray(e['body_db'])[None,:]*bend[:,None]
        gain[pos:pos+n]+=(w[:,None]*values).astype('float32')
        weight[pos:pos+n]+=w
        if e['pulse_peak']>0:
            f=e['tail_hz']+78*np.exp(-t/.017)
            phase=2*np.pi*np.cumsum(f)/SR
            tail=e['decay_s']
            env=np.minimum(1,t/.003)*np.exp(-t/(tail*.43))*np.clip((tail+.018-t)/.021,0,1)
            pulse[pos:pos+n]+=(e['pulse_peak']*np.sin(phase)*env).astype('float32')
    gain/=np.maximum(weight,1)[:,None]
    return bands(x),gain,pulse


def apply(x,parts,strength):
    if strength==0:return x.copy()
    (sub,body),gain,pulse=parts
    delta=(10**(gain[:,0]*strength/20)-1)*sub+(10**(gain[:,1]*strength/20)-1)*body+strength*pulse
    return x+delta[:,None]


def print_wav(path,audio):
    if not np.isfinite(audio).all():raise ValueError('Non-finite output')
    # A floating-point master preserves the printed gain, including intersample
    # overs. Listening exports set decoded loudness and true-peak headroom.
    sf.write(path,audio,SR,subtype='FLOAT')


def replay(baseline,score_path,out):
    score=json.loads(score_path.read_text())
    if sha(baseline)!=score['baseline_sha256']:raise ValueError('Wrong original-derived baseline')
    x=decode(baseline);strength=score['selected_strength']
    y=x if not strength else apply(x,correction(x,score),strength)
    print_wav(out,y)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ('baseline','score','out'):p.add_argument('--'+arg,type=Path,required=True)
    a=p.parse_args();replay(a.baseline,a.score,a.out)
