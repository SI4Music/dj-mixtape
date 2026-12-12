"""Aggregate song-paired evidence, audit catalogue overlaps and build the public room."""
import argparse
from collections import Counter
import csv
import html
import json
from pathlib import Path
import shutil
import unicodedata

import markdown
import numpy as np

from audio_common import HERE,POLICY,sha,table


def read_rows(path):
    with path.open(encoding='utf8') as f:return list(csv.DictReader(f))


def read(path):
    return json.loads(path.read_text())


def med(rows,key):
    vals=[float(v[key]) for v in rows if v.get(key) not in ('',None)]
    return float(np.median(vals)) if vals else None


def interval(a,b,higher):
    pair=[(x,y) for x,y in zip(a,b) if x is not None and y is not None]
    if not pair:return dict(n=0)
    old,new=np.asarray(pair).T
    difference=(new-old) if higher else (old-new)
    rng=np.random.default_rng(912)
    samples=rng.choice(difference,(10000,len(pair)),replace=True)
    lo,hi=np.percentile(np.median(samples,axis=1),[2.5,97.5])
    return dict(n=len(pair),earlier=round(float(np.median(old)),5),revised=round(float(np.median(new)),5),
                paired_median_improvement=round(float(np.median(difference)),5),ci_low=round(float(lo),5),
                ci_high=round(float(hi),5),improved=int((difference>0).sum()),worsened=int((difference<0).sum()))


def clock(t):
    return f'{int(t)//60}:{int(t)%60:02}'


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC',s).casefold().split())


def audit(room,results):
    catalogue=read_rows(HERE.parents[1]/'corpus.csv')
    covered={r['case_id']:r for r in read_rows(room/'full-recordings.csv')}
    report=[];summary={}
    for scope,subset in [('all 131',catalogue),('verified full pairs',[r for r in catalogue if r['case_id'] in covered])]:
        groups={k:{s:{norm(r[k]) for r in subset if r['split']==s and r[k]} for s in ('development','holdout')} for k in ('primary_artist','drill_uploader')}
        overlaps={k:v['development']&v['holdout'] for k,v in groups.items()}
        summary[scope]={k:sorted(v) for k,v in overlaps.items()}
        for r in subset:
            key=r['case_id'];verified=key in covered
            s=read(room/'scores'/key/'arrangement.json') if verified else {}
            report.append(dict(scope=scope,case_id=key,song=r['song'],split=r['split'],primary_artist=r['primary_artist'],
                               uploader=r['drill_uploader'],source_genre=r['source_genre'],full_audio=verified,
                               artist_in_both_splits=norm(r['primary_artist']) in overlaps['primary_artist'],
                               uploader_in_both_splits=norm(r['drill_uploader']) in overlaps['drill_uploader'],
                               original_sha256=s.get('original_sha256',''),target_sha256=s.get('target_sha256','')))
    table(results/'split-audit.csv',report)
    paired=[r for r in report if r['scope']=='verified full pairs']
    for field in ('original_sha256','target_sha256'):
        dev={r[field] for r in paired if r['split']=='development'}
        test={r[field] for r in paired if r['split']=='holdout'}
        summary['verified full pairs'][field]=sorted(dev&test)
    return summary


def html_page(title,body):
    rendered=markdown.markdown(body,extensions=['tables','fenced_code'])
    rendered=rendered.replace('<table>','<div class="table-scroll"><table>').replace('</table>','</table></div>')
    return ('<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>'+html.escape(title)+'</title><link rel="stylesheet" href="../listen.css"><link rel="stylesheet" href="research.css"></head>'
            '<body><main><header><a href="index.html">Kick and 808</a></header>'+rendered+'</main></body></html>')


