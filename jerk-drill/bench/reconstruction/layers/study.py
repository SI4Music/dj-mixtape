"""Score and render every verified release, run both ablations and test release-timed cues."""
import argparse
import csv
import hashlib
import json
import os
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from layer_render import render
from meters import SR, compare, landmarks, pitch_class_error, pitch_classes, summarize
from score import read, transcribe

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import grade
from refine_kick import selected_rendition


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def save(path, obj):
    tmp = path.with_suffix(path.suffix+'.part')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, allow_nan=False, separators=(',', ':')))
    tmp.replace(path)


def replay_worker(baseline, score_file, out):
    import soundfile as sf
    real_open = sf.SoundFile.__init__
    def checked(instance, file, *args, **kwargs):
        path = Path(file).resolve()
        if path != baseline.resolve() and not path.is_relative_to(out.resolve()):
            raise ValueError(f'Undeclared sound file requested: {path.name}')
        return real_open(instance, file, *args, **kwargs)
    def audit(event, args):
        if event == 'subprocess.Popen':
            raise ValueError('External decoding is not part of a layer replay')
        if event == 'open' and isinstance(args[0], (str, bytes, os.PathLike)):
            path = Path(os.fsdecode(args[0])).resolve()
            if path.suffix.lower() in ('.wav', '.flac', '.mp3') and path != baseline.resolve() and not path.is_relative_to(out.resolve()):
                raise ValueError('Requested recording outside the replay packet')
    sf.SoundFile.__init__ = checked
    sys.addaudithook(audit)
    render(baseline, json.loads(score_file.read_text()), out)


def one(args):
    import subprocess
    item, work, dest = args
    key = item['case_id']
    base = work/key
    selected = selected_rendition(base)
    prior = selected/'render/reconstruction.wav'
    folder = dest/key
    folder.mkdir(parents=True, exist_ok=True)
    release = base/'target/source.wav'
    score = transcribe(base, selected)
    score['baseline_sha256'] = digest(prior)
    score_file = folder/'layers.json'
    save(score_file, score)
    render(prior, score, folder, all_variants=True)
    with TemporaryDirectory(dir=folder) as tmp:
        replay = Path(tmp)
        (replay/'baseline.wav').hardlink_to(prior)
        (replay/'score.json').write_bytes(score_file.read_bytes())
        subprocess.run([sys.executable, str(Path(__file__).resolve()), '--replay', str(replay)], check=True)
        rebuilt = digest(replay/'out/combined.wav')
        if rebuilt != digest(folder/'combined.wav'):
            raise ValueError(f'Layer replay mismatch for {key}')
    ref_audio = read(release)
    ref = summarize(ref_audio)
    ref_classes = pitch_classes(ref_audio)
    ref_legacy = grade.features(ref_audio)
    cues = landmarks(ref['levels'])
    cue_seconds = [c/100 for c in cues]
    cue_names = ['release change '+str(i+1) for i in range(len(cues))]
    starts = [round(max(0,min(len(ref_audio)/SR-12,s-5)),2) for s in cue_seconds]
    if key == 'db-6bbc63b179':
        starts.insert(0,144.0)
        cue_seconds.insert(0,150.0)
        cue_names.insert(0,'previously reported passage')
    def passage(a, start):
        left = round(start*SR)
        return a[left:left+12*SR]
    refs = [summarize(passage(ref_audio,s)) for s in starts]
    rows = {}
    passages = []
    for variant, source in (('earlier',prior),('space',folder/'space.wav'),('layers',folder/'layers.wav'),
                            ('combined',folder/'combined.wav')):
        signal = read(source)
        m = compare(ref, summarize(signal), cues)
        m['pitch_class_distance'] = pitch_class_error(ref_classes,pitch_classes(signal))
        if variant in ('earlier','combined'):
            old = grade.compare(grade.features(signal),ref_legacy)
            m.update(old_mel_db=old['time_aligned_log_mel_mae_db'], low_f1=old['low_attack_f1_50ms'])
        rows[variant] = m
        for tag, landmark, start, ref_part in zip(cue_names, cue_seconds, starts, refs):
            # Use the same release-defined centre in all variants, including the locked cue.
            center = [round((landmark-start)*100)]
            passages.append(dict(case_id=key, song=item['song'], label=tag, landmark_s=landmark, start_s=start,
                                 variant=variant, **compare(ref_part,summarize(passage(signal,start)),center)))
        del signal
    events = score['gestures'] + score['counterline']
    kinds = {kind:sum(e['kind']==kind for e in events) for kind in
             ('metal_tick','metal_tail','noise_rise','pitched_pluck','pitched_hold')}
    receipt = dict(case_id=key, song=item['song'], frames=score['frames'], replay_sha256=rebuilt,
                   baseline_sha256=score['baseline_sha256'], events=kinds,
                   cue_s=starts[0], change_s=cue_seconds[0], starts_s=starts, measures=rows, passages=passages)
    save(folder/'evaluation.json', receipt)
    print(key,item['song'],kinds,'width',rows['earlier']['width_db'],rows['combined']['width_db'],flush=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', type=Path)
    p.add_argument('--out', type=Path)
    p.add_argument('--case', action='append')
    p.add_argument('--jobs', type=int, default=1)
    p.add_argument('--replay', type=Path)
    args = p.parse_args()
    if args.replay:
        replay_worker(args.replay/'baseline.wav',args.replay/'score.json',args.replay/'out')
        return
    items = json.loads((args.work/'manifest.json').read_text())
    if args.case and not set(args.case).issubset({i['case_id'] for i in items}):
        p.error('Every case must have a verified full pair')
    tasks=[(i,args.work,args.out) for i in items if not args.case or i['case_id'] in args.case]
    with ProcessPoolExecutor(max_workers=args.jobs) as executor:
        list(executor.map(one,tasks))


if __name__ == '__main__':
    main()
