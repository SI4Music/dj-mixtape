"""Check reproducibility, vocal rests, edit boundaries, and the exact audited windows."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
from scipy.io import wavfile

SR=44100


def pcm(path):
    sr,data=wavfile.read(path,mmap=True)
    if sr!=SR or data.ndim!=2 or data.shape[1]!=2:raise ValueError(str(path))
    return data


def digest(data):
    return hashlib.sha256(data.tobytes()).hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("score","previous","printed","replay","out"):p.add_argument("--"+k,type=Path,required=True)
    p.add_argument("--inference-source",type=Path,help="Earlier absolute print used for the cropped re-transcription")
    a=p.parse_args();score=json.loads(a.score.read_text());rec=json.loads((a.printed/"print.json").read_text())
    replay=json.loads((a.replay/"print.json").read_text())
    hashes={k:v["file_sha256"]==replay["renders"][k]["file_sha256"] for k,v in rec["renders"].items()}
    assert all(hashes.values()) and rec["inputs"]==replay["inputs"]
    old,new=pcm(a.previous),pcm(a.printed/"glass.wav")
    assert old.shape==new.shape and len(new)==rec["frames"]
    allowed=np.zeros(len(old),bool)
    def mark(l,r):allowed[max(0,round(l*SR)-1):min(len(allowed),round(r*SR)+2)]=True
    for x in score["scenes"]:mark(x["control"]["times"][0],x["control"]["times"][-1])
    for e in rec["placements"]:mark(e["at"],e["at"]+e["duration"])
    for e in score["transcribed_line"]:mark(e["at"],e["stop"])
    changed=np.zeros(len(old),bool);exact=True
    for i in range(0,len(old),SR*10):
        j=min(i+10*SR,len(old));delta=(new[i:j]-old[i:j])
        exact=exact and not np.any(delta[~allowed[i:j]])
        changed[i:j]=(np.max(np.abs(delta),axis=1)>1e-4)
    assert exact
    dry=pcm(a.printed/"effects.wav")
    assert not np.any(dry[round(109.08*SR):round(116.16*SR)])
    result=dict(replay=hashes,frames=len(new),print_seconds=len(new)/SR,identical_outside_score=exact,
                excluded_seconds=np.sum(~allowed)/SR,seconds_above_minus80=float(np.sum(changed)/SR),
                no_new_effect_in_sung_run=[109.08,116.16])
    if a.inference_source:
        result["previously_transcribed_windows"]={}
        for name,left,right in (("score",99,124),("glass",106.6,123.5)):
            where=slice(round(left*SR),round(right*SR));y=pcm(a.printed/(name+".wav"))[where]
            same=np.array_equal(y,pcm(a.inference_source/(name+".wav"))[where])
            assert same
            result["previously_transcribed_windows"][name]=dict(start=left,end=right,same_pcm=same,sha256=digest(y))
    a.out.write_text(json.dumps(result,indent=2)+"\n")
    print(json.dumps(result))
if __name__=="__main__":main()
