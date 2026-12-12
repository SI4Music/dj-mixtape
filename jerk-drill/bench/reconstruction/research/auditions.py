"""Encode research auditions and measure every playback version after MP3 decoding."""
import argparse
import csv
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

from audio_common import SR,decode,save,table
from controls import shift_low
from experiment import sources
from low_edit import print_wav

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audition import export_pair,measure


def full_export(room,out,prior_paths,source,previous,candidate,item):
    key=item['case_id'];dest=out/'audio'/key/'full';dest.mkdir(exist_ok=True,parents=True)
    prev={'target':(room/'layers'/prior_paths['target']).resolve(),'earlier':(room/'layers'/prior_paths['revised']).resolve()}
    stats={k:measure(f) for k,f in prev.items()}
    goal=sum(m['lufs_i'] for m in stats.values())/2
    gain=goal-measure(candidate)['lufs_i']
    for _ in range(4):
        path=dest/'revised.mp3'
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(candidate),'-map','0:a:0','-map_metadata','-1',
                        '-af',f'volume={gain:.5f}dB','-c:a','libmp3lame','-b:a','160k','-ar','44100',str(path)],check=True)
        stats['revised']=measure(path);error=goal-stats['revised']['lufs_i'];gain+=error
        if abs(error)<=.04:break
    spread=max(m['lufs_i'] for m in stats.values())-min(m['lufs_i'] for m in stats.values())
    if spread<=.2 and max(m['true_peak_dbtp'] for m in stats.values())<=-1.2:
        paths={k:'../'+f.relative_to(room).as_posix() for k,f in prev.items()}
        return dict(paths={**paths,'revised':f'audio/{key}/full/revised.mp3'},spread_lu=round(spread,3),meters=stats)
    paths={'target':source,'earlier':previous,'revised':candidate}
    result=export_pair(paths,dest,'160k')
    result['paths']={s:f'audio/{key}/full/{s}.mp3' for s in paths}
    return result


def pack(task):
    item,meta,room,work,out=task
    key=item['case_id'];suite='current-vpop' if item['source_genre']=='V-pop' else 'release-reconstruction'
    folder=work/suite/key;release,prior,_=sources(room,item,suite)
    receipt=json.loads((folder/'receipt.json').read_text());selected=receipt['decisions'][0]['picked']
    component=json.loads((folder/'component-receipt.json').read_text())
    candidate=folder/(component['selected_file']+'.wav')
    paths={'target':release,'earlier':prior,'revised':candidate}
    alternatives={'reshape':folder/'reshape.wav','with_pulses':folder/(selected+'.wav')}
    if suite=='current-vpop':alternatives['pulse']=folder/'pulse.wav'
    aliases={}
    for name,path in alternatives.items():
        found=next((old for old,value in paths.items() if value==path),None)
        if found:aliases[name]=found
        else:paths[name]=path
    start=receipt['cue'];cut=round(start*SR)
    with TemporaryDirectory() as scratch:
        tmp=Path(scratch);excerpts={}
        for label,path in paths.items():
            x=decode(path)[cut:cut+12*SR]
            if len(x)!=12*SR:raise ValueError('Short listening window')
            f=tmp/(label+'.wav');print_wav(f,x);excerpts[label]=f
            if label=='target':
                # Print the low-band timing foil with surrounding music before slicing.
                y=decode(path);a=max(0,cut-SR);s=shift_low(y[a:min(len(y),cut+13*SR)],.140)
                f=tmp/'foil.wav';print_wav(f,s[cut-a:cut-a+12*SR]);excerpts['foil']=f
        clip=export_pair(excerpts,out/'audio'/key,'144k')
    clip['paths']={s:f'audio/{key}/{s}.mp3' for s in excerpts}
    for name,original in aliases.items():clip['paths'][name]=clip['paths'][original]
    full=full_export(room,out,meta['full']['paths'],release,prior,candidate,item) if suite=='current-vpop' else None
    outdata=dict(id=key,song=item['song'],artist=meta['artist'],suite=suite,duration=receipt['seconds'],start=start,
                 edition=meta['edition'],release=meta['release'],original=meta['original'],selected=component['selected'],clip=clip,full=full)
    save(folder/'listening.json',outdata)
    print('Encoded:',item['song'],flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for arg in ('room','work','out'):parser.add_argument('--'+arg,type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=2)
    a=parser.parse_args()
    meta={s['id']:s for s in json.loads(re.search(r'<script id="entries" type="application/json">(.+?)</script>',
                                             (a.room/'layers/index.html').read_text(),re.S)[1])}
    with (a.room/'full-recordings.csv').open() as f:
        tasks=[(r,meta[r['case_id']],a.room.resolve(),a.work,a.out) for r in csv.DictReader(f)]
    with ThreadPoolExecutor(max_workers=a.jobs) as pool:list(pool.map(pack,tasks))
