"""Plot physical recall scores and per-song published-reference differences."""
import csv
import json
from pathlib import Path

import matplotlib.pyplot as plt

ROOT=Path(__file__).resolve().parent/"results"


def main():
    summary=json.loads((ROOT/"summary.json").read_text())
    with (ROOT/"creative-published.csv").open() as f:
        songs=list(csv.DictReader(f))
    fig=plt.figure(figsize=(13.1,5.4),layout="constrained",facecolor="white")
    grid=fig.add_gridspec(1,3,width_ratios=[1.05,1.48,1.0],wspace=.10)
    ax=fig.add_subplot(grid[0,0])
    hold=summary["recall"]["holdout"]; total=hold["supported_episodes"]
    for y,(name,key) in enumerate([("No edit","no_edit_pass"),("One commit","one_commit_pass"),("Closed loop","agent_pass")]):
        value=hold["scores"][key]
        ax.barh(y,value/total*100,height=.43,color=["#c6cbd0","#8ba2a9","#207567"][y])
        ax.text(value/total*100+2,y,f"{value}/{total}",va="center",fontsize=10)
    ax.set(yticks=[0,1,2],yticklabels=["No edit","One commit","Closed loop"],ylim=(2.95,-.95),xlim=(0,123),
           xticks=[0,25,50,75,100],xlabel="Supported holdout tasks recovered (%)")
    ax.set_title("Console recall",fontsize=14,loc="left",weight="bold")
    for j,(key,title,label) in enumerate([("low_share_pct","Low-end balance","Change in error (percentage points)"),
                ("vocal_p10_db","Vocal presence","Change in error (dB)")]):
        a=fig.add_subplot(grid[0,j+1])
        a.set_title(title,fontsize=14,loc="left",weight="bold")
        for y,song in enumerate(songs):
            v=float(song["change_in_abs_error_"+key])
            color="#207567" if v<-.0001 else "#a34e35" if v>.0001 else "#697078"
            a.hlines(y,min(v,0),max(v,0),color=color,linewidth=2)
            a.plot(v,y,"o",color=color,markersize=6)
        a.axvline(0,color="#758188",linewidth=.8)
        a.set(yticks=range(len(songs)),yticklabels=[s["song"] for s in songs] if j==0 else [],ylim=(6.7,-.7),
              xlim=(-.16,.42),xticks=[-.1,0,.1,.2,.3,.4],xlabel=label)
    for pane in fig.axes:
        pane.spines[["top","left","right"]].set_visible(False)
        pane.grid(axis="x",color="#e4e8eb",linewidth=.7);pane.set_axisbelow(True)
        pane.tick_params(axis="both",length=0,pad=5,labelsize=9)
    fig.suptitle("Controlled repairs and musical edits",fontsize=21,weight="bold",ha="left",x=.018)
    fig.supxlabel("Release comparisons use seven proposed phrase pairs. Negative changes move closer to the released mix.",
                  fontsize=10,color="#40505a")
    fig.savefig(ROOT/"agent-evaluation.png",dpi=155)
    plt.close(fig)


if __name__=="__main__":
    main()
