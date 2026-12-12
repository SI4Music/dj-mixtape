"""A bounded mix-recall agent. Its tools receive damaged stems and a stereo guide only."""
from dataclasses import asdict, dataclass

import numpy as np
from scipy.signal import resample_poly

from support import PROTOCOL

RULES = PROTOCOL["recall"]
ANALYSIS_RATE = 4000


@dataclass(frozen=True)
class Controls:
    vocal_db: float = 0.
    bass_db: float = 0.
    kick_ms: int = 0


def shift(data, samples):
    if samples == 0:
        return data
    result = np.zeros_like(data)
    if samples > 0:
        result[samples:] = data[:-samples]
    else:
        result[:samples] = data[-samples:]
    return result


def residual_db(estimate, target):
    """Fit one common level before measuring the remaining waveform difference."""
    a = estimate.ravel().astype(np.float64)
    b = target.ravel().astype(np.float64)
    power = b @ b
    scale = (a @ b)/max(a @ a,1e-20)
    diff = scale*a-b
    return float(10*np.log10(max((diff @ diff)/max(power,1e-20),1e-14)))


def observe(damaged, guide):
    def diagnostic(x):
        return resample_poly(x.mean(axis=1),1,48000//ANALYSIS_RATE).astype(np.float64)
    return {key:diagnostic(x) for key,x in damaged.items()}, diagnostic(guide)


def infer(stems, guide, controls):
    voice = stems["vocal"]*10**(controls.vocal_db/20)
    bass = stems["bass"]*10**(controls.bass_db/20)
    rest, kick = stems["rest"], stems["kick"]
    edge = round(.12*ANALYSIS_RATE)
    interior = slice(edge,-edge)
    y = guide[interior]
    power = max(y@y,1e-15)
    fixed = np.column_stack((voice[interior],bass[interior]))
    gram = np.empty((3,3)); gram[:2,:2] = fixed.T@fixed
    rhs = np.empty(3); rhs[:2] = fixed.T@y
    best = None
    for delta in range(-40,41,5):
        offset = round((controls.kick_ms+delta)*ANALYSIS_RATE/1000)
        column = rest[interior]+kick[edge-offset:len(kick)-edge-offset]
        gram[2,:2] = gram[:2,2] = fixed.T@column
        gram[2,2] = column@column
        rhs[2] = y@column
        weights = np.linalg.lstsq(gram,rhs,rcond=1e-10)[0]
        if np.any(weights<=1e-6):
            continue
        loss = max(1e-14,1-float(weights@rhs)/power)
        if best is None or loss < best[0]:
            best = (loss,delta,weights.copy())
    if best is None:
        return None
    loss, offset, weights = best
    gains = 20*np.log10(weights[:2]/weights[2])
    state = voice + bass + rest + shift(kick,round(controls.kick_ms*ANALYSIS_RATE/1000))
    return {"remaining_vocal_db":round(float(gains[0]),3), "remaining_bass_db":round(float(gains[1]),3),
            "remaining_kick_ms":offset, "best_fit_residual_db":round(float(10*np.log10(loss)),3),
            "observed_residual_db":round(residual_db(state[interior],y),3)}


def decide(damaged, guide):
    stems, monitor = observe(damaged,guide)
    controls = Controls()
    history = [controls]
    trace = []
    for attempt in range(RULES["maximum_commits"]+1):
        obs = infer(stems,monitor,controls)
        trace.append({"tool":"inspect_console","controls":asdict(controls),"observation":obs})
        if obs is None or obs["best_fit_residual_db"]>RULES["mismatch_abstention_threshold_db"]:
            return history,trace,"outside controls"
        if abs(obs["remaining_vocal_db"])<=RULES["no_edit_deadband_db"] and abs(obs["remaining_bass_db"])<=RULES["no_edit_deadband_db"] and obs["remaining_kick_ms"]==0:
            return history,trace,"verified"
        if attempt==RULES["maximum_commits"]:
            break
        cap=RULES["maximum_gain_per_commit_db"]
        def move(name):
            value=obs[name]
            return float(np.clip(value,-cap,cap)) if abs(value)>RULES["no_edit_deadband_db"] else 0.
        controls=Controls(controls.vocal_db+move("remaining_vocal_db"),controls.bass_db+move("remaining_bass_db"),
                          controls.kick_ms+obs["remaining_kick_ms"])
        trace.append({"tool":"set_console","controls":asdict(controls)})
        history.append(controls)
    return history,trace,"budget reached"
