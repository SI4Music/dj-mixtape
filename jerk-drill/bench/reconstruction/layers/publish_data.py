"""Publish measured results, replay receipts, layer scores and the listening page."""
import argparse
import csv
import html
import json
from pathlib import Path
import shutil

import markdown
import numpy as np

from controls import write_rows

HERE = Path(__file__).resolve().parent
LABELS = {
    'width_db':('Bandwise stereo-width error (dB)',2), 'pan_db':('Signed pan error (dB)',2),
    'air_db':('9–16 kHz error (dB)',2), 'accent_f1':('Upper-accent F1 (higher is closer)',3),
    'tail_db':('Upper-accent tail-depth error (dB)',2), 'transition_db':('Section-change error (dB)',2),
    'pitch_class_distance':('Pitch-class distance',5), 'low_f1':('Low-attack F1 (higher is closer)',3),
    'old_mel_db':('Legacy mono mel error (dB)',2)}
VARIANTS=('earlier','space','layers','combined','edited')


def rows(path):
    with path.open(encoding='utf8') as file:
        return list(csv.DictReader(file))


def median(items,key):
    return float(np.median([float(i[key]) for i in items if i.get(key) not in ('',None)]))


def clock(sec):
    return f'{int(sec)//60}:{int(sec)%60:02}'


def write_flexible(path,items):
    keys=list(dict.fromkeys(k for item in items for k in item))
    write_rows(path,[{k:item.get(k) for k in keys} for item in items])


