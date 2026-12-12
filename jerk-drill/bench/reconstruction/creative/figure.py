"""Plot the estimated lead-register difference and the arrangement against the sung return."""
import argparse
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np


def read(folder,stem):
    return np.loadtxt(folder/("melody_"+stem+".lab"),ndmin=2)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for arg in ("passages","score","out"):p.add_argument("--"+arg,type=Path,required=True)
    a=p.parse_args();score=json.loads(a.score.read_text())
    fig,(mel,voc)=plt.subplots(2,1,figsize=(9.8,5.6),layout="constrained")
    palette={"Release":"#167764","Previous":"#ab491e","Glass answer":"#6b4ea3"}
    for name,folder in [("Release","target-99"),("Previous","baseline-99")]:
        rows=read(a.passages/folder,"instrumental")
        for l,r,n in rows:
            if 99+l>=109:continue
            mel.plot([99+l,min(99+r,109)],[n,n],lw=3,c=palette[name],solid_capstyle="butt")
    mel.set(xlim=(99,109),ylim=(60,99),ylabel="Estimated MIDI note",title="Instrumental line before the singer returns")
    mel.legend(handles=[Line2D([],[],color=palette[n],lw=3,label=n) for n in ("Release","Previous")],ncol=2,loc="lower right")
    for l,r,n in read(a.passages/"target-99","vocal"):
        if l+99<121:voc.plot([99+l,min(121,99+r)],[n,n],lw=2.8,c=palette["Release"],solid_capstyle="butt")
    for scene in score["scenes"]:
        for e in scene["events"]:
            if 106.5<e["at"]<119 and e["midi"] is not None:
                end=min(e["at"]+.26,e["stop"] or 200)
                voc.plot([e["at"],end],[e["midi"],e["midi"]],lw=4,c=palette["Glass answer"],solid_capstyle="butt")
    for l,r in score["vocal_gaps"]:voc.axvspan(l,r,color="#ebe6f5",zorder=0)
    voc.set(xlim=(106.7,119),ylim=(63,80),ylabel="MIDI note",xlabel="Seconds on the published drill timeline",title="The new three-note figure and its two replies")
    voc.legend(handles=[Line2D([],[],color=palette[n],lw=3,label=n) for n in ("Release","Glass answer")],ncol=2,loc="upper left")
    for ax in (mel,voc):
        ax.spines[["top","right"]].set_visible(False);ax.grid(axis="y",alpha=.15);ax.tick_params(labelsize=9)
    fig.savefig(a.out,dpi=145,facecolor="#ffffff")
if __name__=="__main__":main()
