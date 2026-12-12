"""Check all listening passages before offering hidden comparisons."""
from pathlib import Path
import argparse
import json
import sys
import soundfile as sf
import numpy as np

from export_listening import CUTS
from print_mix import master
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/"scripts"))
from verify_arrangements import verify


def checks(folder):
    def path(label):
        return folder/(label+".wav")
    def read(key):
        return sf.read(path(key),dtype="float32",always_2d=True)[0]
    fixed=sum(read(k) for k in ("lead","sends","backing","motif"))
    report={"comparisons":[],"stem_replay_max_abs":{}}
    for key in ("skip","turn","even"):
        test=master(fixed+read(key+"-drums")+read(key+"-bass"))
        error=float(np.max(abs(test-read(key))))
        if error>3e-6:
            raise ValueError("Sum and master did not reproduce "+key)
        report["stem_replay_max_abs"][key]=error
    for cut,(_,start,duration,_) in CUTS.items():
        for candidate in ("turn","even","skip"):
            pairs={role:(path("skip-"+role),path(candidate+"-"+role)) for role in ("drums","bass")}
            data=verify(pairs,(path("lead"),path("lead")),start,start+duration if duration else None)
            report["comparisons"].append(dict(cut=cut,alternative=candidate,**data))
            if candidate=="skip":
                assert not data["valid_rhythm_contrast"]
            elif candidate=="turn" and cut=="break":
                # Only the end of the preceding phrase differs. Drop this trial.
                continue
            elif not data["valid_rhythm_contrast"]:
                raise ValueError("No changed rhythm in "+cut)
    return report


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--prints",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    args=p.parse_args()
    args.out.write_text(json.dumps(checks(args.prints),indent=2)+"\n")
