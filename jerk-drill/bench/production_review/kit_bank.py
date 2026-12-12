"""Generate independent, labelled electronic drum material with the pinned D1D flow."""
from pathlib import Path
import argparse
import sys

import numpy as np
import onnxruntime as ort
from scipy.io import wavfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/"reconstruction/creative/fx"))
from make_one_shots import CLASSES, MODEL_SHA, at_mix_rate, infer, digest


def generate(weights, dest):
    if digest(weights) != MODEL_SHA:
        raise ValueError("Use the pinned D1D-Turbo checkpoint")
    CLASSES["kick"] = 0
    opt = ort.SessionOptions()
    opt.intra_op_num_threads = 2
    session = ort.InferenceSession(str(weights), opt, providers=["CPUExecutionProvider"])
    dest.mkdir(parents=True, exist_ok=True)
    for k in range(24):
        for i, role in enumerate(("kick","snare","hat")):
            sound = at_mix_rate(infer(session, role, 37100+k*3+i))
            x = sound/max(abs(sound).max(),1e-8)
            wavfile.write(dest/f"{role}-{k:02}.wav",44100,x.astype("float32"))


if __name__=="__main__":
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument("--weights",type=Path,required=True)
    args.add_argument("--out",type=Path,required=True)
    a=args.parse_args()
    generate(a.weights,a.out)