def build(room,work,results,out):
    out.mkdir(exist_ok=True,parents=True)
    catalogue=read_rows(room/'full-recordings.csv');component=[];runs=[];traces=[];recordings=[];component_rows=[];meters=[];songs=[]
    for row in catalogue:
        key=row['case_id']
        for suite in (['release-reconstruction','current-vpop'] if row['source_genre']=='V-pop' else ['release-reconstruction']):
            folder=work/suite/key;r=read(folder/'receipt.json')
            runs.append(r)
            for v,regions in r['grades'].items():
                for scope,m in regions.items():
                    recordings.append(dict(case_id=key,song=r['song'],suite=suite,split=r['split'],variant=v,scope=scope,**m))
            for decision in r['decisions']:
                traces.append(dict(case_id=key,song=r['song'],suite=suite,split=r['split'],
                                   protocol_sha256=r['policy_sha256'],meter_sha256=r['model_sha256'],
                                   committed_replay_pcm_sha256=r['replay_pcm_sha256'] if decision['seed']==17 else None,
                                   source_edit_events=r['events'],per_variant_print_and_read_seconds=r['print_and_reopen_s'],
                                   held_out_blocks=[[i*10,(i+1)*10] for i in range(1,int(r['seconds']//10),2)],**decision))
        suite='current-vpop' if row['source_genre']=='V-pop' else 'release-reconstruction'
        folder=work/suite/key;c=read(folder/'component-receipt.json');component.append(c)
        for v,regions in c['measures'].items():
            for scope,m in regions.items():component_rows.append(dict(case_id=key,song=row['song'],cohort=c['cohort'],split=c['split'],variant=v,scope=scope,selected=c['selected'],**m))
        item=read(folder/'listening.json')
        if item.get('selected')!=c['selected']:raise ValueError('Listening files are from an earlier component policy')
        reg=c['measures']['earlier']['audition'];new=c['measures'][c['selected']]['audition']
        if reg['reference_accents']:
            item['note']=(f"The release has {reg['reference_accents']} detected kick-like accents in this passage. "
                          f"Attack-to-tail error moves from {reg['contrast_db']:.2f} to {new['contrast_db']:.2f} dB. "
                          "Switch versions as the vowel follows the low hit.")
        else:
            item['note']=("The calibrated probe found no reference kick-like event here. The low-spectrum error changes from "
                          f"{reg['low_spectrum_db']:.2f} to {new['low_spectrum_db']:.2f} dB. "
                          "Listen to the low hits directly. Event-relative timing and decay are unscored in this passage.")
        item['full_note']="The selected full mix reshapes existing low-end attacks and tails." if c['selected']=='reshape' else "The full mix uses the action identified in the score."
        for mode in ('clip','full'):
            audit_item=item.get(mode)
            if not audit_item:continue
            for v,m in audit_item['meters'].items():
                meters.append(dict(case_id=key,song=row['song'],mode=mode,variant=v,spread_lu=audit_item['spread_lu'],**m))
        location=out/'scores'/key;location.mkdir(parents=True,exist_ok=True)
        for file in ('mix-score.json','component-receipt.json','receipt.json'):
            shutil.copyfile(folder/file,location/file)
        songs.append(item)
    songs.sort(key=lambda r:(r['id']!='db-731eb26433',r['id']!='db-6bbc63b179',r['song']))
    reps=results/'policy-traces.jsonl'
    reps.write_text(''.join(json.dumps(r,ensure_ascii=False,separators=(',',':'))+'\n' for r in traces))
    table(results/'strength-results.csv',recordings);table(results/'component-results.csv',component_rows);table(results/'playback-levels.csv',meters)
    table(results/'component-choices.csv',[dict(case_id=c['case_id'],song=c['song'],cohort=c['cohort'],split=c['split'],selected=c['selected'],
                                                scout_reference_events=c['measures']['reshape']['scout']['reference_accents'],
                                                scout_reshape_contrast_db=c['measures']['reshape']['scout']['contrast_db'],
                                                scout_pulse_contrast_db=c['measures']['with_pulses']['scout']['contrast_db'],
                                                replay_pcm_sha256=c['replay_pcm_sha256'],protocol_sha256=c['policy_sha256']) for c in component])
    split=audit(room,results)
    fields=('contrast_db','low_spectrum_db','old_f1_50','kick_f1_20','kick_f1_50','upper_db')
    intervals=[]
    for suite in ('release-reconstruction','current-vpop'):
        for split_kind in ('all','holdout'):
            cases=[r for r in runs if r['suite']==suite and (split_kind=='all' or r['split']==split_kind)]
            for field in fields:
                a=[r['grades']['keep']['held-out'][field] for r in cases]
                b=[r['grades'][r['decisions'][0]['picked']]['held-out'][field] for r in cases]
                intervals.append(dict(policy='strength selector',cohort=suite,split=split_kind,metric=field,**interval(a,b,'f1' in field)))
    for cohort in ('V-pop design','other-genre transfer'):
        for grouping in ('all','holdout'):
            cases=[r for r in component if r['cohort']==cohort and (grouping=='all' or r['split']==grouping)]
            for field in fields:
                a=[r['measures']['earlier']['held-out'][field] for r in cases]
                b=[r['measures'][r['selected']]['held-out'][field] for r in cases]
                intervals.append(dict(policy='component choice',cohort=cohort,split=grouping,metric=field,**interval(a,b,'f1' in field)))
    table(results/'song-paired-intervals.csv',intervals)
    def part(cohort,field,policy='component choice',sp='all'):
        return next(r for r in intervals if (r['cohort'],r['metric'],r['policy'],r['split'])==(cohort,field,policy,sp))
    def show(cohort,field):
        r=part(cohort,field);digits=3 if 'f1' in field else 2
        return f"{r['earlier']:.{digits}f} → {r['revised']:.{digits}f}"
    clean=read_rows(results/'decision-controls.csv')
    def control(condition):
        items=[r for r in clean if r['condition']==condition]
        return f"| {condition.title()} | {len(items)} | {sum(r['picked']=='keep' for r in items)} | {sum(r['passed']=='True' for r in items)} | {med(items,'heldout_improvement_db'):.2f} |"
    corpus=read_rows(results/'kit-manifest.csv');cal=read_rows(results/'kit-calibration.csv')
    gtest=[r for r in cal if r['role']=='test']
    def cal_rows(condition,det,ms):
        return [r for r in gtest if (r['condition'],r['detector'],r['tolerance_ms'])==(condition,det,str(ms))]
    def mf(condition,det,ms):
        return np.mean([float(r['f1']) for r in cal_rows(condition,det,ms)])
    kit_summary='\n'.join('| '+label+' | '+' | '.join(f'{mf(cond,d,ms):.3f}' for d in ('legacy_low_peak','labelled_kick_probe') for ms in (20,50))+' |'
                          for cond,label in [('drum_kit','Recorded kit'),('kit_plus_bass','Same kit plus gliding bass')])
    fp=[sum(int(r['surplus']) for r in cal_rows('bass_only',d,20)) for d in ('legacy_low_peak','labelled_kick_probe')]
    sruns=[r for r in runs if r['suite']=='release-reconstruction']
    cpass=sum(r['decisions'][0]['end_state_pass'] for r in sruns)
    allpass=sum(all(d['end_state_pass'] for d in r['decisions']) for r in sruns)
    same=sum(len({d['picked'] for d in r['decisions']})==1 for r in sruns)
    chose_strong=sum(r['decisions'][0]['picked']=='strong' for r in sruns)
    strongcalls=sum(r['decisions'][0]['renders_requested'] for r in sruns)
    bad=[r['song'] for r in sruns if not r['decisions'][0]['end_state_pass']]
    pre=part('release-reconstruction','contrast_db','strength selector')
    hold=part('release-reconstruction','contrast_db','strength selector','holdout')
    accents=read_rows(results/'midi-accent-controls.csv')
    def ac(condition,f):
        return med([r for r in accents if r['condition']==condition],f)
    ranked=read_rows(results/'release-accents.csv');ranked=[r for r in ranked if r['phase']=='earlier' and r['suite']=='release-reconstruction']
    tested=cal_rows('drum_kit','legacy_low_peak',20)
    nlabel=sum(int(r['n_reference']) for r in tested)
    ab=read_rows(results/'vpop-ablation.csv')
    def av(v,k):return med([r for r in ab if r['variant']==v and r['scope']=='held-out'],k)
    components_kept=sum(c['selected']=='with_pulses' for c in component)
    below=sum(c['measures']['reshape']['scout']['reference_accents']<8 for c in component)
    vci=part('V-pop design','contrast_db');tci=part('other-genre transfer','contrast_db')
    t_timing=part('other-genre transfer','kick_f1_20')
    isolated=read_rows(results/'input-isolation.csv')
    sp=max(float(r['spread_lu']) for r in meters);tp=max(float(r['true_peak_dbtp']) for r in meters)
    examples=[]
    for key in ('db-731eb26433','db-6bbc63b179'):
        i=next(s for s in songs if s['id']==key)
        examples.append(f"**{i['song']}, {clock(i['start'])}–{clock(i['start']+12)}.** {i['note']} [Hear the passage](index.html#{key}/excerpt)")
    uploader=split['verified full pairs']['drill_uploader']
    n_observed=sum(r['grades']['keep']['held-out']['reference_accents']>=10 for r in sruns)
    report=f"""# What improved in the drill reconstructions

This study tested whether the earlier mixes missed the time, emphasis or decay of a low hit, and whether a repeatable decision process improved the committed sound. The catalogue contains 131 original-to-drill pairs. Eighteen have complete source-and-release pairs for this test. The six current V-pop mixes revisit six of those songs using the most recently published audio. The remaining twelve supplied a separate transfer test for choosing whether to add new kick pulses. [Listen to the study](index.html) · [Research and methods](evidence.html)

## Calibrate the evaluator before using it

We recovered {len(corpus)} usable recorded-kit and human-played MIDI pairs across {len(set(r['drummer'] for r in corpus))} performers. Five otherwise eligible WAV archive entries for drummer 2 were empty. The partition uses {sum(r['role']=='training' for r in corpus)} training performances, {sum(r['role']=='validation' for r in corpus)} for selecting the decision threshold, and {len(tested)} performances from three other drummers for final testing. Those twelve contain {nlabel} labelled kick hits after the edge trim. The F1 values below are unweighted means over performances. The synthesized bass challenge adds no kick events.

| Held-out input | Earlier 20 ms | Earlier 50 ms | MIDI-trained 20 ms | MIDI-trained 50 ms |
| --- | ---: | ---: | ---: | ---: |
{kit_summary}

On the twelve bass-only signals the earlier detector returned {fp[0]} false kick hits and the MIDI-trained probe returned {fp[1]}. The latter still mistakes some bass articulations for kicks. Use its output on commercial releases as a proxy with an explicit event count. [Kit manifest](kit-manifest.csv) · [Detection results](kit-calibration.csv)

The velocity foil reverses the low-frequency emphasis of strong and weak hits at the same MIDI times. Median 20 ms onset F1 was {ac('original_kit','labelled_onset_f1_20ms'):.3f} before the change and {ac('same_times_inverted_accents','labelled_onset_f1_20ms'):.3f} afterwards. Agreement with the stronger of two adjacent MIDI hits fell from {ac('original_kit','louder_hit_accuracy'):.1%} to {ac('same_times_inverted_accents','louder_hit_accuracy'):.1%}. This exploratory check is sensitive to an error that the timing metric largely misses. On the 18 commercial masters just {sum(int(x['eligible_pairs'])>0 for x in ranked)} songs supplied any qualifying adjacent pairs in withheld blocks, totalling {sum(int(x['eligible_pairs']) for x in ranked)} pairs. The accent rank has insufficient coverage for a promotion decision. [MIDI accent controls](midi-accent-controls.csv) · [Commercial accent coverage](release-accents.csv)

## Can the decision policy beat a fixed edit?

The strength selector receives three 10-second scouting blocks, tries a moderate repair and can try a stronger one. It never sees the odd-numbered blocks used to grade its choice. The transcription stage does see the target recording, including those times, and emits sparse parameters for an original-derived renderer. The target is required for this reconstruction task. In the uniform 18-song suite the selector picked strong on {chose_strong}/18 songs and requested {strongcalls} candidate renders. Applying the same strength to every song gave the same selected outcome for those {chose_strong}. The decision policy earned no accuracy credit beyond that fixed baseline.

The primary withheld measure compares attack-to-tail contrast in the lower spectrum around independently detected release events. The earlier and selected song medians were {pre['earlier']:.2f} and {pre['revised']:.2f} dB. The median paired improvement was {pre['paired_median_improvement']:.2f} dB with a song-resampled 95% interval of {pre['ci_low']:.2f} to {pre['ci_high']:.2f} dB. Only {n_observed}/18 songs had at least ten eligible reference events in these blocks. Across the four source-artist holdouts the medians were {hold['earlier']:.2f} and {hold['revised']:.2f} dB. Four songs support a descriptive check only.

The published observation seed passed the predeclared outcome and guardrail criteria for {cpass}/18 songs. The other result was {', '.join(bad) or 'none'}. {allpass}/18 passed across all three observation draws. {same}/18 selected the same action on every draw. The draws vary the scouting passages of a deterministic controller. No independent LLM-agent reliability estimate is inferred. The renderer reproduced all {len(runs)} tested source-derived strength outputs and all {len(component)} final component choices from the earlier MP3 and a numerical score alone. All {len(isolated)} final renders were also replayed with file and decoder input checks. Supplying the release in place of the required baseline was rejected for every song. [Instrumented replay](input-isolation.csv) · [Decision traces](policy-traces.jsonl) · [All intervention results](strength-results.csv) · [Frozen strength protocol](protocol.json)

The known-edit suite used actual 60-second release extracts. Its three observation blocks and three grading blocks cover alternate 10-second intervals. A keep passes if the committed PCM matches the input. A repair must lower withheld low-spectrum error by at least 0.15 dB and keep the upper guard within 0.28 dB. These constitute {len(clean)} separate tasks across the same 18 recordings.

| Known input condition | Tasks | Kept input | Passed | Median low-spectrum improvement, dB |
| --- | ---: | ---: | ---: | ---: |
"""+'\n'.join(control(c) for c in POLICY['control_types'])+f"""

The timing controls test an edit in the requested direction. Passing them establishes improved low-frequency envelopes. It does not establish that every original sample was restored or that timing perception improved for a listener. [All 90 known-edit traces](decision-controls.csv)

## Which production change mattered?

On the six current V-pop mixes, the earlier median withheld attack-to-tail error was {av('keep','contrast_db'):.2f} dB. Adding synthesized pulses on their own gave {av('pulse','contrast_db'):.2f} dB. Reshaping the attack and sustain of existing low frequencies gave {av('reshape','contrast_db'):.2f} dB. Combining both gave {av('strong','contrast_db'):.2f} dB. This ablation prompted a second, exploratory rule. Keep the reshaped low end unless adding a pulse improves scouting contrast by at least 0.20 dB on at least eight detected release accents while passing two spectral guards. Freeze that rule and then test the component choice on twelve songs from other genres. [V-pop component removals](vpop-ablation.csv) · [Component rule](pulse-policy.json)

| Withheld song medians, earlier → final | V-pop design set, 6 | Other-genre transfer, 12 |
| --- | ---: | ---: |
| Attack-to-tail error, dB | {show('V-pop design','contrast_db')} | {show('other-genre transfer','contrast_db')} |
| Low-spectrum error, dB | {show('V-pop design','low_spectrum_db')} | {show('other-genre transfer','low_spectrum_db')} |
| Earlier low-peak F1 at 50 ms | {show('V-pop design','old_f1_50')} | {show('other-genre transfer','old_f1_50')} |
| MIDI-trained kick-like F1 at 20 ms | {show('V-pop design','kick_f1_20')} | {show('other-genre transfer','kick_f1_20')} |
| Upper guard, dB | {show('V-pop design','upper_db')} | {show('other-genre transfer','upper_db')} |

New synthesized pulses passed on {components_kept}/18 songs. {below}/18 scouting sets contained fewer than eight detected reference hits. The test therefore often lacked evidence to promote a pulse. An always-reshape policy matched the delivered choice on {sum(c['selected']=='reshape' for c in component)}/18 songs. The median paired change in contrast error was {vci['paired_median_improvement']:.2f} dB on the six V-pop songs (95% paired bootstrap {vci['ci_low']:.2f} to {vci['ci_high']:.2f}) and {tci['paired_median_improvement']:.2f} dB on the other twelve ({tci['ci_low']:.2f} to {tci['ci_high']:.2f}). On the other-genre cohort the separate 20 ms timing medians fell from {t_timing['earlier']:.3f} to {t_timing['revised']:.3f}. Looking within each song, {t_timing['improved']}/12 improved and the median paired change was {t_timing['paired_median_improvement']:+.3f}, with a 95% interval from {t_timing['ci_low']:+.3f} to {t_timing['ci_high']:+.3f}. A general timing improvement remains uncertain. [Per-song choices](component-choices.csv) · [Paired intervals and denominators](song-paired-intervals.csv) · [Whole-song, scout and passage data](component-results.csv)

![Paired changes in decay contrast and strict timing by song](song-changes.png)

## Listen to the difference

"""+'\n\n'.join(examples)+f"""

The public room includes 18 comparisons of twelve-second excerpts and six full-length V-pop revisions. It provides separately audible components when available. Maximum loudness spread after decoding was {sp:.2f} LU. The highest encoded true peak was {tp:.2f} dBTP. The blind block randomizes a real comparison, an identical pair and a timing foil. Its two questions cover low-end fidelity and vocal masking. Listener responses stay local until exported. No listener or producer preference was measured for this report. [Listen blind](index.html#db-731eb26433/blind) · [Decoded playback measurements](playback-levels.csv)

## Coverage and reproducibility

The frozen catalogue split groups original artists. Among the 18 complete pairs, {len(split['verified full pairs']['primary_artist'])} normalized primary-artist strings, {len(split['verified full pairs']['original_sha256'])} original audio hashes and {len(split['verified full pairs']['target_sha256'])} target audio hashes occurred on both sides. {len(uploader)} upload credits span development and holdout. An upload credit can be a channel or distributor. This is an explicit limitation on claims about unseen producers. The six V-pop repeats are reported as a separate baseline cohort. The kit calibration performances do not increase the count of original-to-drill pairs. [Catalogue and split audit](split-audit.csv)

The source review maps published findings to implemented decisions and scope limits. The procedures, protocols, model coefficients, decisions, numerical scores and audio replay commands are available in the English skill. [Academic review](evidence.html) · [Reproduction instructions](method.html) · [Research data and scores](research-packet.zip) · [Download the skill](../jerk-drill.zip)
"""
    (results/'report.md').write_text(report)
    for f in results.iterdir():
        if f.is_file():shutil.copyfile(f,out/f.name)
    for file in ('research.css','player.js','protocol.json','pulse-policy.json'):
        shutil.copyfile(HERE/file,out/file)
    (out/'report.html').write_text(html_page('Drill Bench research results',report))
    (out/'evidence.html').write_text(html_page('Research behind Drill Bench',(HERE/'evidence.md').read_text()))
    m=(HERE/'README.md').read_text().replace('](evidence.md)','](evidence.html)').replace('](results/report.md)','](report.html)')
    (out/'method.html').write_text(html_page('Reproduce the low-end study',m))
    data=json.dumps(songs,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')
    (out/'index.html').write_text((HERE/'listen.html.in').read_text().replace('__DATA__',data))
    print(len(runs),'paired runs;',len(component),'component replays;',round(sp,3),'LU maximum playback spread.')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    for k in ('room','work','results','out'):p.add_argument('--'+k,type=Path,required=True)
    a=p.parse_args();build(a.room.resolve(),a.work,a.results,a.out)
