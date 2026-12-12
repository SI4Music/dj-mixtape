"""Evaluate the vocal meter using held-apart components from MUSDB18's public sample."""
import argparse
import csv
import hashlib
import json
import subprocess
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy import ndimage

from mdx_vocals import MODEL_SHA256, RATE, separate
from vocal_activity import band_rms

MUSDB_SAMPLE_SHA = "365f66acffc57282e474a4c24b32afec3678258c50b8d45646ac849b0a287df3"


def write_summary(rows, output):
    total = lambda key: sum(int(row[key]) for row in rows)
    med = lambda key: round(float(np.median([float(row[key]) for row in rows])), 2)
    tp, fp, fn = (total(key) for key in ["quiet_tp", "quiet_fp", "quiet_fn"])
    out = {"archive_sha256": MUSDB_SAMPLE_SHA, "model_sha256": MODEL_SHA256,
           "number_of_test_excerpts": len(rows), "median_si_sdr_improvement_db": med("sisdr_improvement_db"),
           "median_estimated_vocal_si_sdr_db": med("estimated_vocal_sisdr_db"),
           "known_quiet_true_positive_frames": tp, "known_active_frames_called_quiet": fp,
           "known_quiet_missed_frames": fn,
           "positive_quiet_precision": round(tp / (tp + fp), 4) if tp + fp else None,
           "positive_quiet_recall": round(tp / (tp + fn), 4) if tp + fn else None,
           "muted_vocal_control_frames_called_quiet": total("inactive_control_quiet_frames"),
           "muted_vocal_control_frames": total("inactive_control_total_frames")}
    output.write_text(json.dumps(out, indent=2) + "\n")


def track_audio(path, i):
    raw=subprocess.check_output(["ffmpeg","-v","error","-i",str(path),"-map",f"0:a:{i}",
                                 "-ar",str(RATE),"-ac","2","-f","f32le","pipe:1"])
    return np.frombuffer(raw,np.float32).reshape(-1,2)


def si_sdr(estimate, truth):
    # Audio channels share the one gain fit, with channel DC offsets removed.
    e=estimate.astype(np.float64); t=truth.astype(np.float64)
    e-=e.mean(axis=0); t-=t.mean(axis=0)
    target=t*(np.vdot(e,t)/np.vdot(t,t))
    return float(10*np.log10(np.vdot(target,target)/max(np.vdot(e-target,e-target),1e-20)))


def quiet(v_db,b_db,anchor):
    return (ndimage.median_filter(v_db-anchor,size=3)<=-15)&(ndimage.median_filter(v_db-b_db,size=3)<=-8)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model",required=True,type=Path)
    p.add_argument("--archive",required=True,type=Path)
    p.add_argument("--out",required=True,type=Path)
    args=p.parse_args()
    if hashlib.sha256(args.model.read_bytes()).hexdigest()!=MODEL_SHA256: raise ValueError("Wrong checkpoint")
    with args.archive.open("rb") as archive_file:
        if hashlib.file_digest(archive_file, "sha256").hexdigest() != MUSDB_SAMPLE_SHA:
            raise ValueError("Wrong MUSDB18 7 s sample archive")
    opts=ort.SessionOptions();opts.intra_op_num_threads=1;opts.inter_op_num_threads=1
    opts.enable_cpu_mem_arena=False;opts.enable_mem_pattern=False
    sess=ort.InferenceSession(str(args.model),sess_options=opts,providers=["CPUExecutionProvider"])
    rows=[]
    with zipfile.ZipFile(args.archive) as archive, tempfile.TemporaryDirectory() as tdir:
        paths=sorted(p for p in archive.namelist() if p.lower().endswith(".mp4") and "/test/" in "/"+p)
        for path in paths:
            if len(rows)>=6:break
            file=Path(tdir)/"item.mp4";file.write_bytes(archive.read(path))
            stems=[track_audio(file,i) for i in [1,2,3,4]]
            length=min(map(len,stems));v=stems[-1][:length]
            backing=sum(s[:length] for s in stems[:3])
            _,vv=band_rms(v);_,bb=band_rms(backing)
            # Declare eligibility on known components. Require true foreground singing somewhere.
            if np.percentile(vv,90)<-45 or np.max(vv-bb)<-3:continue
            # Estimate positive and music-only inputs together in one session. 1 s zero guard
            # keeps the second input away from the positive ending. Ignore outer 250 ms on scoring.
            guard=np.zeros((RATE,2),np.float32)
            ingest=np.vstack([v+backing,guard,backing])
            pred=separate(sess,ingest.T.copy()).T
            e, neg=pred[:length],pred[length+RATE:]
            cut=int(.25*RATE)
            sl=slice(cut,-cut)
            times,ev=band_rms(e);_,eb=band_rms((v+backing)-e)
            _,nv=band_rms(neg);_,nb=band_rms(backing-neg)
            refq=quiet(vv,bb,np.percentile(vv,90));actq=quiet(ev,eb,np.percentile(ev,90))
            negq=quiet(nv,nb,np.percentile(ev,90))
            usable=(times>.25)&(times<length/RATE-.25)
            y,h=refq[usable],actq[usable]
            positive=si_sdr(e[sl],v[sl]);raw=si_sdr((v+backing)[sl],v[sl])
            rows.append({"case":Path(path).stem,"seconds":round(length/RATE,3),"active_mix_sisdr_db":round(raw,2),
                        "estimated_vocal_sisdr_db":round(positive,2),"sisdr_improvement_db":round(positive-raw,2),
                        "positive_frames":int(usable.sum()),"quiet_tp":int((y&h).sum()),
                        "quiet_fp":int((~y&h).sum()),"quiet_fn":int((y&~h).sum()),
                        "inactive_control_quiet_frames":int(negq[usable].sum()),
                        "inactive_control_total_frames":int(usable.sum()),
                        "inactive_vocal_over_backing_median_db":round(float(np.median((nv-nb)[usable])),2)})
            print(rows[-1],flush=True)
    if not rows: raise ValueError("No eligible MUSDB test examples")
    args.out.parent.mkdir(exist_ok=True,parents=True)
    with args.out.open("w") as f:
        w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    write_summary(rows, args.out.with_suffix(".json"))


if __name__=="__main__":main()
