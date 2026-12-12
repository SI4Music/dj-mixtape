"""Release-timed measurements on the two decoded stereo masters at 44.1 kHz."""
import numpy as np
from scipy.fft import rfft
from scipy.ndimage import gaussian_filter1d, uniform_filter1d
from scipy.signal import find_peaks

SR = 44100
HOP = 441
EDGES = (40, 170, 410, 1300, 3200, 5800, 9000, 16000)
EPS = 1e-15


def power_db(p):
    return 10 * np.log10(np.maximum(p, EPS))


def band_power(x, edges=EDGES, size=2048, hop=HOP):
    """Return mean-square power in L, R, mid and side, keeping channel orientation."""
    x = np.pad(x, ((size // 2, size // 2), (0, 0)))
    frames = np.lib.stride_tricks.sliding_window_view(x, size, axis=0)[::hop]
    window = np.hanning(size).astype('float32')
    scale = 2 / (size * (window @ window))
    bins = np.searchsorted(np.fft.rfftfreq(size, 1 / SR), edges)
    out = np.empty((len(frames), len(edges) - 1, 4), 'float32')
    for i in range(0, len(frames), 160):
        z = rfft(frames[i:i+160] * window, axis=-1)
        for band, (a, b) in enumerate(zip(bins, bins[1:])):
            l, r = z[:, 0, a:b], z[:, 1, a:b]
            for ch, vec in enumerate((l, r, (l + r) * .5, (l - r) * .5)):
                out[i:i+len(z), band, ch] = (abs(vec) ** 2).sum(axis=1) * scale
    return out


def mean_level(p):
    return (p[:, :, 0] + p[:, :, 1]) * .5


def upper_envelope(power):
    return power_db(mean_level(power)[:, -2:].sum(axis=1))


def accents(envelope):
    sm = gaussian_filter1d(envelope, 1.1)
    novelty = sm - np.r_[np.full(4, sm[0]), sm[:-4]]
    hits = find_peaks(novelty, height=2.8, prominence=2.0, distance=8)[0]
    return hits[(sm[hits] > np.percentile(sm, 90) - 26) & (hits + 32 < len(sm)) & (hits > 8)]


def counts(reference, observed, tolerance=4):
    """Monotone maximum-cardinality one-to-one matching on the 10 ms grid."""
    i = j = matched = 0
    while i < len(reference) and j < len(observed):
        gap = observed[j] - reference[i]
        if gap < -tolerance:
            j += 1
        elif gap > tolerance:
            i += 1
        else:
            matched += 1
            i += 1
            j += 1
    n, m = len(reference), len(observed)
    return dict(accent_matches=matched, accent_misses=n-matched, accent_extras=m-matched,
                accent_f1=2 * matched / (n + m) if n + m else None)


def landmarks(level):
    """Select four independent 1.2 s changes using only the release."""
    env = uniform_filter1d(level, size=120, axis=0, mode='nearest')
    half = 60
    change = np.zeros(len(env))
    change[half:-half] = np.mean(np.minimum(abs(env[2*half:] - env[:-2*half]), 18), axis=1)
    change[:350] = change[-350:] = 0
    chosen = []
    for idx in np.argsort(-change):
        if change[idx] <= 0:
            break
        if all(abs(idx - former) >= 700 for former in chosen):
            chosen.append(int(idx))
            if len(chosen) == 4:
                break
    return chosen


def local_changes(env, cues):
    return np.array([env[t+5:t+95].mean(axis=0) - env[t-95:t-5].mean(axis=0) for t in cues])


def tail_depth(envelope, hits):
    return np.array([np.mean(envelope[t+9:t+29]) - np.max(envelope[t:t+7]) for t in hits])


def stereo_profiles(p):
    short = uniform_filter1d(p, size=37, axis=0, mode='nearest')[18::37, 1:]
    short = np.maximum(short, EPS)
    db = power_db((short[:, :, 0] + short[:, :, 1]) / 2)
    mid = short[:, :, 2]
    # A bounded floor avoids turning inaudible digital side noise into a large error.
    width = np.clip(power_db(short[:, :, 3]) - power_db(mid), -32, 12)
    pan = np.clip(power_db(short[:, :, 0]) - power_db(short[:, :, 1]), -24, 24)
    return db, width, pan


def summarize(x):
    p = band_power(x)
    rms = max(float(np.mean(x * x, dtype=np.float64)), 1e-12)
    p /= rms
    levels = np.maximum(power_db(mean_level(p)), -55)
    air = np.maximum(upper_envelope(p), -65)
    return dict(levels=levels, air=air, hits=accents(air), stereo=stereo_profiles(p))


def compare(ref, obs, cues=None):
    if ref['levels'].shape != obs['levels'].shape:
        raise ValueError('Release and candidate timelines differ')
    ref_db, ref_width, ref_pan = ref['stereo']
    _, width, pan = obs['stereo']
    active = (ref_db > -38) & (ref_db > np.percentile(ref_db, 90, axis=0) - 20)
    cues = landmarks(ref['levels']) if cues is None else cues
    hits = ref['hits']
    out = counts(hits, obs['hits'])
    out.update(width_db=np.mean(abs(width - ref_width)[active]) if active.any() else None,
               pan_db=np.mean(abs(pan - ref_pan)[active]) if active.any() else None,
               air_db=np.mean(abs(ref['levels'][:, -1] - obs['levels'][:, -1])),
               tail_db=np.mean(abs(tail_depth(ref['air'], hits) - tail_depth(obs['air'], hits))) if len(hits) else None,
               transition_db=np.mean(abs(local_changes(ref['levels'], cues) - local_changes(obs['levels'], cues))) if cues else None)
    return {k: round(float(v), 4) if v is not None and not isinstance(v, int) else v for k, v in out.items()}


def pitch_classes(x):
    """Measure normalized pitch-class energy in the whole master every 100 ms."""
    import soxr
    y = soxr.resample(x.mean(axis=1), SR, 8000)
    size = 4096
    frames = np.lib.stride_tricks.sliding_window_view(np.pad(y, (size//2, size//2)), size)[::800]
    freq = np.fft.rfftfreq(size, 1/8000)
    use = np.where((freq >= 220) & (freq <= 2250))[0]
    midi = 69 + 12*np.log2(freq[use]/440)
    bank = np.stack([np.maximum(0, 1-abs((midi-k+6)%12-6)) for k in range(12)]).astype('float32')
    win = np.hanning(size).astype('float32')
    matrix = []
    for i in range(0, len(frames), 128):
        mag = np.abs(rfft(frames[i:i+128]*win, axis=-1))[:, use]
        matrix.append(np.sqrt(mag ** 2 @ bank.T))
    return np.concatenate(matrix)


def pitch_class_error(ref, obs):
    rn, on = [np.linalg.norm(p, axis=1) for p in (ref, obs)]
    active = rn > max(1e-9, np.percentile(rn, 85)*.10)
    sim = (ref*obs).sum(axis=1)/np.maximum(rn*on, 1e-12)
    return round(float(np.mean(1-np.clip(sim[active],0,1))), 5) if active.any() else None
