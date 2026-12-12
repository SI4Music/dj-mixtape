"""Test time-limited upper-drum cuts after the additive layer experiment."""
import argparse
import hashlib
import json
import sys
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
import soundfile as sf
from scipy.ndimage import binary_closing, gaussian_filter1d
from scipy.signal import firwin, oaconvolve

from meters import SR, band_power, compare, landmarks, mean_level, pitch_classes, pitch_class_error, power_db, summarize
from layer_render import detail_layer, spatial_mix, write_audio
from score import read
from study import digest, save

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grade
from refine_kick import selected_rendition


def score_edits(master_ref, master_base, release_drums, earlier_drums):
    hop = 882
    edges = (4200, 15600)
    p = [mean_level(band_power(x, edges, size=1024, hop=hop))[:, 0]
         for x in (master_ref, master_base, release_drums, earlier_drums)]
    ref, old, target_drums, current_drums = [gaussian_filter1d(x, .85) for x in p]
    delta = power_db(current_drums) - power_db(target_drums)
    whole_delta = power_db(old) - power_db(ref)
    audible = power_db(current_drums) > np.percentile(power_db(current_drums), 90)-22
    mask = binary_closing((delta > 4.) & (whole_delta > 2.) & audible, structure=np.ones(3))
    boundaries = np.flatnonzero(np.diff(np.r_[False, mask, False].astype(int))).reshape(-1, 2)
    edits = []
    for a, b in boundaries:
        if b-a < 2:
            continue
        for i in range(a, b, 15):
            j = min(i+15, b)
            strength = min(float(np.median(delta[i:j]))*.70, float(np.median(whole_delta[i:j]))*1.15)
            if strength >= 2:
                edits.append([round(max(0,(i-.35)*hop/SR),3), round((j+.25)*hop/SR,3),
                              round(min(strength,10),1)])
    return edits


def render_edits(base, drums_path, score, destination):
    if digest(base) != score['baseline_sha256'] or digest(drums_path) != score['drums_sha256']:
        raise ValueError('Reconstructed input checksum differs from score')
    x = read(base)
    d = read(drums_path) * np.float32(score['drum_master_gain'])
    lower = oaconvolve(d, firwin(385,4200,fs=SR).astype('float32')[:, None], mode='same', axes=0)
    upper = d - lower
    envelope = np.zeros(len(x),'float32')
    for start, end, reduction in score['upper_drum_cuts']:
        a, b = max(0,round(start*SR)), min(len(x),round(end*SR))
        if b <= a:
            continue
        t = np.arange(b-a)/SR
        shape = np.minimum(1,t/.010)*np.clip(((b-a-1)/SR-t)/.018,0,1)
        envelope[a:b] = np.maximum(envelope[a:b],shape*(1-10**(-reduction/20)))
    x -= upper * envelope[:,None]
    write_audio(destination,spatial_mix(x,score['space']) + detail_layer(score))


def replay(packet):
    allowed = {packet/'baseline.wav', packet/'drums.wav', packet/'edited.wav'}
    real_open = sf.SoundFile.__init__
    def checked(instance, file, *args, **kwargs):
        if Path(file).resolve() not in allowed:
            raise ValueError('Undeclared replay input')
        return real_open(instance, file, *args, **kwargs)
    sf.SoundFile.__init__ = checked
    def audit(event, args):
        if event == 'subprocess.Popen':
            raise ValueError('Unexpected decoder')
        if event == 'open' and isinstance(args[0], (str, Path)):
            path = Path(args[0]).resolve()
            if path.suffix.lower() in ('.wav','.mp3','.flac') and path not in allowed:
                raise ValueError('Undeclared replay input')
    sys.addaudithook(audit)
    render_edits(packet/'baseline.wav',packet/'drums.wav',json.loads((packet/'score.json').read_text()),packet/'edited.wav')


