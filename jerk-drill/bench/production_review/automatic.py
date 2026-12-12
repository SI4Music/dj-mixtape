"""Ablate the automatic reconstruction, keeping a common grid and separation model."""
import argparse
from pathlib import Path
import copy
from functools import lru_cache

from audit import decode, table
from transcribe import analyze, extract_drums, mix_profile
from drum_roles import detect
import rebuild as engine
from grade import features, compare


def cases(folder,current):
    source=folder/"target"
    residual=decode(source/"source.wav").copy()
    for label in ("vocals","bass","other"):
        residual-=decode(source/"separated"/(label+".wav"))
    early=copy.deepcopy(current)
    for note in early["bass_notes"]:
        note.pop("gain_knots",None)
    direct=copy.deepcopy(early)
    if current["drum_source"]!="direct":
        raise ValueError("Use a prepared pair including a direct drum stem for this ablation")
    early["mix"]["drums"]=mix_profile(residual)
    early["drums"],early["kit"]=extract_drums(residual)
    early["harmony_mode"]="archive"
    yield "band-peaks",early
    detector=copy.deepcopy(early)
    detector["drums"]=detect(residual)
    yield "role-change-only",detector
    lean=copy.deepcopy(detector)
    lean["harmony_mode"]="original-only"
    yield "remove-estimated-harmony",lean
    yield "direct-drums",direct
    yield "direct-plus-bass-contour",current


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    folder=args.case
    score=analyze(folder)
    engine.warp=lru_cache(maxsize=2)(engine.warp)
    target=features(decode(folder/"target/source.wav"))
    rows=[]
    for label,case in cases(folder,score):
        work=folder/label
        engine.rebuild(folder/"original/separated",case,work)
        for kind in ("reconstruction","stock-rhythm"):
            result=compare(features(decode(work/(kind+".wav"))),target)
            rows.append(dict(version=label,kind=kind,grid_bpm=case["rhythm_grid"]["bpm"],
                             downbeat=case["rhythm_grid"]["downbeat_s"],
                             **{"proposed_"+k:len(v) for k,v in case["drums"].items()},**result))
            print(rows[-1],flush=True)
        table(args.out/"automatic.csv",rows)
