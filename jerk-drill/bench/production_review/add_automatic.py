"""Add the automatic reconstruction to the authored first-hook comparison."""
from pathlib import Path
import argparse
import json
import sys
from export_listening import export_pair

if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("release","glass","prints","case","out","results"):
        p.add_argument("--"+key,required=True,type=Path)
    a=p.parse_args()
    level_path=a.results/"playback-levels.json"
    levels=json.loads(level_path.read_text())
    manifest_path=a.out/"manifest.js"
    manifest=json.loads(manifest_path.read_text().split("=",1)[1].strip().removesuffix(";"))
    cue=manifest["cuts"]["hook"]
    src={"skip":a.prints/"skip.wav","turn":a.prints/"turn.wav","glass":a.glass,"release":a.release,
         "even":a.prints/"even.wav","automatic":a.case/"direct-plus-bass-contour/reconstruction.wav"}
    levels["hook"]=export_pair(src,a.out/"audio/hook","160k",cue["start"],cue["length"])
    cue["paths"]["automatic"]="audio/hook/automatic.mp3"
    cue["note"]+=" Auto is the unedited machine draft with a reviewed clock. Compare it with the written part in Skip."
    level_path.write_text(json.dumps(levels,indent=2)+"\n")
    manifest_path.write_text("window.productionRoom="+json.dumps(manifest,indent=2,ensure_ascii=False)+";\n")
