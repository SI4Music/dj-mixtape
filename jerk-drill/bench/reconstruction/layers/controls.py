"""Calibrate old and new meters against known edits on real release passages."""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, sosfilt

from meters import SR, compare, pitch_classes, pitch_class_error, summarize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import grade


def write_rows(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf8') as stream:
        out = csv.DictWriter(stream, fieldnames=list(rows[0]))
        out.writeheader()
        out.writerows(rows)


def run(work, out):
    rows = []
    for item in json.loads((work / 'manifest.json').read_text()):
        key = item['case_id']
        path = work / key / 'target/source.wav'
        total = sf.info(path).frames
        start = round((total - 12 * SR) * .42)
        bed, sr = sf.read(path, start=start, frames=12 * SR, dtype='float32', always_2d=True)
        if sr != SR or len(bed) != 12 * SR:
            raise ValueError(key)
        rng = np.random.default_rng(37)
        t = np.arange(round(.52 * SR), dtype=np.float32) / SR
        noise = sosfilt(butter(4, (9400, 15300), fs=SR, btype='bandpass', output='sos'),
                        rng.normal(0, 1, len(t))).astype('float32')
        noise /= np.sqrt(np.mean(noise ** 2))
        fx = noise * np.minimum(1, t / .012) * np.exp(-t / .15) * np.sqrt(np.mean(bed ** 2)) * .7
        fx = np.stack([fx, .58 * fx], axis=1)

        def marked(times, wave=fx):
            x = bed.copy()
            for sec in times:
                a = round(sec * SR)
                x[a:a+len(wave)] += wave
            return x

        hits = (2., 5., 8.)
        foils = (3.5, 6.5, 9.5)
        marked_bed = marked(hits)
        short = fx * np.exp(-np.maximum(t-.035, 0)/.020)[:, None]
        def tone(midi):
            wave = np.sin(2*np.pi*(440*2**((midi-69)/12))*t)
            env = np.minimum(1,t/.015)*np.minimum(1,(t[-1]-t)/.055)
            return np.tile((wave*env*np.sqrt(np.mean(bed**2))*.62)[:,None],(1,2)).astype('float32')
        tonal_bed = marked(hits,tone(74))
        swapped = bed.copy()
        one, two = slice(2*SR,4*SR), slice(7*SR,9*SR)
        fade = np.minimum(1,np.arange(2*SR)/(.020*SR))
        fade = np.minimum(fade,fade[::-1]).astype('float32')[:,None]
        swapped[one] += (bed[two]-bed[one])*fade
        swapped[two] += (bed[one]-bed[two])*fade
        for group, reference, variants in (
            ('unaltered release', bed, {'identity': bed, 'minus_6_db': bed * 10 ** (-6 / 20),
                                       'swap_lr': bed[:, ::-1].copy(),'swap_two_phrases': swapped}),
            ('release plus three known cymbal tails', marked_bed,
             {'in_place': marked_bed, 'remove_three': bed, 'late_320_ms': marked([s+.32 for s in hits]),
              'short_decay': marked(hits,short), 'add_three': marked(hits+foils)}),
            ('release plus three pitched notes',tonal_bed,{'correct_notes':tonal_bed,
             'up_one_semitone':marked(hits,tone(75)), 'remove_notes':bed})):
            ref = summarize(reference)
            legacy = grade.features(reference)
            ref_pitch = pitch_classes(reference)
            for name, test in variants.items():
                calc = ref if test is reference else summarize(test)
                g = grade.compare(legacy if test is reference else grade.features(test), legacy)
                m = compare(ref, calc)
                def error_at(times):
                    return round(float(np.mean([np.mean(abs(ref['levels'][int(s*100):int(s*100)+36, -1] -
                                                            calc['levels'][int(s*100):int(s*100)+36, -1]))
                                                for s in times])), 4)
                pitch = ref_pitch if test is reference else pitch_classes(test)
                mask = np.zeros(len(pitch), dtype=bool)
                for sec in hits:
                    mask[int(sec*10):int(sec*10)+5] = True
                rows.append(dict(case_id=key, song=item['song'], passage_s=round(start/SR, 3), reference=group,
                                 edit=name, old_mel_db=g['time_aligned_log_mel_mae_db'],
                                 old_low_f1=g['low_attack_f1_50ms'], cue_pitch_distance=pitch_class_error(ref_pitch[mask],pitch[mask]), event_air_db=error_at(hits),
                                 extra_window_air_db=error_at(foils), **m))
    write_rows(out, rows)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work', required=True, type=Path)
    parser.add_argument('--out', required=True, type=Path)
    args = parser.parse_args()
    run(args.work, args.out)
