"""Add the graded reed treatment to existing, matched listening comparisons."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audition import measure,slice_wav


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for k in ("recording","site","levels"):p.add_argument("--"+k,type=Path,required=True)
    a=p.parse_args();manifest=a.site/"manifest.js"
    room=json.loads(manifest.read_text().split("=",1)[1].strip().removesuffix(";"))
    levels=json.loads(a.levels.read_text())
    for key in ("line","return","full"):
        item=room["cuts"][key];target=levels[key]["meters"]["score"]["lufs_i"]
        with tempfile.TemporaryDirectory() as tmp:
            pcm=a.recording
            if not item["full"]:
                pcm=Path(tmp)/"source.wav";slice_wav(a.recording,item["start"],item["length"],pcm)
            gain=target-measure(pcm)["lufs_i"]
            out=a.site/"audio"/key/"reed.mp3"
            for _ in range(4):
                subprocess.run(["ffmpeg","-v","error","-nostdin","-y","-i",str(pcm),"-map_metadata","-1","-af",f"volume={gain:.5f}dB","-c:a","libmp3lame","-ar","44100","-b:a","176k" if item["full"] else "160k",str(out)],check=True)
                new=measure(out);err=target-new["lufs_i"];gain+=err
                if abs(err)<=.035:break
        meters=levels[key]["meters"];meters["reed"]=new
        spread=round(max(v["lufs_i"] for v in meters.values())-min(v["lufs_i"] for v in meters.values()),3)
        if spread>.10 or new["true_peak_dbtp"]>-1.2:raise ValueError(f"Unmatched return in {key}")
        levels[key]["spread_lu"]=spread
        item["paths"]["reed"]=f"audio/{key}/reed.mp3"
    manifest.write_text("window.creativeRoom = "+json.dumps(room,ensure_ascii=False,indent=2)+";\n")
    a.levels.write_text(json.dumps(levels,indent=2)+"\n")
if __name__=="__main__":main()
