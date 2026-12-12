"""Export the full comparison, representative passages and auditionable isolated colours."""
import argparse
import json
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from audition import export_pair

CUTS={
    "return":("Break and return · 1:44–2:02",104,18,"Listen to the three descending notes ahead of the vocal at 1:49. The answer returns in the small rests around 1:56 and 1:57."),
    "line":("Instrumental line · 1:38–1:51",98,13,"The high line leads into the first sung note. Score repair follows all 36 estimated notes. Glass answer leaves the last bar for a different figure."),
    "bow":("Bowed break · 1:09–1:20",69,11,"As the sung phrase ends, the backing falls away. A lower bowed sound answers the first metallic colour."),
    "colour":("YuE2 variation · 2:22–2:31",142,9,"The chorus returns at 2:24. The late reply is a short D over B-flat at 2:26.72, played with the YuE2 glass-and-bow sound. Listen to the gap just before the next sung note."),
    "ending":("Final tag · 3:04–3:17",184,13,"The last reply comes back lower and in a bowed colour, with space after it."),
    "full":("Full song · 3:22",0,None,"Follow the figure from its first single note through the instrumental break and its final response. All full versions use the complete release timeline."),
}
SOUNDS=[
 ("glass","D1D · Tuned glass","glass-a4.wav"),("bow","RAVE · Bowed A4","rave-bow-a4.wav"),
 ("neural","YuE2 VAE · 85% latent morph","yue/latent-085.wav"),("control","Waveform crossfade · 85% control","yue/wave-crossfade-085.wav"),
 ("dry","YuE2 VAE · Glass reconstruction","yue/endpoint-glass.wav"),("reed","RAVE · Reed for the high line","rave-reed-a4.wav"),
 ("rim","D1D · Rim answer","rim-answer.wav"),("air","D1D · Reverse pickup","air-pickup.wav")]


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("release","previous","prints","instruments","out","results"):
        p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args();a.out.mkdir(parents=True,exist_ok=True)
    base={"release":a.release,"previous":a.previous,**{n:a.prints/(n+".wav") for n in ("score","glass","space","straight")}}
    def export(item):
        key,(label,start,length,note)=item
        # Only passages use the fixed-placement listening control.
        choices={k:v for k,v in base.items() if length or k!="straight"}
        meters=export_pair(choices,a.out/"audio"/key,"176k" if not length else "160k",start if length else None,length)
        paths={n:f"audio/{key}/{n}.mp3" for n in choices}
        print(key,meters["spread_lu"],flush=True)
        return key,dict(label=label,start=start,length=length or 201.5511,note=note,full=not bool(length),paths=paths),meters
    with ThreadPoolExecutor(max_workers=2) as pool: results=list(pool.map(export,CUTS.items()))
    sounds=[]
    for key,name,file in SOUNDS:
        target=a.out/"sounds"/(key+".wav");target.parent.mkdir(exist_ok=True)
        shutil.copyfile(a.instruments/file,target)
        sounds.append(dict(id=key,name=name,path="sounds/"+key+".wav"))
    a.results.mkdir(exist_ok=True,parents=True)
    for dest,data in [(a.results/"playback-levels.json",{name:levels for name,_,levels in results}),
                      (a.out/"manifest.js",{"cuts":{name:values for name,values,_ in results},"sounds":sounds})]:
        payload=json.dumps(data,ensure_ascii=False,indent=2)
        dest.write_text(("window.creativeRoom = "+payload+";" if dest.suffix==".js" else payload)+"\n")


if __name__=="__main__":main()
