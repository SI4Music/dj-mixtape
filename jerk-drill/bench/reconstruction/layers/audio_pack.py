"""Build level-audited blind excerpts and full-length V-pop revisions for the existing room."""
import argparse
import csv
import json
from pathlib import Path
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from study import save

HERE = Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from audition import export_pair, measure
from refine_kick import selected_rendition


def export_full(prior, target, revision, dest, key):
    old_paths = {'target':prior/'listening/full/target.mp3', 'earlier':prior/'listening/full/reconstruction.mp3'}
    meters = {k:measure(p) for k,p in old_paths.items()}
    dest.mkdir(parents=True, exist_ok=True)
    goal = sum(m['lufs_i'] for m in meters.values()) / len(meters)
    gain = goal - measure(revision)['lufs_i']
    out = dest/'revised.mp3'
    for _ in range(3):
        subprocess.run(['ffmpeg','-v','error','-nostdin','-y','-i',str(revision),'-map','0:a:0',
                        '-map_metadata','-1','-af',f'volume={gain:.5f}dB','-c:a','libmp3lame',
                        '-b:a','192k','-ar','44100',str(out)],check=True)
        meters['revised'] = measure(out)
        delta = goal-meters['revised']['lufs_i']
        if abs(delta) <= .04:
            break
        gain += delta
    spread = max(m['lufs_i'] for m in meters.values()) - min(m['lufs_i'] for m in meters.values())
    if spread <= .2 and max(m['true_peak_dbtp'] for m in meters.values()) <= -1.2:
        paths = {k:'../audio/'+key+'/full/'+p.name for k,p in old_paths.items()}
        paths['revised'] = 'audio/'+key+'/full/revised.mp3'
        return dict(spread_lu=round(spread,3),meters=meters,paths=paths)
    files = {'target':target,'earlier':prior/'render/reconstruction.wav','revised':revision}
    audit = export_pair(files,dest,'192k')
    audit['paths'] = {k:f'audio/{key}/full/{k}.mp3' for k in files}
    return audit


def pack(task):
    work, exp, public, item, vpop = task
    key = item['case_id']
    case, layer = work/key, exp/key
    earlier = selected_rendition(case)
    targets = {'target':case/'target/source.wav','earlier':earlier/'render/reconstruction.wav',
               **{v:layer/(v+'.wav') for v in ('space','layers','combined','edited')}}
    study = json.loads((layer/'evaluation.json').read_text())
    edit = json.loads((layer/'edit-evaluation.json').read_text())
    best = 'edited' if edit['eligible'] else 'combined'
    clips = []
    passages = [r for r in study['passages'] if r['variant']=='earlier']
    selected = passages[:1]
    if vpop:
        duration = study['frames']/44100
        interior = [p for p in passages[1:] if .20*duration <= p['landmark_s'] <= .80*duration
                    and abs(p['start_s']-passages[0]['start_s']) >= 7]
        if interior:
            selected.append(interior[0])
    existing = layer/'auditions.json'
    previous = json.loads(existing.read_text()) if existing.is_file() else {}
    for idx, cue in enumerate(selected):
        if idx < len(previous.get('clips',[])) and previous['clips'][idx]['start'] == cue['start_s']:
            old = previous['clips'][idx]
            if all((public/p).is_file() for p in old['paths'].values()):
                clips.append(old)
                continue
        stem = f'audio/{key}/cue-{idx+1}'
        receipt = export_pair(targets,public/stem,'160k',cue['start_s'],12)
        receipt.update(start=cue['start_s'],center=cue['landmark_s'],length=12,reason=cue['label'],
                       paths={k:stem+'/'+k+'.mp3' for k in targets})
        clips.append(receipt)
    full = previous.get('full') if previous.get('preferred') == best else None
    if vpop and (not full or not all((public/p).is_file() for p in full['paths'].values())):
        full = export_full(earlier,targets['target'],targets[best],public/'audio'/key/'full',key)
    result=dict(id=key,song=item['song'],artist=item['source_artist'],release=item['release_url'],
                original=item['original']['page'],edition=item['target']['recording_title'],
                preferred=best,clips=clips,full=full,duration=round(study['frames']/44100,3))
    save(layer/'auditions.json',result)
    print('Encoded',key,item['song'],'full' if full else 'excerpt',flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    for k in ('work','study','out','catalogue'):
        parser.add_argument('--'+k,type=Path,required=True)
    parser.add_argument('--jobs',type=int,default=2)
    parser.add_argument('--case',action='append')
    args=parser.parse_args()
    with args.catalogue.open() as stream:
        vpop={r['case_id'] for r in csv.DictReader(stream) if r['source_genre']=='V-pop'}
    items=json.loads((args.work/'manifest.json').read_text())
    tasks=[(args.work,args.study,args.out,i,i['case_id'] in vpop) for i in items if not args.case or i['case_id'] in args.case]
    with ThreadPoolExecutor(max_workers=args.jobs) as pool:
        list(pool.map(pack,tasks))
