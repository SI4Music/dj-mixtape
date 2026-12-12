"""Check whether new kick synthesis earns its place over reshaping existing sound."""
import argparse
import csv
import json
import hashlib
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

from audio_common import SR,decode,gain_for_ref,save,sha,table
from evaluation import score,signature
from experiment import sources
from kick_meter import Meter
from low_edit import apply,correction,print_wav

HERE=Path(__file__).resolve().parent
RULE=json.loads((HERE/'pulse-policy.json').read_text())['enable_synthesized_pulses_only_if']


def one(task):
    room,work,model,row=task
    key=row['case_id'];using_vpop=row['source_genre']=='V-pop'
    suite='current-vpop' if using_vpop else 'release-reconstruction'
    folder=work/suite/key
    receipt=json.loads((folder/'receipt.json').read_text())
    primary=receipt['decisions'][0];score_file=folder/'edit.json'
    base_score=json.loads(score_file.read_text());target,prior,_=sources(room,row,suite)
    meter=Meter(json.loads(model.read_text()))
    x,ref=decode(prior),decode(target);scaled=ref*np.float32(gain_for_ref(ref,x))
    reference=signature(scaled,meter);del scaled,ref
    if not (folder/'reshape.wav').is_file() or primary['picked']!='strong':
        low,g,pulse=correction(x,base_score)
        y=apply(x,(low,g,np.zeros_like(pulse)),base_score['selected_strength'])
        print_wav(folder/'reshape.wav',y)
    duration=len(x)/SR;del x
    scout=[(i*10.,(i+1)*10.) for i in primary['scout_blocks']]
    held=[(i*10.,(i+1)*10.) for i in range(1,int(duration//10),2)]
    assessment={}
    for label,path in [('earlier',prior),('reshape',folder/'reshape.wav'),('with_pulses',folder/(primary['picked']+'.wav'))]:
        sig=signature(decode(path),meter)
        assessment[label]={name:score(reference,sig,scope) for name,scope in [('scout',scout),('held-out',held),('audition',[(receipt['cue'],receipt['cue']+12)]),('whole',[(0,duration)])]}
    a,b=[assessment[z]['scout'] for z in ('reshape','with_pulses')]
    accepted=(a['reference_accents']>=RULE['minimum_release_accents'] and a['contrast_db'] is not None and
              a['contrast_db']-b['contrast_db']>=RULE['minimum_reduction_in_attack_tail_error_db']
              and b['low_spectrum_db']-a['low_spectrum_db']<=RULE['maximum_increase_in_low_spectral_error_db']
              and b['upper_db']-a['upper_db']<=RULE['maximum_increase_in_upper_error_db'])
    selected='earlier' if primary['picked']=='keep' else 'with_pulses' if accepted else 'reshape'
    fname={'earlier':'keep','reshape':'reshape','with_pulses':primary['picked']}[selected]
    if selected=='reshape':
        for event in base_score['score_events']:event['pulse_peak']=0
    base_score['component_choice']=selected
    save(folder/'mix-score.json',base_score)
    def pcm(path):
        return hashlib.sha256(decode(path).astype('<f4',copy=False).tobytes()).hexdigest()
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        t=Path(scratch);(t/'earlier.mp3').hardlink_to(prior);(t/'mix.json').hardlink_to(folder/'mix-score.json')
        subprocess.run([sys.executable,str(HERE/'low_edit.py'),'--baseline',str(t/'earlier.mp3'),'--score',str(t/'mix.json'),
                        '--out',str(t/'replay.wav')],cwd=t,check=True)
        checksum=pcm(t/'replay.wav')
        if checksum!=pcm(folder/(fname+'.wav')):raise ValueError('Component replay PCM mismatch')
    data=dict(case_id=key,song=row['song'],suite=suite,cohort='V-pop design' if using_vpop else 'other-genre transfer',
              split=row['catalogue_split'],selected=selected,selected_file=fname,pulse_gate=RULE,measures=assessment,
              replay_pcm_sha256=checksum,policy_sha256=sha(HERE/'pulse-policy.json'))
    save(folder/'component-receipt.json',data)
    print(key,selected,a['reference_accents'],flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','model'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2)
    a=p.parse_args()
    with (a.room/'full-recordings.csv').open() as f:rows=list(csv.DictReader(f))
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(one,[(a.room,a.work,a.model,r) for r in rows]))
