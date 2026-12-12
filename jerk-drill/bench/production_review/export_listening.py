"""Prepare synchronized full songs, loops, isolated performances and post-decode meters."""
import argparse
import json
import sys
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import subprocess
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"reconstruction"))
from audition import export_pair

CUTS={
    "hook":("First hook · 0:17–0:35",17,18,"The first low note lands at 0:19.64. Follow the short group of three kicks in Skip, then the later reply and longer bass note in Turn. Check the consonants over the clap."),
    "break":("Vocal to instrument · 1:10–1:28",70,18,"After the line ends, a held vowel from the first hook becomes a pitched instrument. Listen for the change of register and the space left after each phrase."),
    "return":("Voice returns · 1:42–2:00",102,18,"The higher notes resolve into the downbeat at 1:49.09. Follow the first two sung words, then compare the kick placements in the next bar."),
    "last":("Filtered bridge and last drop · 2:49–3:07",169,18,"The accompaniment narrows around the voice, then the filter opens on the short roll at 2:56.73. Compare the impact and the clarity of the next line."),
    "full":("Full song · 3:22",0,None,"All versions run for 3:21.55 on the release timeline. Switch at the same point, including the pickup and last vocal decay.")
}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("release","glass","prints","out","results"):
        p.add_argument("--"+key,type=Path,required=True)
    a=p.parse_args()
    src={k:a.prints/(k+".wav") for k in ("skip","turn")}
    src.update(glass=a.glass,release=a.release,even=a.prints/"even.wav")
    def prepare(pair):
        key,(label,t,d,note)=pair
        meters=export_pair(src,a.out/"audio"/key,"176k" if d is None else "160k",t if d else None,d)
        desc=dict(label=label,start=t,length=d or 8888405/44100,note=note,full=d is None,
                  paths={k:f"audio/{key}/{k}.mp3" for k in src})
        print(key,meters["spread_lu"],flush=True)
        return key,desc,meters
    with ThreadPoolExecutor(max_workers=2) as pool:
        runs=list(pool.map(prepare,CUTS.items()))
    sounds=[]
    (a.out/"sounds").mkdir(exist_ok=True)
    for name,desc,start,d in [("lead","Original lead after editing · 0:19",19,8),
            ("skip-drums","Skip · Drums only",19,9),("skip-bass","Skip · Bass only",19,9),
            ("turn-drums","Turn · Drums only",19,9),("turn-bass","Turn · Bass only",19,9),
            ("motif","Sampled vowel and keys · 1:14",74,15)]:
        path="sounds/"+name+".mp3"
        subprocess.run(["ffmpeg","-v","error","-y","-ss",str(start),"-i",str(a.prints/(name+".wav")),
                        "-t",str(d),"-af",f"afade=t=in:d=.012,afade=t=out:st={d-.13}:d=.12".replace("d=.","d=0."),
                        "-b:a","176k",str(a.out/path)],check=True)
        sounds.append(dict(id=name,name=desc,path=path))
    levels={k:m for k,part,m in runs}
    (a.results/"playback-levels.json").write_text(json.dumps(levels,indent=2)+"\n")
    data=dict(cuts={k:part for k,part,m in runs},sounds=sounds)
    (a.out/"manifest.js").write_text("window.productionRoom="+json.dumps(data,indent=2,ensure_ascii=False)+";\n")

if __name__=="__main__":
    main()
