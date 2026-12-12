"""Check the MIDI offset and timestamp grid against generated known note sequences."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import onnxruntime as ort

from note_salience import RATE, MODEL_SHA, salience


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",type=Path,required=True);p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    if hashlib.sha256(a.model.read_bytes()).hexdigest()!=MODEL_SHA:raise ValueError("Unexpected checkpoint")
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    sess=ort.InferenceSession(str(a.model),sess_options=opts,providers=["CPUExecutionProvider"])
    cues=[(0.6,55),(1.48,58),(2.39,60),(3.26,62),(4.16,67),(5.07,65)]
    out=[]
    for semitones in [0,3]:
        y=np.zeros(RATE*6,np.float32)
        for start,note in cues:
            tt=np.arange(round(.64*RATE))/RATE
            hz=440*2**((note+semitones-69)/12)
            env=np.minimum(tt/.015,1)*np.minimum((.64-tt)/.035,1)
            wave=sum(np.sin(2*np.pi*hz*n*tt)*gain for n,gain in [(1,.28),(2,.105),(3,.054)])
            i=round(start*RATE);y[i:i+len(tt)]+=env*wave
        times,prob=salience(sess,y)
        for start,note in cues:
            window=(times>=start+.12)&(times<start+.50)
            act=np.median(prob[window],axis=0);found=int(act.argmax())+21
            out.append({"semitone_shift":semitones,"start_s":start,"target":note+semitones,
                        "estimate":found,"salience":round(float(act.max()),4)})
    a.out.parent.mkdir(parents=True,exist_ok=True)
    a.out.write_text(json.dumps({"model_sha256":MODEL_SHA,"exact_notes":sum(i["target"]==i["estimate"] for i in out),
                                  "count":len(out),"notes":out},indent=2)+"\n")


if __name__=="__main__":main()
