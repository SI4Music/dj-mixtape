"""Isolate reshaping an existing hit from printing a new synthesized kick."""
import argparse
import csv
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from audio_common import POLICY,SR,decode,gain_for_ref,save,table
from evaluation import score,signature
from experiment import sources
from kick_meter import Meter
from low_edit import apply,correction,print_wav


def one(task):
    room,work,model,item=task
    suite='current-vpop';case=item['case_id'];folder=work/suite/case
    r=json.loads((folder/'receipt.json').read_text());edit=json.loads((folder/'edit.json').read_text())
    meter=Meter(json.loads(model.read_text()));release,prior,_=sources(room,item,suite)
    x,target=decode(prior),decode(release)
    ref=signature(target*np.float32(gain_for_ref(target,x)),meter)
    parts=correction(x,edit);low,gains,pulse=parts
    dur=len(x)/SR;scopes={'held-out':[(i*10.,(i+1)*10.) for i in range(1,int(dur//10),2)],
                          'audition':[(r['cue'],r['cue']+12)]}
    results=[]
    # All ablations share the same score, seed and printed gain as the full-strength trial.
    for label,p in [('reshape',(low,gains,np.zeros_like(pulse))),('pulse',(low,np.zeros_like(gains),pulse))]:
        path=folder/(label+'.wav');print_wav(path,apply(x,p,1.))
        signal=signature(decode(path),meter)
        for scope,wins in scopes.items():
            results.append(dict(case_id=case,song=item['song'],variant=label,scope=scope,**score(ref,signal,wins)))
    for scope in scopes:
        for lab in ('keep','strong'):
            results.append(dict(case_id=case,song=item['song'],variant=lab,scope=scope,**r['grades'][lab][scope]))
    return results


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','model','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    with (a.room/'full-recordings.csv').open() as stream:items=[r for r in csv.DictReader(stream) if r['source_genre']=='V-pop']
    with ProcessPoolExecutor(max_workers=2) as pool:data=list(pool.map(one,[(a.room,a.work,a.model,r) for r in items]))
    table(a.out,[r for group in data for r in group])
