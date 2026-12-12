"""Extract localized note candidates from MDX vocal estimates with Spotify Basic Pitch."""
import argparse
import csv
import hashlib
import subprocess
from pathlib import Path

import numpy as np
import onnxruntime as ort

RATE, FFT_HOP, N_SAMPLES, FRAMES, OVERLAP = 22050, 256, 43844, 172, 30
MODEL_SHA = "2c3c1d144bfa61ad236e92e169c13535c880469a12a047d4e73451f2c059a0ec"


def salience(sess, y):
    half = OVERLAP * FFT_HOP // 2
    step = N_SAMPLES - 2 * half
    padded = np.pad(y,(half,0))
    notes=[]
    for start in range(0,len(padded),step):
        x=padded[start:start+N_SAMPLES]
        x=np.pad(x,(0,N_SAMPLES-len(x))).reshape(1,-1,1)
        prob=sess.run(["StatefulPartitionedCall:1"],{sess.get_inputs()[0].name:x})[0]
        notes.append(prob[0,OVERLAP//2:-OVERLAP//2])
    count=int(len(y)/step*(FRAMES-OVERLAP))
    result=np.concatenate(notes)[:count]
    indices=np.arange(len(result))
    adjustment=(FFT_HOP/RATE)*(FRAMES-N_SAMPLES/FFT_HOP)+.0018
    times=indices*FFT_HOP/RATE-adjustment*(indices//FRAMES)
    return times, result


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",type=Path,required=True)
    p.add_argument("--input",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    if hashlib.sha256(args.model.read_bytes()).hexdigest()!=MODEL_SHA:
        raise ValueError("Expect Spotify's ICASSP 2022 checkpoint")
    opts=ort.SessionOptions()
    opts.intra_op_num_threads=1
    opts.inter_op_num_threads=1
    sess=ort.InferenceSession(str(args.model),sess_options=opts,providers=["CPUExecutionProvider"])
    # Explicit equal stereo mix. ffmpeg's default -ac 1 can apply a different pan gain.
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(args.input),"-af","pan=mono|c0=0.5*c0+0.5*c1",
                                  "-ar",str(RATE),"-f","f32le","pipe:1"])
    times, notes=salience(sess,np.frombuffer(raw,np.float32))
    # The checkpoint also supports polyphony and contours. Supply a single strong candidate and
    # runner-up per 100 ms to review a sung answer by ear. Out-of-range notes can be inspected separately.
    low,high=43,85
    with args.out.open("w") as file:
        w=csv.writer(file)
        w.writerow(["time_s","candidate_midi","salience","second_midi","second_salience"])
        for start in np.arange(0,times[-1],.1):
            group=notes[(times>=start)&(times<start+.1),low-21:high-21+1]
            if not len(group): continue
            avg=np.median(group,axis=0)
            i,j=np.argsort(avg)[-2:][::-1]
            w.writerow([f"{start+.05:.2f}",int(i+low),f"{avg[i]:.4f}",int(j+low),f"{avg[j]:.4f}"])
    print(args.out,flush=True)


if __name__=="__main__":
    main()
