"""Transcribe bounded mix controls, noise gestures and sparse pitched accents."""
import json
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d, median_filter, uniform_filter1d
from scipy.signal import find_peaks

from meters import SR, band_power, mean_level, power_db

SPACE_EDGES = (0, 220, 1600, 6200, 21000)
DETAIL_EDGES = (340, 1700, 4200, 7800, 15500)


def read(path):
    data, rate = sf.read(path, dtype='float32', always_2d=True)
    if rate != SR or data.shape[1] != 2 or not np.isfinite(data).all():
        raise ValueError(f'Invalid stereo input {path}')
    return data


def rounded(x, digits=4):
    return np.round(x.astype('float64'), digits).tolist()


def spatial_score(target, base):
    hop = 1102
    window = round(2.4 * SR / hop)
    powers = [band_power(x, SPACE_EDGES, size=2048, hop=hop) for x in (base, target)]
    n = len(powers[0])
    centers = np.r_[np.arange(0, n, window), n-1]
    centers = np.unique(centers)
    stats = []
    for p in powers:
        avg = np.stack([p[max(0, t-window//2):min(n, t+window//2+1)].mean(axis=0) for t in centers])
        mid = np.maximum(avg[:, :, 2], 1e-12)
        projection = np.clip((avg[:, :, 0] - avg[:, :, 1]) / (4 * mid), -.75, .75)
        diffuse = np.sqrt(np.clip(avg[:, :, 3] / mid - projection**2, .0001, 3.0))
        stats.append((projection, diffuse, mid))
    (bpan, bside, bmid), (tpan, tside, tmid) = stats
    active = (tmid > np.maximum(1e-10, np.percentile(tmid, 85, axis=0) * .0015)) & (bmid > 1e-11)
    active[:, 0] = False
    active = gaussian_filter1d(active.astype(float), .55, axis=0)
    scale = np.clip((tside / bside) ** .82, .4, 2.5)
    side_gain = (scale - 1) * active + 1
    # Side projection changes orientation. The decorrelated send supplies width when
    # the source band has very little independent side energy to amplify.
    shift = np.clip((tpan - bpan) * .85, -.48, .48)
    projection = ((1 - side_gain) * bpan + shift * active)
    missing = np.sqrt(np.maximum(tside**2 - (side_gain * bside)**2, 0))
    send = np.clip(missing * .65, 0, .42) * active
    return dict(edges_hz=SPACE_EDGES, knots_s=rounded(centers * hop / SR, 3),
                side_gain=rounded(side_gain, 3), mid_projection=rounded(projection, 3),
                diffuse_send=rounded(send, 3))


def gestures(ref_inst, base_inst, ref_mix, base_mix):
    hop = 882
    step = hop / SR
    powers = [band_power(x, DETAIL_EDGES, size=2048, hop=hop) for x in
              (ref_inst, base_inst, ref_mix, base_mix)]
    high = [mean_level(p)[:, -2:].sum(axis=1) for p in powers]
    target, old, master, base = high
    amp = gaussian_filter1d(power_db(target), .85)
    fast = amp - np.r_[np.full(3, amp[0]), amp[:-3]]
    threshold = np.percentile(amp, 90) - 23
    peaks = find_peaks(fast, height=3.0, prominence=2.0, distance=6)[0]
    events = []
    for i in peaks:
        if i < 4 or i+20 >= len(amp) or amp[i] < threshold:
            continue
        peak = i + int(np.argmax(amp[i:i+4]))
        end = peak + 2
        while end+1 < min(len(amp), peak+25) and amp[end] > amp[peak]-12:
            end += 1
        span = slice(i, max(i+3, min(end, i+10)))
        missing = min(np.mean(target[span]) - np.mean(old[span]) * 1.12,
                      np.mean(master[span]) - np.mean(base[span]) * 1.05)
        if missing <= max(1e-8, np.mean(target[span]) * .20):
            continue
        e = powers[0][span, -2:, :].mean(axis=0)
        openness = (end-peak) * step
        brightness = float(e[-1, :2].sum() / max(e[:, :2].sum(), 1e-12))
        pan = float(np.clip((e[:,0].sum()-e[:,1].sum()) / max(e[:,:2].sum(),1e-12), -.8, .8))
        events.append(dict(kind='metal_tail' if openness >= .12 else 'metal_tick',
                           at=round(max(0, (i-.7)*step), 3), length=round(np.clip(openness*1.6, .05, .56), 3),
                           rms=round(float(min(np.sqrt(missing)*.90, .085)), 5),
                           color=round(brightness, 2), left=round(pan, 2)))
    # A sustained, ascending high-band bed is a different gesture from an opening hit.
    smooth = gaussian_filter1d(amp, 4)
    rise = smooth - np.r_[np.repeat(smooth[0], 22), smooth[:-22]]
    apexes = find_peaks(rise, height=8, prominence=4, distance=65)[0]
    for i in apexes:
        if i < 25 or i+6 >= len(amp) or smooth[i] < threshold:
            continue
        region = slice(i-15, i+1)
        gap = min(np.mean(target[region]-old[region]), np.mean(master[region]-base[region]))
        if gap <= max(1e-8, np.mean(target[region]) * .28):
            continue
        events.append(dict(kind='noise_rise', at=round((i-22)*step, 3), length=.50,
                           rms=round(float(min(np.sqrt(gap)*.72, .055)), 5), color=.53, left=0))
    return sorted(events, key=lambda e: (e['at'], e['kind']))


def pitched_peaks(audio):
    """Strongest narrow local peak per semitone in the separated accompaniment."""
    size, hop = 4096, 2205
    mono = np.pad(audio.mean(axis=1), (size//2, size//2))
    frames = np.lib.stride_tricks.sliding_window_view(mono, size)[::hop]
    win = np.hanning(size).astype('float32')
    bins = np.arange(24, 209)
    midi = np.rint(69+12*np.log2(bins*SR/size/440)).astype(int)
    keys = np.unique(midi)
    result = np.zeros((len(frames), len(keys)), 'float32')
    for pos in range(0, len(frames), 160):
        mag = np.abs(rfft(frames[pos:pos+160] * win, axis=-1)) * (np.sqrt(2) / win.sum())
        peaks = mag[:, bins]
        background = median_filter(mag[:, 12:224], size=(1, 11), mode='nearest')[:, bins-12]
        salient = np.maximum(peaks - background * 1.65, 0)
        for j, key in enumerate(keys):
            result[pos:pos+len(mag), j] = salient[:, midi==key].max(axis=1)
    return keys, result


def counterline(ref_music, base_music):
    keys, target = pitched_peaks(ref_music)
    _, base = pitched_peaks(base_music)
    excess = np.sqrt(np.maximum(target**2 - (1.20 * base)**2, 0))
    peaks = np.argmax(excess, axis=1)
    amp = excess[np.arange(len(peaks)), peaks]
    active = (amp > max(.0012, np.percentile(amp, 78))) & (amp > .46 * target.max(axis=1))
    events = []
    i = 0
    while i < len(peaks):
        j = i+1
        if active[i]:
            while j < len(peaks) and active[j] and peaks[j] == peaks[i]:
                j += 1
            if j-i >= 3:
                part = amp[i:j]
                early = np.mean(part[:2])
                rest = np.mean(part[-2:])
                events.append(dict(kind='pitched_pluck' if early > 1.35*rest else 'pitched_hold',
                                   at=round(i*.05, 3), length=round(min((j-i)*.05, 1.2), 3),
                                   midi=int(keys[peaks[i]]), rms=round(float(min(np.median(part)*.64, .055)),5)))
        i = j
    return events


def transcribe(base_dir, selected):
    baseline = read(selected/'render/reconstruction.wav')
    target = read(base_dir/'target/source.wav')
    if target.shape != baseline.shape:
        raise ValueError('Different release and reconstruction lengths')
    # Express reference quantities in current master units. Derive the old constant
    # mastering gain using a non-silent passage of the four printed source-only buses.
    scale = np.sqrt(np.mean(baseline**2, dtype=np.float64)/np.mean(target**2,dtype=np.float64))
    target *= scale
    folder = selected/'render/stems'
    stems = [read(folder/(k+'.wav')) for k in ('drums','music','vocal','bass')]
    mixture = stems[0]+stems[1]+stems[2]+stems[3]
    gain = np.sqrt(np.mean(baseline**2, dtype=np.float64)/np.mean(mixture**2, dtype=np.float64))
    del mixture
    base_music = stems[1] * gain
    base_inst = (stems[0]+stems[1]) * gain
    del stems
    separated = base_dir/'target/separated'
    ref_inst = target - (read(separated/'vocals.wav') + read(separated/'bass.wav')) * scale
    fx = gestures(ref_inst, base_inst, target, baseline)
    del ref_inst, base_inst
    notes = counterline(read(separated/'other.wav')*scale, base_music)
    old = json.loads((selected/'score.json').read_text())
    return dict(schema=1, case_id=old['case_id'], sample_rate=SR, frames=len(target),
                original_sha256=old['original_sha256'], target_sha256=old['target_sha256'],
                space=spatial_score(target, baseline), gestures=fx, counterline=notes)
