"""Separate inexpensive observation windows from a held-out, event-centred audio grader."""
import numpy as np
from scipy.fft import rfft
from scipy.ndimage import uniform_filter1d

from audio_common import SR,RATE,STEP,POLICY,channels,db,legacy,match,mono8


def evidence(x):
    bands=channels(mono8(x),(27,80,138,213,420,1500,3550),step=.01)
    blocks=uniform_filter1d(bands,size=9,axis=0,mode='nearest')[4::8]
    return np.maximum(db(blocks),-85)


def scout_rows(ref,obs,blocks):
    # Use a release-defined activity floor per band and a gentle frequency weighting.
    times=(np.arange(len(ref))*8+4)*.01
    values=[]
    for block in blocks:
        within=(times>=block*10)&(times<(block+1)*10)
        r,o=ref[within],obs[within]
        absolute=abs(r-o)
        active=r>np.maximum(-75,np.percentile(r,85,axis=0)-24)
        low=absolute[:,:3][active[:,:3]]
        upper=absolute[:,4:][active[:,4:]]
        if len(low) and len(upper):values.append([float(low.mean()),float(upper.mean())])
    return np.mean(values,axis=0)


def scout_blocks(duration,seed):
    complete=int(duration//10)
    observations=np.arange(0,complete,2)
    if len(observations)<3:raise ValueError('Three scouting blocks required for a release trial')
    rng=np.random.default_rng(seed)
    return [int(rng.choice(g)) for g in np.array_split(observations,3)]


def choose(scores):
    budget=POLICY['selector']
    trace=[];current=0
    for idx in (1,2):
        improvement=scores[current][0]-scores[idx][0]
        required=budget['minimum_improvement_db'] if idx==1 else budget['strong_promotion_margin_db']
        upper=scores[idx][1]-scores[0][1]
        accept=improvement>=required and upper<=budget['upper_guard_db']
        trace.append(dict(action='moderate' if idx==1 else 'strong',low_error_db=round(float(scores[idx][0]),4),
                          high_error_db=round(float(scores[idx][1]),4),gain_over_previous_db=round(float(improvement),4),
                          accepted=bool(accept)))
        if not accept:break
        current=idx
    return current,trace


def power_grid(mono):
    size=384;hop=80
    frames=np.lib.stride_tricks.sliding_window_view(np.pad(mono,(size//2,size//2)),size)[::hop]
    win=np.hanning(size).astype('float32')
    hz=np.fft.rfftfreq(size,1/RATE)
    bands=[(24,76),(76,135),(135,230),(350,1500),(1500,3550)]
    bank=np.stack([((hz>=lo)&(hz<hi)).astype('float32') for lo,hi in bands],axis=1)
    scale=2/(size*(win@win))
    return np.vstack([(abs(rfft(chunk*win,axis=1))**2)@bank*scale
                      for chunk in np.array_split(frames,max(1,len(frames)//240))])


def signature(master,meter):
    mono=mono8(master)
    return dict(p=power_grid(mono),kick=meter.detect(mono),old=legacy(master))


def score(ref,obs,windows):
    rp,op=ref['p'],obs['p']
    if len(rp)!=len(op):raise ValueError('Compared timelines differ')
    frame_time=np.arange(len(rp))*.01
    selected=np.zeros(len(rp),bool)
    def subset(times,pad=0):
        keep=np.zeros(len(times),bool)
        for start,end in windows:keep|=(times>=start+pad)&(times<end-pad)
        return times[keep]
    for start,end in windows:selected|=(frame_time>=start)&(frame_time<end)
    low=rp[:,:3].sum(axis=1);other=op[:,:3].sum(axis=1)
    attacks=subset(ref['kick'],.20)
    def contrast(s):
        out=[]
        for t in np.rint(attacks*100).astype(int):
            a=np.mean(s[t+1:t+7]);b=np.mean(s[t+10:t+20])
            out.append(np.clip(float(db(a)-db(b)),-25,25))
        return np.array(out)
    r=rp[selected];c=op[selected]
    mask=db(r)>np.maximum(-75,np.percentile(db(r),85,axis=0)-26)
    delta=abs(np.maximum(db(r),-78)-np.maximum(db(c),-78))
    def err(cols):
        keep=mask[:,cols]
        return float(delta[:,cols][keep].mean()) if keep.any() else None
    output={'contrast_db':float(np.mean(abs(contrast(low)-contrast(other)))) if len(attacks) else None,
            'reference_accents':len(attacks),'low_spectrum_db':err(slice(0,3)),'upper_db':err(slice(3,None))}
    for name,ms in (('kick',20),('kick',50),('old',50)):
        # Match separately inside each block. A hit in the gap cannot pay for a missed one.
        ref_times=subset(ref[name]);pred=subset(obs[name])
        m=match(ref_times,pred,ms/1000)
        output[f'{name}_f1_{ms}']=m['f1']
        if name=='kick' and ms==20:
            output.update(kick_missed=m['missed'],kick_surplus=m['surplus'],kick_matched=m['hits'],
                          kick_median_abs_ms=m['abs_timing_ms'])
    return {k:round(v,5) if isinstance(v,float) else v for k,v in output.items()}
