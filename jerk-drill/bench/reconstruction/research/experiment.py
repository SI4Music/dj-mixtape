"""Run the frozen scouting policy and independently grade committed musical outcomes."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time

import numpy as np

from audio_common import POLICY,SR,decode,gain_for_ref,save,sha,table
from evaluation import choose,evidence,scout_blocks,scout_rows,score,signature
from kick_meter import Meter
from low_edit import apply,correction,print_wav,transcribe

HERE=Path(__file__).resolve().parent
NAMES=['keep','moderate','strong']


def sources(room,item,suite):
    key=item['case_id'];root=room/'audio'/key/'full'
    prior=root/'reconstruction.mp3' if suite=='release-reconstruction' else room/'layers/audio'/key/'full/revised.mp3'
    return root/'target.mp3',prior,room/'scores'/key/'arrangement.json'


def run_one(task):
    room,work,model,item,suite=task
    key=item['case_id']; folder=work/suite/key;folder.mkdir(exist_ok=True,parents=True)
    meter=Meter(json.loads(model.read_text()))
    source,prior,old_score=sources(room,item,suite)
    x,release=decode(prior),decode(source)
    if x.shape!=release.shape:raise ValueError(f'Unaligned files in {key}: {x.shape}, {release.shape}')
    dur=len(x)/SR
    meta=json.loads(old_score.read_text())
    guide_hits=np.array([t for t,v in meta['drums']['kick'] if v>=.065])
    clock=time.perf_counter()
    notation=transcribe(x,release,key,suite,guide_hits)
    notation.update(baseline_sha256=sha(prior),target_asset_sha256=sha(source),original_recording_sha256=meta['original_sha256'])
    shifted_ref=release*np.float32(gain_for_ref(release,x))
    ref=signature(shifted_ref,meter);ref_e=evidence(shifted_ref)
    del shifted_ref,release
    parts=correction(x,notation)
    fit_time=time.perf_counter()-clock
    strengths=POLICY['selector']['full_mix_actions']
    held=[(i*10.,(i+1)*10.) for i in range(1,int(dur//10),2)]
    cue=144. if key=='db-6bbc63b179' else max(0,min(dur-12,held[len(held)//2][0]-1))
    scopes={'whole':[(0,dur)],'held-out':held,'audition':[(cue,cue+12)]}
    seeds=POLICY['selector']['seeds']
    scouts={s:scout_blocks(dur,s) for s in seeds}
    trials={s:[] for s in seeds}
    grades={};cost=[]
    for idx,amount in enumerate(strengths):
        stamp=time.perf_counter()
        v=x if not amount else apply(x,parts,amount)
        path=folder/(NAMES[idx]+'.wav')
        print_wav(path,v)
        del v
        reopened=decode(path)
        cost.append(round(time.perf_counter()-stamp,3))
        sig=signature(reopened,meter)
        grades[NAMES[idx]]={k:score(ref,sig,w) for k,w in scopes.items()}
        view=evidence(reopened)
        for s in seeds:trials[s].append(scout_rows(ref_e,view,scouts[s]).tolist())
        del reopened
    decisions=[]
    for seed in seeds:
        picked,trace=choose(trials[seed])
        before=grades['keep']['held-out'];after=grades[NAMES[picked]]['held-out']
        gate=POLICY['end_state_pass']
        success=(after['contrast_db'] is not None and before['contrast_db']-after['contrast_db']>=gate['minimum_heldout_contrast_improvement_db']
                 and after['low_spectrum_db']-before['low_spectrum_db']<=gate['max_increase_in_low_spectral_error_db']
                 and after['upper_db']-before['upper_db']<=gate['max_upper_error_increase_db'])
        decisions.append(dict(seed=seed,scout_blocks=scouts[seed],baseline_evidence=trials[seed][0],actions=trace,
                              picked=NAMES[picked],renders_requested=len(trace),end_state_pass=bool(success)))
    selected=decisions[0]['picked'];notation['selected_strength']=strengths[NAMES.index(selected)]
    save(folder/'edit.json',notation)
    # A fresh process sees only the earlier MP3, the symbolic edit and its output paths.
    with tempfile.TemporaryDirectory(dir=folder) as scratch:
        p=Path(scratch)
        (p/'input.mp3').hardlink_to(prior);(p/'edit.json').hardlink_to(folder/'edit.json')
        subprocess.run([sys.executable,str(HERE/'low_edit.py'),'--baseline',str(p/'input.mp3'),'--score',str(p/'edit.json'),
                        '--out',str(p/'output.wav')],cwd=p,check=True)
        # FLOAT WAV contains a wall-clock PEAK chunk, so hash decoded PCM rather than headers.
        import hashlib
        def pcm_digest(path):
            y=decode(path)
            return hashlib.sha256(y.astype('<f4',copy=False).tobytes()).hexdigest()
        digest=pcm_digest(p/'output.wav')
        if digest!=pcm_digest(folder/(selected+'.wav')):raise ValueError('Replay PCM mismatch')
    receipt=dict(case_id=key,song=item['song'],suite=suite,split=item['catalogue_split'],genre=item['source_genre'],
                 seconds=round(dur,3),cue=round(cue,3),events=len(notation['score_events']),
                 synthesized_pulses=sum(e['pulse_peak']>0 for e in notation['score_events']),
                 replay_pcm_sha256=digest,policy_sha256=sha(HERE/'protocol.json'),model_sha256=sha(model),
                 notation_and_analysis_s=round(fit_time,3),print_and_reopen_s=cost,decisions=decisions,grades=grades)
    save(folder/'receipt.json',receipt)
    print(suite,key,selected,round(grades['keep']['held-out']['contrast_db']-grades[selected]['held-out']['contrast_db'],3),flush=True)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','model'):p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',type=int,default=2);p.add_argument('--case',action='append')
    a=p.parse_args()
    with (a.room/'full-recordings.csv').open() as stream:data=list(csv.DictReader(stream))
    tasks=[]
    for row in data:
        if a.case and row['case_id'] not in a.case:continue
        if row['source_genre']=='V-pop':tasks.append((a.room,a.work,a.model,row,'current-vpop'))
        tasks.append((a.room,a.work,a.model,row,'release-reconstruction'))
    with ProcessPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(run_one,tasks))


if __name__=='__main__':main()