def evaluate(task):
    work, dest, item = task
    key = item['case_id']
    case = work/key
    selected = selected_rendition(case)
    folder = dest/key
    prior = selected/'render/reconstruction.wav'
    drums = selected/'render/stems/drums.wav'
    baseline, target = [read(p) for p in (prior,case/'target/source.wav')]
    target *= np.sqrt(np.mean(baseline**2,dtype=np.float64)/np.mean(target**2,dtype=np.float64))
    stems = [read(selected/f'render/stems/{k}.wav') for k in ('drums','vocal','music','bass')]
    mixture = stems[0]+stems[1]+stems[2]+stems[3]
    gain = np.sqrt(np.mean(baseline**2,dtype=np.float64)/np.mean(mixture**2,dtype=np.float64))
    earlier_drums = stems[0]*np.float32(gain)
    del stems, mixture
    raw = read(case/'target/source.wav')
    scale = np.sqrt(np.mean(target**2,dtype=np.float64)/np.mean(raw**2,dtype=np.float64))
    for role in ('vocals','other','bass'):
        raw -= read(case/f'target/separated/{role}.wav')
    cuts = score_edits(target,baseline,raw*np.float32(scale),earlier_drums)
    del raw, earlier_drums
    score = json.loads((folder/'layers.json').read_text())
    score.update(upper_drum_cuts=cuts, drum_master_gain=round(float(gain),8), drums_sha256=digest(drums))
    save(folder/'edited-score.json',score)
    render_edits(prior,drums,score,folder/'edited.wav')
    with TemporaryDirectory(dir=folder) as tmp:
        packet = Path(tmp).resolve()
        for name, path in [('baseline.wav',prior),('drums.wav',drums),('score.json',folder/'edited-score.json')]:
            (packet/name).hardlink_to(path)
        subprocess.run([sys.executable,str(Path(__file__).resolve()),'--replay',str(packet)],check=True)
        fingerprint = digest(packet/'edited.wav')
        if fingerprint != digest(folder/'edited.wav'):
            raise ValueError('Edited replay differs')
    test = read(folder/'edited.wav')
    ref = summarize(target)
    scores = compare(ref,summarize(test),landmarks(ref['levels']))
    scores['pitch_class_distance'] = pitch_class_error(pitch_classes(target),pitch_classes(test))
    legacy = grade.compare(grade.features(test),grade.features(target))
    scores.update(low_f1=legacy['low_attack_f1_50ms'],old_mel_db=legacy['time_aligned_log_mel_mae_db'])
    previous = json.loads((folder/'evaluation.json').read_text())
    mix = previous['measures']['combined']
    # Fix the eligibility rule before batch evaluation. Listening preference is a separate result.
    eligible = (scores['accent_f1'] > mix['accent_f1'] and scores['tail_db'] < mix['tail_db']
                and scores['low_f1'] >= mix['low_f1']-.01 and scores['width_db'] <= mix['width_db']+.30
                and scores['transition_db'] <= mix['transition_db']+.30)
    passages=[]
    for row in previous['passages']:
        if row['variant'] != 'combined':
            continue
        a = round(row['start_s']*SR)
        cue = [round((row['landmark_s']-row['start_s'])*100)]
        s = slice(a,a+12*SR)
        passages.append({**row, 'variant':'edited', **compare(summarize(target[s]),summarize(test[s]),cue)})
    save(folder/'edit-evaluation.json',dict(case_id=key,reductions=len(cuts),eligible=eligible,
                                          replay_sha256=fingerprint,measures=scores,passages=passages))
    print(key,len(cuts),eligible,mix['accent_f1'],scores['accent_f1'],flush=True)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path)
    parser.add_argument('--out',type=Path)
    parser.add_argument('--jobs',type=int,default=1)
    parser.add_argument('--case',action='append')
    parser.add_argument('--replay',type=Path)
    args=parser.parse_args()
    if args.replay:
        replay(args.replay.resolve())
    else:
        items=json.loads((args.work/'manifest.json').read_text())
        chosen=[(args.work,args.out,i) for i in items if not args.case or i['case_id'] in args.case]
        with ProcessPoolExecutor(max_workers=args.jobs) as pool:
            list(pool.map(evaluate,chosen))
