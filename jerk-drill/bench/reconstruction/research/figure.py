"""Plot paired, withheld changes for every song in the component-choice experiment."""
import argparse
import csv
from pathlib import Path
import shutil

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np


def draw(results,out=None):
    with (results/'component-results.csv').open() as f:
        rows=[r for r in csv.DictReader(f) if r['scope']=='held-out']
    songs=[]
    for key in dict.fromkeys(r['case_id'] for r in rows):
        case={r['variant']:r for r in rows if r['case_id']==key}
        a=case['earlier'];b=case[a['selected']]
        songs.append((a['cohort'],a['song'],float(a['contrast_db'])-float(b['contrast_db']),
                      float(b['kick_f1_20'])-float(a['kick_f1_20'])))
    songs.sort(key=lambda s:(s[0]!='V-pop design',s[1].casefold()))
    fig,axes=plt.subplots(1,2,sharey=True,figsize=(10,8.1))
    fig.patch.set_facecolor('#fafbf8')
    palette={'V-pop design':'#176d63','other-genre transfer':'#46578d'}
    y=np.arange(len(songs))[::-1]
    for ax,j,title in zip(axes,[2,3],['Reduction in attack-to-tail error (dB)','Change in kick-like onset F1 (20 ms)']):
        ax.set_facecolor('#fafbf8')
        vals=[s[j] for s in songs]
        for yy,s,v in zip(y,songs,vals):
            ax.plot([0,v],[yy,yy],color=palette[s[0]],lw=1.65,alpha=.8)
            ax.scatter(v,yy,color=palette[s[0]],s=32,zorder=3)
        ax.axvline(0,color='#4c5655',lw=.9);ax.axhline(len(y)-6.5,color='#aaaeb0',linewidth=.7)
        ax.set_title(title,fontsize=11,pad=12,loc='left',fontweight='bold')
        ax.grid(axis='x',color='#dce0df',lw=.6);ax.set_axisbelow(True)
        ax.tick_params(axis='both',length=0,labelsize=9,pad=5)
        for side in ('left','right','top'):ax.spines[side].set_visible(False)
        ax.spines['bottom'].set_color('#9ba9a4')
    axes[0].set_yticks(y,labels=[s[1] for s in songs])
    fig.suptitle('How the low-end revision changed each song',x=.045,y=.982,ha='left',fontsize=19,fontweight='bold')
    fig.text(.045,.937,'Positive values move closer to the published drill mix on withheld 10-second windows.',fontsize=10.5)
    fig.text(.045,.903,'V-pop design set (6)',color=palette['V-pop design'],weight='bold')
    fig.text(.275,.903,'Other-genre transfer set (12)',color=palette['other-genre transfer'],weight='bold')
    fig.subplots_adjust(left=.235,right=.97,top=.823,bottom=.075,wspace=.20)
    fig.text(.045,.023,'Kick-like events on commercial masters are estimates from a MIDI-calibrated detector.',fontsize=9,color='#495054')
    dest=results/'song-changes.png'
    fig.savefig(dest,dpi=160,facecolor=fig.get_facecolor());plt.close(fig)
    if out and out.resolve()!=dest.resolve():shutil.copyfile(dest,out)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--results',type=Path,required=True);p.add_argument('--out',type=Path)
    a=p.parse_args();draw(a.results,a.out)
