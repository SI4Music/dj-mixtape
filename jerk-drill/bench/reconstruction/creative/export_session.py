"""Write four gain-matched aligned stems and verify their sum against the delivered FLAC."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import sys
import tempfile
import zipfile

import numpy as np
import soundfile as sf

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audition import measure


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("prints","previous-vocal","score","out","receipt"):p.add_argument("--"+key,type=Path,required=True)
    p.add_argument("--lufs",type=float,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    mix=a.prints/"glass.wav";goal=a.lufs
    gain_db=goal-measure(mix)["lufs_i"];gain=10**(gain_db/20)
    target=a.out/"thuong-nhau-den-the-glass-answer.flac"
    names=["01-vocal-estimate","02-edited-accompaniment","03-transcribed-upper-line","04-authored-fx"]
    maximum=0;frames=0
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        with ExitStack() as ctx:
            files=[ctx.enter_context(sf.SoundFile(x)) for x in (mix,a.prints/"space.wav",a.prints/"effects.wav",a.previous_vocal)]
            outputs=[ctx.enter_context(sf.SoundFile(x,mode="w",samplerate=44100,channels=2,format="FLAC",subtype="PCM_24")) for x in [target]+[tmp/(n+".flac") for n in names]]
            for start in range(0,len(files[0]),44100*4):
                glass,space,effects,voice=[f.read(44100*4,dtype="float64",always_2d=True) for f in files]
                stems=[voice,space-voice,glass-space-effects,effects]
                for f,data in zip(outputs,[glass]+stems):
                    if np.max(np.abs(data*gain))>=1:raise ValueError("Stem clips at the selected album gain")
                    f.write(data*gain)
        with ExitStack() as ctx:
            mixfile=ctx.enter_context(sf.SoundFile(target))
            stems=[ctx.enter_context(sf.SoundFile(tmp/(n+".flac"))) for n in names]
            for x in mixfile.blocks(blocksize=176400,dtype="int32"):
                y=sum((s.read(len(x),dtype="int32")//256).astype(np.int64) for s in stems)
                maximum=max(maximum,int(np.max(abs(y-x.astype(np.int64)//256))))
                frames+=len(x)
        if maximum>4:raise ValueError("Aligned stems failed the sum check")
        output=a.out/"thuong-nhau-den-the-glass-stems.zip"
        with zipfile.ZipFile(output,"w",compression=zipfile.ZIP_STORED) as z:
            for name in names:z.write(tmp/(name+".flac"),name+".flac")
            z.write(a.score,"arrangement-score.json")
            z.writestr("README.txt","Import the four 44.1 kHz stereo PCM24 FLAC files at time zero at unity gain. The vocal is a trained estimate of the previous original-derived mix. The remaining backing contains separation bleed. The transcribed line was played with RAVE. Authored FX include D1D, RAVE and YuE2 VAE. The files sum to the delivered Glass answer within "+str(maximum)+" integer steps of 24-bit PCM.\n")
    meters=measure(target)
    a.receipt.write_text(json.dumps(dict(frames=frames,gain_db=gain_db,max_sum_error_pcm24=maximum,stems=names,master_meters=meters),indent=2)+"\n")
    print(frames,meters,maximum)


if __name__=="__main__":main()