def assemble(work,study,dest,results):
    manifest=json.loads((work/'manifest.json').read_text())
    catalogue={r['case_id']:r for r in rows(HERE.parent/'results/full-recordings.csv')}
    if set(catalogue)!=set(i['case_id'] for i in manifest):
        raise ValueError('Audio manifest and verified catalogue differ')
    dest.mkdir(exist_ok=True,parents=True)
    results.mkdir(exist_ok=True,parents=True)
    for name in ('controls.csv','vocal-endings.csv','vocal-coverage.csv','vocal-send.csv','vocal-send-score.json'):
        shutil.copyfile(study/name,results/name)
    vocal=json.loads((study/'vocal-audition.json').read_text())
    tracks=[];measures=[];passages=[];scores=[];meters=[]
    for item in manifest:
        key=item['case_id']
        layer=study/key
        release=catalogue[key]
        data=json.loads((layer/'evaluation.json').read_text())
        edit=json.loads((layer/'edit-evaluation.json').read_text())
        audition=json.loads((layer/'auditions.json').read_text())
        best=audition['preferred']
        all_metrics={**data['measures'],'edited':edit['measures']}
        common=dict(case_id=key,song=item['song'],source_genre=release['source_genre'],catalogue_split=release['catalogue_split'])
        for variant in VARIANTS:
            measures.append(dict(**common,variant=variant,**all_metrics[variant]))
        local=data['passages']+edit['passages']
        passages.extend(local)
        scores.append(dict(**common,**data['events'],upper_drum_cuts=edit['reductions'],cuts_eligible=edit['eligible'],
                           baseline_sha256=data['baseline_sha256'],combined_replay_sha256=data['replay_sha256'],
                           cut_replay_sha256=edit['replay_sha256']))
        audition['metrics']=[all_metrics[v] for v in ('earlier',best)]
        for idx,clip in enumerate(audition['clips']):
            entries={r['variant']:r for r in local if r['start_s']==clip['start']}
            a,b=entries['earlier'],entries[best]
            clip['metrics']=[a,b]
            clip['note']=(f"At {clock(clip['center'])}, follow the upper percussion through the change. "
                          f"The earlier version misses {a['accent_misses']} detected accents and adds {a['accent_extras']}. "
                          f"The revision misses {b['accent_misses']} and adds {b['accent_extras']} in these 12 seconds.")
            for name,m in clip['meters'].items():
                meters.append(dict(**common,passage=f'cue-{idx+1}',start_s=clip['start'],version=name,spread_lu=clip['spread_lu'],**m))
        if audition['full']:
            for name,m in audition['full']['meters'].items():
                meters.append(dict(**common,passage='full',start_s=0,version=name,spread_lu=audition['full']['spread_lu'],**m))
        if key==vocal['case_id']:
            audit=vocal['meters']
            audition['vocal']=dict(start=vocal['start'],length=vocal['length'],reason='vocal send',
                  paths={name:f'audio/{key}/vocal/{name}.mp3' for name in ('target','revised','send')},
                  note=f"At {vocal['end_s']:.2f} s, follow the end of the sung phrase. The trial repeats the preceding source vowel into the gap. Listen for whether its colour and rhythm match the release.",
                  metrics=[{k:vocal[f'{variant}_{k}_db'] for k in ('early','late')} for variant in ('earlier','send')],
                  releaseLevels=[round(vocal['release_early_db'],1),round(vocal['release_late_db'],1)])
            for name,m in audit['meters'].items():
                meters.append(dict(**common,passage='vocal',start_s=vocal['start'],version=name,spread_lu=audit['spread_lu'],**m))
        score_dest=dest/'scores'/key
        score_dest.mkdir(exist_ok=True,parents=True)
        for source,name in [('layers.json','combined.json'),('edited-score.json','edited.json')]:
            shutil.copyfile(layer/source,score_dest/name)
        tracks.append(audition)
    write_flexible(results/'recordings.csv',measures)
    write_flexible(results/'passages.csv',passages)
    write_flexible(results/'scores-and-replays.csv',scores)
    write_flexible(results/'playback-levels.csv',meters)
    ctl=rows(results/'controls.csv')
    def cm(edit,field):
        return median([r for r in ctl if r['edit']==edit],field)
    def cohort(field,variant,partition=None):
        return [r for r in measures if r['variant']==variant and (not partition or partition in (r['source_genre'],r['catalogue_split'])) and r.get(field) is not None]
    def metric_table():
        out=['| Complete recordings, track medians | Earlier | Space only | New sounds only | Combined | Closer with combined |',
             '| --- | ---: | ---: | ---: | ---: | ---: |']
        for field,(label,digits) in LABELS.items():
            a,b=[cohort(field,v) for v in ('earlier','combined')]
            better=sum(y[field]>x[field] if field.endswith('f1') else y[field]<x[field] for x,y in zip(a,b))
            vals=[f'{median(c,field):.{digits}f}' if (c:=cohort(field,v)) else '—' for v in VARIANTS[:4]]
            out.append('| '+' | '.join([label,*vals,f'{better}/{len(a)}'])+' |')
        return '\n'.join(out)
    vocal_rows=rows(results/'vocal-endings.csv')
    sends=rows(results/'vocal-send.csv')
    late=lambda r,variant: abs(float(r['release_late_db'])-float(r[variant+'_late_db']))
    n=len(manifest)
    nclips=sum(len(t['clips']) for t in tracks)
    nhold=sum(r['catalogue_split']=='holdout' for r in catalogue.values())
    neligible=sum(s['cuts_eligible'] for s in scores)
    n_vocal_tracks=len(set(r['case_id'] for r in vocal_rows))
    maxspread=max(m['spread_lu'] for m in meters)
    maxtp=max(m['true_peak_dbtp'] for m in meters)
    case=tracks[0]['clips'][0]; ca,cb=case['metrics']
    vpop_ids={r['case_id'] for r in catalogue.values() if r['source_genre']=='V-pop'}
    n_vpop=len(vpop_ids)
    groups=[]
    for name,g in [('V-pop','V-pop'),('Catalogue holdout','holdout')]:
        values=[]
        for f in ('width_db','tail_db','accent_f1','transition_db'):
            v=[median(cohort(f,version,g),f) for version in ('earlier','combined')]
            values.append(f'{v[0]:.3f} → {v[1]:.3f}')
        groups.append('| '+' | '.join([name,*values])+' |')
    regress=[r['song'] for r in cohort('transition_db','combined') if r['transition_db']>next(x['transition_db'] for x in cohort('transition_db','earlier') if x['case_id']==r['case_id'])]
    report=f"""# Arrangement and effects in the drill reconstructions

The study covers {n} complete original-to-release pairs from the 131-pair catalogue, including {n_vpop} V-pop recordings. Every comparison uses the identified drill release as its target. The listening room offers {nclips} twelve-second passages, six complete V-pop comparisons and one eight-second vocal-send trial. All releases, earlier versions and revisions in a comparison use constant gain. The maximum decoded spread was {maxspread:.2f} LU and the highest true peak was {maxtp:.2f} dBTP. [Listen to the reconstructions](index.html)

## What the earlier evaluation missed

On each of 18 real release passages we introduced known mistakes. The median legacy mel error was {cm('swap_lr','old_mel_db'):.3f} dB after swapping left and right. The signed pan meter moved by {cm('swap_lr','pan_db'):.2f} dB. Removing three known cymbal tails changed the legacy mel score by {cm('remove_three','old_mel_db'):.3f} dB while median low-attack F1 was {cm('remove_three','old_low_f1'):.2f}. In the actual event windows, 9–16 kHz error rose to {cm('remove_three','event_air_db'):.2f} dB. These generated edits establish what each meter can detect on a real musical background. They do not identify the instruments in a release.

| Known edit on the same background | At expected tails, 9–16 kHz error | At three other windows, 9–16 kHz error |
| --- | ---: | ---: |
"""+'\n'.join(f"| {label} | {cm(key,'event_air_db'):.2f} dB | {cm(key,'extra_window_air_db'):.2f} dB |" for key,label in [('in_place','In place'),('remove_three','Remove three tails'),('short_decay','Shorten three tails'),('late_320_ms','Delay by 320 ms'),('add_three','Add three tails at the other windows')])+f"""

Moving three known pitched notes up one semitone produced a median local pitch-class distance of {cm('up_one_semitone','cue_pitch_distance'):.3f}. Swapping two two-second phrases produced a median aligned legacy error of {cm('swap_two_phrases','old_mel_db'):.2f} dB. Identity and a 6 dB gain reduction returned zero error at the published precision on the gain-invariant measures. [All {len(ctl)} calibration rows](controls.csv)

## Which changes brought the reconstructions closer

The same transcription rules were applied to all {n} recordings. Space only changes bandwise width and signed position. New sounds only adds timed metallic hits and tails, rising noise and sparse pitched answers. Combined applies both edits. Every earlier master was verified in the preceding study from original audio and a numeric arrangement. All {n} combined renders and {n} upper-drum-cut renders replayed byte for byte using the original-derived inputs and numeric controls. Exact recreation of the published producer session remains unverified.

{metric_table()}

The base kit uses three synthesized drum sounds. A layer count is a poor proxy for reproducing their timing or timbre. A high-band detector also hears consonants and other bright sounds. The units above describe specific properties of the master. Listener preference, intelligibility, groove and actual producer track counts remain unmeasured. [Full-track data](recordings.csv) · [Time-marked passages](passages.csv)

| Group, earlier → combined | Stereo width error, dB | Tail-depth error, dB | Upper-accent F1 | Section-change error, dB |
| --- | ---: | ---: | ---: | ---: |
"""+'\n'.join(groups)+f"""

The {nhold} catalogue holdouts used the same rules as the development tracks. Each named target was available to the transcriber. Selection of a winning version on its own scores gives an optimistic estimate of performance. For that reason the main table compares the fixed combined intervention to the earlier version on every song.

Section-change error increased for {', '.join(regress)}. The cut experiment reduced upper-band energy on the printed drum bus near surplus hits. Only {neligible}/{n} trials met the joint accent, tail and guardrail criteria. The blind player retains the earlier version and chooses the cut trial as its challenger only on those {neligible} songs. Both revisions remain available with labels. [Score events and replay receipts](scores-and-replays.csv) · [Playback meters](playback-levels.csv)

## Two passages to hear

**Chúc Phúc Cho Em, 2:24–2:36.** This diagnostic was fixed in the preceding study. The earlier version reproduced {ca['accent_matches']} detected high accents, missed {ca['accent_misses']} and added {ca['accent_extras']}. The combined pass reproduced {cb['accent_matches']}, missed {cb['accent_misses']} and added {cb['accent_extras']}. Tail-depth error changed from {ca['tail_db']:.2f} to {cb['tail_db']:.2f} dB. Its whole-track low-attack F1 remained 0.349. This leaves part of the drum-and-bass phrasing unresolved. [Hear the same 12 seconds](index.html#db-6bbc63b179/1)

**Thành Đô, 1:41.32.** At this matched phrase ending, late vocal energy relative to the vowel measured {vocal['release_late_db']:.1f} dB on the release estimate and {vocal['earlier_late_db']:.1f} dB on the reconstructed lead. A filtered repeat of the source vowel brought the late value to {vocal['send_late_db']:.1f} dB. Its gain was set using only the earlier 70–210 ms window. The 230–430 ms window was reserved for checking it. Listen for the colour of the tail and whether its repetition feels natural under the beat. [Hear the vocal-send trial](index.html#{vocal['case_id']}/vocal)

## How far the vocal evidence reaches

Only {len(vocal_rows)} endings in {n_vocal_tracks}/{n} recordings met the shared voicing and energy criteria. Just {sum(r['case_id'] in vpop_ids for r in vocal_rows)} eligible endings came from V-pop. Across the eligible endings, median late-tail error was {np.median([late(r,'revised') for r in vocal_rows]):.2f} dB after the spatial and instrumental changes. A known filtered-window echo control added to the same lead changed the late window by a median {median(vocal_rows,'known_echo_late_delta_db'):.2f} dB. Separated voice estimates can include breaths, backing vocals and interference.

The source-vowel send was tested only at the {len(sends)} endings whose early tail was at least 3 dB too quiet. These came from {len(set(r['case_id'] for r in sends))} songs. At the later window, median error moved from {np.median([late(r,'earlier') for r in sends]):.2f} to {np.median([late(r,'send') for r in sends]):.2f} dB. Only {sum(late(r,'send')<late(r,'earlier') for r in sends)}/{len(sends)} improved. The example on Thành Đô was chosen for investigation after the initial diagnosis and is a separate audition. These observations cannot identify a particular delay unit, judge word clarity or establish a preferred version. No human preference results were collected for this study. [Ending coverage](vocal-coverage.csv) · [Measured endings](vocal-endings.csv) · [Send experiment](vocal-send.csv)

[Measurement and rendering method](method.html) · [English production skill](../jerk-drill.zip)
"""
    (results/'report.md').write_text(report)
    def page(title,body):
        rendered=markdown.markdown(body,extensions=['tables','fenced_code'])
        rendered=rendered.replace('<table>','<div class="table-scroll"><table>').replace('</table>','</table></div>')
        return '<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><link rel="stylesheet" href="../listen.css"><link rel="stylesheet" href="layers.css"><main><header><a href="index.html">Arrangement and effects</a></header>'+rendered+'</main></html>'
    (results/'report.html').write_text(page('Arrangement and effects study',report))
    (dest/'method.html').write_text(page('Measurement and rendering method',(HERE/'README.md').read_text().replace('](../results/layers/','](')))
    for path in results.iterdir():
        if path.is_file():
            shutil.copyfile(path,dest/path.name)
    for name in ('player.js','layers.css'):
        shutil.copyfile(HERE/name,dest/name)
    raw=json.dumps(tracks,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    research_link = '<a href="../research/index.html">Kick and 808 study</a>' if (dest.parent/'research/index.html').is_file() else ''
    (dest/'index.html').write_text((HERE/'player.html.in').read_text().replace('__DATA__',raw).replace('__RESEARCH_LINK__',research_link))
    print(f'{n} recordings, {nclips} excerpts, {len(meters)} measured playback files, {maxspread:.2f} LU max spread')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('work','study','out','results'):
        p.add_argument('--'+k, type=Path, required=True)
    a=p.parse_args()
    assemble(a.work,a.study,a.out,a.results)
