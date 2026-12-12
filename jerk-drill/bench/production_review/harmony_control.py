"""Restore only the automatic tone layer on the final machine draft."""
from pathlib import Path
import argparse
from audit import decode,table
from grade import compare,features
from rebuild import write_master


def control(folder,result):
    final=folder/"direct-plus-bass-contour"
    folder_music=folder/"band-peaks/stems/music.wav"
    mix=sum(decode(final/"stems"/(name+".wav")) for name in ("vocal","drums","bass"))
    reference=features(decode(folder/"target/source.wav"))
    rows=[]
    for label,music in [("original-only",final/"stems/music.wav"),("automatic-tones",folder_music)]:
        path=final/(label+".wav")
        write_master(path,mix+decode(music))
        rows.append(dict(version=label,**compare(features(decode(path)),reference)))
    table(result/"harmony-control.csv",rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--case",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    a=p.parse_args()
    control(a.case,a.out)
