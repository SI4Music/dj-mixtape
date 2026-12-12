"""Verify that two rhythm prints differ beyond a gain change and share their lead."""
import argparse
import json
from pathlib import Path

import numpy as np
import soundfile as sf


def compare(a,b,start,end):
    """Return exact nulls and the residual after fitting one common gain to both channels."""
    with sf.SoundFile(a) as x,sf.SoundFile(b) as y:
        if (x.frames,x.samplerate,x.channels)!=(y.frames,y.samplerate,y.channels):
            raise ValueError(f"Mismatched printed timelines for {a} and {b}")
        first=round(start*x.samplerate)
        last=round(end*x.samplerate) if end is not None else x.frames
        if not 0<=first<last<=x.frames:
            raise ValueError("Select an interval within the prints")
        x.seek(first)
        y.seek(first)
        aa=bb=ab=0.
        same=0
        for offset in range(first,last,65536):
            n=min(65536,last-offset)
            l,r=(z.read(n,dtype="float64",always_2d=True) for z in (x,y))
            if not np.isfinite(l).all() or not np.isfinite(r).all():
                raise ValueError("Invalid samples")
            same+=np.count_nonzero(np.all(l==r,axis=1))
            aa+=np.sum(l*l)
            bb+=np.sum(r*r)
            ab+=np.sum(l*r)
        if min(aa,bb)<1e-10:
            residual=0. if max(aa,bb)>1e-10 else -150.
        else:
            residual=10*np.log10(max(1e-15,1-ab*ab/(aa*bb)))
        return dict(frames=last-first,identical_frames=int(same),same=bool(same==last-first),
                    gain_fitted_residual_db=round(float(residual),3))


def verify(pairs,lead,start,end):
    roles={key:compare(a,b,start,end) for key,(a,b) in pairs.items()}
    changed=[k for k,v in roles.items() if v["gain_fitted_residual_db"]>-60]
    fixed=compare(*lead,start,end) if lead else None
    return dict(start_s=start,end_s=end,roles=roles,changed=changed,lead=fixed,
                valid_rhythm_contrast=bool(changed and fixed and fixed["same"]))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--drums",type=Path,nargs=2,required=True)
    p.add_argument("--bass",type=Path,nargs=2,required=True)
    p.add_argument("--lead",type=Path,nargs=2,required=True)
    p.add_argument("--start",type=float,default=0)
    p.add_argument("--end",type=float)
    p.add_argument("--out",type=Path)
    a=p.parse_args()
    data=verify({"drums":a.drums,"bass":a.bass},a.lead,a.start,a.end)
    output=json.dumps(data,indent=2)
    if a.out:
        a.out.write_text(output+"\n")
    print(output)
    if not data["valid_rhythm_contrast"]:
        raise SystemExit(2)


if __name__=="__main__":
    main()
