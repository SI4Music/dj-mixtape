"""Instrument the public render entry point to check audio inputs and exact PCM replay."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from concurrent.futures import ProcessPoolExecutor

from audio_common import decode,table

HERE=Path(__file__).resolve().parent


def guarded(packet):
    import soundfile as sf
    from low_edit import replay
    permitted=(packet/'earlier.mp3').resolve()
    output=(packet/'replay.wav').resolve()
    observed=[]
    original=sf.SoundFile.__init__
    def soundfile(instance,filename,*args,**kwargs):
        if not isinstance(filename,(str,os.PathLike)) or Path(filename).resolve() not in {permitted,output}:
            raise ValueError('Undeclared audio file')
        return original(instance,filename,*args,**kwargs)
    sf.SoundFile.__init__=soundfile
    def check(event,args):
        if event=='subprocess.Popen':
            _,cmd,_,_=args
            if Path(cmd[0]).name!='ffmpeg' or cmd.count('-i')!=1 or Path(cmd[cmd.index('-i')+1]).resolve()!=permitted:
                raise ValueError('Undeclared decoder input')
            observed.append('earlier.mp3')
        if event=='open' and isinstance(args[0],(str,os.PathLike)):
            f=Path(args[0]).resolve()
            if f.suffix.casefold() in ('.mp3','.wav','.flac','.m4a') and f not in (permitted,output):
                raise ValueError('Undeclared recording')
    sys.addaudithook(check)
    replay(permitted,packet/'mix-score.json',output)
    if observed!=['earlier.mp3']:raise ValueError('Unexpected decoder trace')
    (packet/'observed.json').write_text(json.dumps(observed))


def verify(task):
    room,work,item=task
    k=item['case_id'];vpop=item['source_genre']=='V-pop'
    folder=work/('current-vpop' if vpop else 'release-reconstruction')/k
    base=room/('layers/audio' if vpop else 'audio')/k/'full'/('revised.mp3' if vpop else 'reconstruction.mp3')
    receipt=json.loads((folder/'component-receipt.json').read_text())
    from low_edit import replay
    with tempfile.TemporaryDirectory(dir=work) as scratch:
        packet=Path(scratch)
        (packet/'earlier.mp3').hardlink_to(base);(packet/'mix-score.json').hardlink_to(folder/'mix-score.json')
        subprocess.run([sys.executable,str(Path(__file__).resolve()),'--guard',str(packet)],cwd=packet,check=True)
        digest=hashlib.sha256(decode(packet/'replay.wav').astype('<f4',copy=False).tobytes()).hexdigest()
        if digest!=receipt['replay_pcm_sha256']:raise ValueError('Instrumented replay differed')
        observations=json.loads((packet/'observed.json').read_text())
        try:replay(room/'audio'/k/'full/target.mp3',packet/'mix-score.json',packet/'wrong.wav')
        except ValueError as e:
            if 'Wrong original-derived baseline' not in str(e):raise
        else:raise ValueError('Release incorrectly accepted as the renderer input')
    return dict(case_id=k,song=item['song'],audio_opened_by_decoder=','.join(observations),
                replay_pcm_sha256=digest,exact_pcm_replay=True,wrong_baseline_rejected=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','out','guard'):p.add_argument('--'+k,type=Path)
    a=p.parse_args()
    if a.guard:guarded(a.guard.resolve())
    else:
        with (a.room/'full-recordings.csv').open() as stream:items=list(csv.DictReader(stream))
        with ProcessPoolExecutor(max_workers=3) as pool:results=list(pool.map(verify,[(a.room,a.work,i) for i in items]))
        table(a.out,results);print(len(results),'isolated replays matched')
