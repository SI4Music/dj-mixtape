"""Render a saved layer score from the original-derived baseline master alone."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, firwin, oaconvolve, sosfilt

from meters import SR


def spatial_mix(x, space):
    mid = x.mean(axis=1)
    side = (x[:, 0]-x[:, 1]) * .5
    result = side.copy()
    edges = space['edges_hz']
    knots = np.asarray(space['knots_s']) * SR
    controls = [np.asarray(space[k]) for k in ('side_gain', 'mid_projection', 'diffuse_send')]
    prev = None
    # Complementary linear-phase bands telescope to the input with unity controls.
    # Only the side channel is modified, preserving the complete mono fold-down.
    for idx in range(len(edges)-1):
        if idx == len(edges)-2:
            upper = np.column_stack((mid, side))
        else:
            kernel = firwin(385, edges[idx+1], fs=SR).astype('float32')
            upper = oaconvolve(np.column_stack((mid, side)), kernel[:, None], mode='same', axes=0)
        band = upper if prev is None else upper - prev
        prev = upper
        if idx == 0:
            continue
        m, s = band[:, 0], band[:, 1]
        tap = (0, 757, 443, 277)[idx]
        reflect = np.zeros(len(m), 'float32')
        reflect[tap:] = m[:-tap] * .82
        reflect[2*tap:] -= m[:-2*tap] * .47
        for a in range(0, len(x), 2*SR):
            sl = slice(a, min(a+2*SR, len(x)))
            t = np.arange(sl.start, sl.stop)
            gain, project, send = (np.interp(t, knots, c[:, idx]).astype('float32') for c in controls)
            result[sl] += (gain-1)*s[sl] + project*m[sl] + send*reflect[sl]
    return np.column_stack((mid+result, mid-result))


def detail_layer(score):
    out = np.zeros((score['frames'], 2), 'float32')
    seed = int.from_bytes(hashlib.sha256(score['case_id'].encode()).digest()[:8], 'little')
    rng = np.random.default_rng(seed)
    filters = [butter(3, (4100, 7900), fs=SR, btype='bandpass', output='sos'),
               butter(3, (8100, 15800), fs=SR, btype='bandpass', output='sos')]
    for e in score['gestures'] + score['counterline']:
        pos = round(e['at']*SR)
        n = min(round(e['length']*SR), len(out)-pos)
        if n < 2 or pos < 0:
            continue
        t = np.arange(n, dtype='float64') / SR
        end = (n-1)/SR
        kind = e['kind']
        if kind in ('pitched_pluck', 'pitched_hold'):
            freq = 440 * 2**((e['midi']-69)/12)
            phase = 2*np.pi*freq*t
            harmonics = (.21, .08) if kind == 'pitched_pluck' else (.105, .045)
            dry = np.sin(phase) + harmonics[0]*np.sin(phase*2) + harmonics[1]*np.sin(phase*3)
            env = np.minimum(1,t/(.007 if kind=='pitched_pluck' else .025)) * np.clip((end-t)/.045, 0, 1)
            if kind == 'pitched_pluck':
                env *= np.exp(-t/(end*.72))
            wave = np.column_stack((dry, dry))
        else:
            common = rng.standard_normal(n)
            raw = np.column_stack((common, .56*common + np.sqrt(1-.56**2)*rng.standard_normal(n)))
            low, high = [sosfilt(sos, raw, axis=0) for sos in filters]
            low /= max(np.sqrt(np.mean(low**2)), 1e-8)
            high /= max(np.sqrt(np.mean(high**2)), 1e-8)
            wave = np.sqrt(1-e['color'])*low + np.sqrt(e['color'])*high
            if kind == 'noise_rise':
                env = (t/max(end,.001))**1.8 * np.clip((end-t)/.032,0,1)
            else:
                env = np.minimum(1,t/.003)*np.exp(-t/(end*(.48 if kind=='metal_tail' else .36)))
                env *= np.clip((end-t)/.012,0,1)
                # Inharmonic metal resonances vary per strike and decay before the noise tail.
                phase = 2*np.pi*t*rng.uniform(4700,5900)
                ring = (np.sin(phase)+.38*np.sin(phase*1.391))*np.exp(-t/.023)
                wave += .20 * ring[:, None]
            wave *= np.sqrt([1+e['left'], 1-e['left']])
        out[pos:pos+n] += (wave * env[:, None] * e['rms']).astype('float32')
    return out


def write_audio(path, x):
    peak = np.max(abs(x))
    if not np.isfinite(peak) or peak <= 0:
        raise ValueError('Invalid output')
    sf.write(path, x * np.float32(min(1., .94/peak)), SR, subtype='PCM_24')


def render(baseline, score, folder, all_variants=False):
    x, rate = sf.read(baseline, dtype='float32', always_2d=True)
    if rate != SR or score['schema'] != 1 or len(x) != score['frames'] or x.shape[1] != 2:
        raise ValueError('Incompatible baseline or score')
    if hashlib.sha256(Path(baseline).read_bytes()).hexdigest() != score['baseline_sha256']:
        raise ValueError('Baseline checksum differs from this layer score')
    space = spatial_mix(x, score['space'])
    detail = detail_layer(score)
    folder.mkdir(parents=True, exist_ok=True)
    if all_variants:
        write_audio(folder/'space.wav', space)
        write_audio(folder/'layers.wav', x + detail)
    write_audio(folder/'combined.wav', space + detail)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline', type=Path, required=True)
    parser.add_argument('--score', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    parser.add_argument('--all-variants', action='store_true')
    args = parser.parse_args()
    render(args.baseline, json.loads(args.score.read_text()), args.out, args.all_variants)
