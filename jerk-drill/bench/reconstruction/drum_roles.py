"""Independent, overlapping drum-role proposals from a 44.1 kHz percussion estimate."""
from pathlib import Path
import json

import numpy as np
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, sosfilt, find_peaks
from scipy.special import expit

RATE, HOP = 44100, 220
NAMES = ("kick", "snare", "hat")
EDGES = (28, 65, 110, 160, 240, 360, 540, 850, 1400, 2300, 3700, 5600, 8000, 11500, 16000)
MODEL = Path(__file__).with_name("drum_roles.json")


def features(stereo):
    mono = stereo.mean(1) if stereo.ndim == 2 else stereo
    n = len(mono)//HOP
    if not np.isfinite(mono).all() or not n:
        raise ValueError("Expected finite audio of at least one frame")
    powers = []
    for lo, hi in zip(EDGES, EDGES[1:]):
        filt = butter(2, (lo, hi), "bandpass", fs=RATE, output="sos")
        y = sosfilt(filt, mono[:n*HOP])
        powers.append(np.mean(y.reshape(n,HOP)**2, axis=1))
    power = np.array(powers, dtype=np.float32).T
    levels = 10*np.log10(power+1e-12)
    ref = np.percentile(levels, 95, axis=0)
    norm = np.clip(levels-ref, -50, 18)
    before = np.pad(norm, ((6,15),(0,0)), mode="edge")
    seq = [before[6+k:6+k+n] for k in (-6,-2,0,2,5,9,15)]
    seq += [seq[3]-seq[0], seq[3]-seq[1], seq[4]-seq[0],
            np.clip(levels-ref.max(),-65,10)]
    return np.hstack(seq).astype("float32"), power


def predict(frames, model):
    if model["version"] != 1 or model["roles"] != list(NAMES):
        raise ValueError("Unsupported drum-role model")
    x = (frames - np.asarray(model["mean"],"f")) / np.asarray(model["scale"],"f")
    for layer in model["layers"]:
        z = x @ np.asarray(layer["weights"],"f") + np.asarray(layer["bias"],"f")
        x = np.maximum(z,0)
    return gaussian_filter1d(expit(z), .85, axis=0)


def onsets(prob, role, threshold):
    return find_peaks(prob, height=threshold, distance=9 if role=="hat" else 13,
                      prominence=.055)[0]


def detect(stereo, path=MODEL):
    model = json.loads(Path(path).read_text())
    features_, power = features(stereo)
    probs = predict(features_, model)
    proposals = {}
    for i, (name, (l,r)) in enumerate(zip(NAMES, ((0,3),(3,10),(10,14)))):
        peaks = onsets(probs[:, i], name, model["thresholds"][name])
        level = power[:,l:r].sum(axis=1)
        amp = np.array([np.sqrt(np.max(level[k:k+7])) for k in peaks])
        ref = max(float(np.percentile(amp,92)),1e-6) if len(amp) else 1.
        proposals[name] = [[round(k*HOP/RATE,4),round(float(np.clip(a/ref,.09,1.25)),3)]
                           for k,a in zip(peaks,amp) if a>=2e-5]
    return proposals


def proposal_grid(events):
    """Fit a fixed pulse and phase to weighted attacks. Always flag the result for review."""
    times=[]
    weight=[]
    for name, scale in zip(NAMES,(1.2,1.,.42)):
        for at,strength in events[name]:
            times.append(at)
            weight.append(scale*strength)
    if len(times)<8 or np.ptp(times)<3 or sum(weight)<=0:
        return None
    t=np.asarray(times)
    w=np.array(weight)/sum(weight)
    def strength(hz):
        return abs(np.exp(2j*np.pi*hz[:,None]*t)@w)
    rates=np.arange(76,186,.02)
    def harmonics(bpm):
        hz=bpm/60
        return .7*strength(hz)+.65*strength(2*hz)+strength(4*hz)
    score=np.concatenate([harmonics(chunk) for chunk in np.array_split(rates,64)])
    bpm=float(rates[np.argmax(score)])
    beat=60/bpm
    phase=np.angle(np.sum(np.exp(2j*np.pi*t*4/beat)*w))*beat/(8*np.pi)
    candidates=phase+np.arange(16)*beat/4
    values=[]
    for time in candidates:
        total=0.
        for name,factor in (("kick",1.),("snare",.6),("hat",.18)):
            for at,v in events[name]:
                pos=(at-time)/beat-(1 if name=="snare" else 0)
                delta=abs(pos-round(pos/4)*4)
                total+=factor*v*(np.exp(-.5*(delta/.07)**2)+.32*np.exp(-.5*((2-delta)/.07)**2))
        values.append(total)
    anchor=float(candidates[np.argmax(values)])
    if abs(anchor)<.025:
        anchor=0.
    return {"bpm":round(bpm,2),"downbeat_s":round(anchor%(4*beat),5),
            "status":"estimate-check-meter-phase-and-drift"}


def score_grid(events, review):
    if not review.exists():
        return proposal_grid(events)
    grid=json.loads(review.read_text())
    bpm=float(grid["bpm"])
    first=float(grid["downbeat_s"])
    if not np.isfinite([bpm,first]).all() or not 20<=bpm<=350 or first<0:
        raise ValueError("Invalid reviewed grid")
    return dict(bpm=bpm,downbeat_s=first,status="reviewed")
