"""Test a source-vocal send fitted to the early tail and checked on a later window."""
import argparse
import csv
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.optimize import brentq
from scipy.signal import butter, sosfilt

from controls import write_rows
from meters import SR
from score import read
from study import save, selected_rendition
from vocal_depth import depths, stem_power

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audition import export_pair

EXAMPLE = 'db-ef80c14546'


def send(lead, t):
    # A filtered repeat of an original-derived vowel, with two time offsets.
    # Keep a mono send so the held-out envelope has an unambiguous interpretation.
    a, b = round((t-.24)*SR), round((t+.01)*SR)
    vowel = lead[a:b].mean(axis=1)
    dry = sosfilt(butter(3,(420,4000),fs=SR,btype='bandpass',output='sos'),vowel)
    dry *= np.sqrt(np.hanning(len(dry)))
    result=np.zeros_like(lead)
    for delay, amp in ((.30,1.),(.44,.55)):
        start=a+round(delay*SR)
        end=min(len(result),start+len(dry))
        result[start:end]+=np.asarray(dry[:end-start,None]*amp,dtype='float32')
    return result


def run(work,study,out):
    with (study/'vocal-endings.csv').open() as stream:
        endings=list(csv.DictReader(stream))
    data=[]
    score_rows=[]
    sample_row=None
    for item in json.loads((work/'manifest.json').read_text()):
        key=item['case_id']
        rows=[r for r in endings if r['case_id']==key and
              float(r['release_early_db'])-float(r['earlier_early_db'])>=3.]
        if not rows:
            continue
        base=work/key
        original=selected_rendition(base)
        layer=study/key
        lead=read(original/'render/stems/vocal.wav')
        for row in rows:
            t=float(row['release_end_s'])
            start=round((t-.65)*SR)
            local=lead[start:start+round(1.3*SR)]
            rel=t-start/SR
            fx=send(local,rel)
            desired=float(row['release_early_db'])
            def early(g):
                return depths(stem_power(local+fx*g),rel)[0]
            f0, fmax = early(0)-desired,early(1.25)-desired
            gain=0 if f0>=0 else 1.25 if fmax<=0 else brentq(lambda g:early(g)-desired,0,1.25,xtol=.0001)
            gain=round(gain,4)
            pred=depths(stem_power(local+fx*gain),rel)
            ref_late=float(row['release_late_db'])
            score_rows.append(dict(case_id=key,source_vocal_end_s=t,gain=gain,delays_s=[.30,.44]))
            result=dict(case_id=key,song=item['song'],end_s=t,gain=gain,release_early_db=desired,
                        earlier_early_db=float(row['earlier_early_db']),send_early_db=round(pred[0],3),
                        release_late_db=ref_late,earlier_late_db=float(row['earlier_late_db']),send_late_db=round(pred[1],3))
            data.append(result)
            if key==EXAMPLE and sample_row is None:
                # Audition the change within the full stereo mix. Reuse its fixed mastering gain.
                size=round(8*SR)
                cue=round(max(0,t-3),2)
                left=round(cue*SR)
                with TemporaryDirectory() as tmp:
                    folder=Path(tmp)
                    test=read(layer/'combined.wav')[left:left+size].copy()
                    options=json.loads((layer/'edited-score.json').read_text())
                    # Recover any final scalar from the original-derived full mix's mono sum.
                    from layer_render import detail_layer
                    d=detail_layer(options)[left:left+size].mean(axis=1)
                    baseline=read(original/'render/reconstruction.wav')[left:left+size].mean(axis=1)
                    dry=baseline+d
                    s=float(np.dot(dry,test.mean(axis=1))/max(np.dot(dry,dry),1e-12))
                    mixgain=gain*options['drum_master_gain']*s
                    a=start-left
                    test[a:a+len(fx)]+=fx*mixgain
                    sf.write(folder/'send.wav',test,SR,subtype='FLOAT')
                    wavs={'send':folder/'send.wav'}
                    for name,path in [('target',base/'target/source.wav'),('revised',layer/'combined.wav')]:
                        cut,rate=sf.read(path,start=left,frames=size,always_2d=True,dtype='float32')
                        sf.write(folder/(name+'.wav'),cut,rate,subtype='FLOAT')
                        wavs[name]=folder/(name+'.wav')
                    audit=export_pair(wavs,out/'audio'/key/'vocal','160k')
                sample_row=dict(**result,start=cue,length=8,meters=audit)
    write_rows(study/'vocal-send.csv',data)
    save(study/'vocal-send-score.json',score_rows)
    if sample_row:
        save(study/'vocal-audition.json',sample_row)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('work','study','out'):
        p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args()
    run(a.work,a.study,a.out)
