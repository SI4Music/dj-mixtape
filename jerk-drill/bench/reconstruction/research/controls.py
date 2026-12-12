"""Check unnecessary interventions and real restoration on known edits to release audio."""
import argparse
import csv
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile

import numpy as np
from scipy.signal import firwin,oaconvolve

from audio_common import SR,POLICY,decode,gain_for_ref,table
from evaluation import choose,evidence,scout_blocks,scout_rows
from experiment import NAMES
from low_edit import apply,correction,print_wav,transcribe


def lowpass(x,hz):
    return oaconvolve(x,firwin(1537,hz,fs=SR).astype('float32')[:,None],mode='same',axes=0)


def shift_low(x,delay):
    low=lowpass(x,210)
    padded=np.zeros_like(low);n=round(delay*SR);padded[n:]=low[:-n]
    return x-low+padded


def case(task):
    import json
    room,item=task
    key=item['case_id'];source=room/'audio'/key/'full/target.mp3'
    full=decode(source);start=round((len(full)/SR-60)*.37,3);pos=round(start*SR)
    ref=full[pos:pos+60*SR];del full
    old=json.loads((room/'scores'/key/'arrangement.json').read_text())
    times=np.array([t-start for t,v in old['drums']['kick'] if v>=.065 and start<=t<start+60])
    out=[]
    for label in POLICY['control_types']:
        if label=='no change':base=ref
        elif label=='constant gain':base=ref*.60
        elif label=='high band only':base=ref-.55*(ref-lowpass(ref,6000))
        else:base=shift_low(ref,.08 if '80ms' in label else .16)
        s=transcribe(base,ref,key,label,times)
        reference=evidence(ref*np.float32(gain_for_ref(ref,base)))
        parts=correction(base,s)
        held=[1,3,5];seen=[0,2,4]
        readings=[];heldout=[];prints=[]
        import hashlib
        with tempfile.TemporaryDirectory() as tmp:
            for n in POLICY['selector']['full_mix_actions']:
                path=Path(tmp)/'candidate.wav'
                print_wav(path,base if not n else apply(base,parts,n))
                result=decode(path);ev=evidence(result)
                readings.append(scout_rows(reference,ev,seen));heldout.append(scout_rows(reference,ev,held))
                prints.append(hashlib.sha256(result.astype('<f4',copy=False).tobytes()).hexdigest())
        idx,trace=choose(readings)
        expected='repair' if 'shift low' in label else 'keep'
        gain=float(heldout[0][0]-heldout[idx][0])
        reproduced=idx==0 and prints[0]==prints[idx] if expected=='keep' else idx!=0 and gain>=.15 and heldout[idx][1]-heldout[0][1]<=.28
        out.append(dict(case_id=key,song=item['song'],split=item['catalogue_split'],input_start_s=start,condition=label,
                        expected=expected,picked=NAMES[idx],attempted_renders=len(trace),events=len(s['score_events']),
                        heldout_low_error_before_db=round(float(heldout[0][0]),4),heldout_low_error_after_db=round(float(heldout[idx][0]),4),
                        fixed_strong_heldout_low_db=round(float(heldout[2][0]),4),
                        heldout_improvement_db=round(gain,4),passed=bool(reproduced),committed_pcm_sha256=prints[idx]))
    return out


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--room',type=Path,required=True)
    p.add_argument('--out',type=Path,required=True);p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    with (a.room/'full-recordings.csv').open() as f:items=list(csv.DictReader(f))
    with ProcessPoolExecutor(max_workers=a.jobs) as pool: data=list(pool.map(case,[(a.room,item) for item in items]))
    table(a.out,[r for group in data for r in group])
