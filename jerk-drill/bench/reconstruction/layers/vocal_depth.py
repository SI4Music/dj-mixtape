"""Measure vocal tails at shared phrase endings on estimated isolated lead buses."""
import argparse
import csv
import json
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import parselmouth
import soxr
from scipy.ndimage import binary_closing

from controls import write_rows
from layer_render import spatial_mix
from meters import SR, band_power, power_db
from score import read
from study import selected_rendition


def endings(vocal):
    mono = soxr.resample(vocal.mean(axis=1), SR, 12000)
    track = parselmouth.Sound(mono, 12000).to_pitch_cc(time_step=.025,pitch_floor=75,pitch_ceiling=750,
                                                       voicing_threshold=.55)
    active = binary_closing(track.selected_array['frequency']>0,structure=np.ones(3))
    ends = np.flatnonzero(active[:-1] & ~active[1:])+1
    return [round(float(track.xs()[i]),3) for i in ends if 10<i<len(active)-18
            and active[i-9:i].sum()>=7 and not active[i:i+18].any()]


def depths(features, t):
    i = round(t*100)
    p = features[:,0,2]
    pre = np.mean(p[i-22:i-5])
    anchor = np.clip(power_db(pre),-110,0)
    return [float(np.clip(power_db(np.mean(p[i+a:i+b]))-anchor,-45,9)) for a,b in ((7,21),(23,43))]


def stem_power(x):
    return band_power(x, (300,4500), size=1024, hop=441)


def evaluate(task):
    work, study, item = task
    key = item['case_id']
    case = work/key
    src = read(selected_rendition(case)/'render/stems/vocal.wav')
    ref = read(case/'target/separated/vocals.wav')
    target_ends, src_ends = endings(ref),np.asarray(endings(src))
    target, source = stem_power(ref),stem_power(src)
    gate = np.percentile(target[:,0,2],85)*.035
    source_gate = np.percentile(source[:,0,2],85)*.035
    score = json.loads((study/key/'layers.json').read_text())
    revised = stem_power(spatial_mix(src,score['space']))
    rows=[]
    for t in target_ends:
        if not len(src_ends) or abs(src_ends-t).min() > .10:
            continue
        i = round(t*100)
        if target[i-22:i-5,0,2].mean() < gate or source[i-22:i-5,0,2].mean() < source_gate or t<.6:
            continue
        # A known single echo on exactly the same lead tests the effect meter on real material.
        a = round((t-.48)*SR)
        clip=src[a:a+SR].copy()
        if len(clip)<SR:
            continue
        dry=depths(stem_power(clip),.48)
        b=int(.23*SR); delay=round(.34*SR); n=round(.24*SR)
        envelope=np.sqrt(np.hanning(n)).astype('float32')[:,None]
        clip[b+delay:b+delay+n] += clip[b:b+n]*envelope*.55
        wet=depths(stem_power(clip),.48)
        td,sd,rd=[depths(f,t) for f in (target,source,revised)]
        rows.append(dict(case_id=key,song=item['song'],release_end_s=t,source_end_s=round(float(src_ends[np.argmin(abs(src_ends-t))]),3),
                         release_early_db=round(td[0],3),earlier_early_db=round(sd[0],3),revised_early_db=round(rd[0],3),
                         release_late_db=round(td[1],3),earlier_late_db=round(sd[1],3),revised_late_db=round(rd[1],3),
                         known_echo_early_delta_db=round(wet[0]-dry[0],3),known_echo_late_delta_db=round(wet[1]-dry[1],3)))
    return dict(case_id=key,song=item['song'],release_voiced_endings=len(target_ends),earlier_voiced_endings=len(src_ends),
                eligible=len(rows)),rows


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('work','study','out'):
        p.add_argument('--'+k,type=Path,required=True)
    p.add_argument('--jobs',default=2,type=int)
    args=p.parse_args()
    manifest=json.loads((args.work/'manifest.json').read_text())
    with ProcessPoolExecutor(max_workers=args.jobs) as pool:
        data=list(pool.map(evaluate,[(args.work,args.study,i) for i in manifest]))
    write_rows(args.out/'vocal-coverage.csv',[summary for summary,rows in data])
    rows=[r for _,values in data for r in values]
    if rows:
        write_rows(args.out/'vocal-endings.csv',rows)
    print(len(rows),'eligible endings across',sum(bool(rows) for _,rows in data),'of',len(data),'recordings')
