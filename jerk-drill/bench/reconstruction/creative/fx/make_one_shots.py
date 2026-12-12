"""Generate drum one-shots from a pinned conditional flow, then shape four musical gestures."""
import argparse
import hashlib
import json
import os
import urllib.request
import wave
from pathlib import Path

import numpy as np
from scipy import signal

REPOSITORY = "sixf0ur/D1D-Turbo"
REVISION = "71192682bafdaaa249c76a622f1729abef2a7eea"
MODEL_SHA = "db325a3715a99185ebd4ad441706668a7b39851f80d45dd38383eab8dac432aa"
MODEL_URL = f"https://huggingface.co/{REPOSITORY}/resolve/{REVISION}/model.onnx"
MODEL_SR = 32_000
MIX_SR = 44_100
SEEDS = tuple(range(6141, 6147))
CLASSES = {"snare": 1, "hat": 2}


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def acquire(path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(path.name + ".partial")
        urllib.request.urlretrieve(MODEL_URL, temporary)
        if digest(temporary) != MODEL_SHA:
            temporary.unlink()
            raise ValueError("Downloaded checkpoint failed its SHA-256 check")
        os.replace(temporary, path)
    if digest(path) != MODEL_SHA:
        raise ValueError("Unexpected checkpoint SHA-256")


def write_audio(path, audio, rate, peak_db=-6):
    path.parent.mkdir(parents=True, exist_ok=True)
    if not np.isfinite(audio).all() or np.max(np.abs(audio)) < 1e-7:
        raise ValueError(f"No usable audio for {path}")
    scale = 10 ** (peak_db / 20) / np.max(np.abs(audio))
    pcm = np.round(audio * scale * (2 ** 23 - 1)).astype("<i4")
    byte_view = pcm.view(np.uint8).reshape(-1, 4)[:, :3].copy()
    with wave.open(str(path), "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(3)
        output.setframerate(rate)
        output.writeframes(byte_view.tobytes())


def infer(session, kind, seed):
    noise = np.random.Generator(np.random.PCG64(seed)).standard_normal((1, 1, 16384)).astype(np.float32)
    labels = np.array([CLASSES[kind]], np.int64)
    for step in range(3):
        inputs = {"x": noise, "t": np.array([step / 3], np.float32), "y": labels}
        velocity = session.run(None, inputs)[0]
        noise = noise + velocity / 3
    return noise[0, 0].astype(np.float64)


def descriptors(audio):
    spectrum = np.square(np.abs(np.fft.rfft(audio)))
    freqs = np.fft.rfftfreq(len(audio), 1 / MODEL_SR)
    integrated = np.cumsum(np.square(audio))
    t10, t90 = np.searchsorted(integrated, integrated[-1] * np.array([0.10, 0.90])) / MODEL_SR
    return {
        "energy_span_ms": round(float(t90 - t10) * 1000, 2),
        "centroid_hz": round(float(np.sum(spectrum * freqs) / np.sum(spectrum)), 2),
    }


def butter(audio, band, btype):
    return signal.sosfilt(signal.butter(3, band, btype=btype, fs=MIX_SR, output="sos"), audio)


def at_mix_rate(audio):
    # Leave a sample before the first audible onset to preserve the transient.
    indices = np.flatnonzero(np.abs(audio) > np.max(np.abs(audio)) * 0.003)
    return signal.resample_poly(audio[max(indices[0] - 1, 0):], 441, 320)


def fade(audio, start_ms, end_ms):
    result = np.array(audio, copy=True)
    for n, tail in [(round(start_ms * MIX_SR / 1000), False), (round(end_ms * MIX_SR / 1000), True)]:
        if n:
            gains = np.sin(np.linspace(0, np.pi / 2, n)) ** 2
            if tail:
                result[-n:] *= gains[::-1]
            else:
                result[:n] *= gains
    return result


def make_gestures(raw, rows):
    snare = [x for x in rows if x["class"] == "snare"]
    hats = [x for x in rows if x["class"] == "hat"]
    # Choose contrasting dry sources without seeing any reference or song waveform.
    rim = sorted(snare, key=lambda r: (r["energy_span_ms"], r["seed"]))[1]
    glass = max(snare, key=lambda r: (r["energy_span_ms"], -r["seed"]))
    lift = max(hats, key=lambda r: (r["energy_span_ms"], -r["seed"]))
    shut = min([r for r in hats if r != lift], key=lambda r: (r["energy_span_ms"], r["seed"]))

    def source(row):
        return at_mix_rate(raw[(row["class"], row["seed"])])

    dry = butter(source(rim), [560, 9800], "bandpass")
    n = round(MIX_SR * 0.137)
    rim_audio = fade(dry[:n] * np.exp(-np.arange(n) / (MIX_SR * 0.039)), 0.16, 6)

    # A three-mode resonator rings from a short, learned snare excitation. A4 is the base for transposition.
    n = round(MIX_SR * 0.282)
    excite = np.zeros(n)
    pulse = butter(source(glass), [320, 7400], "bandpass")[:round(MIX_SR * 0.046)]
    pulse *= np.exp(-np.arange(len(pulse)) / (MIX_SR * 0.008))
    excite[:len(pulse)] = pulse / np.max(np.abs(pulse))
    t = np.arange(n) / MIX_SR
    tone = np.zeros(n)
    for hz, tau, level in [(440, 0.095, 1), (884, 0.062, 0.53), (1512, 0.041, 0.32)]:
        resonator = np.sin(2 * np.pi * hz * t) * np.exp(-t / tau)
        partial = signal.fftconvolve(excite, resonator)[:n]
        tone += level * partial / np.max(np.abs(partial))
    glass_audio = fade(0.81 * tone / np.max(np.abs(tone)) + 0.19 * excite, .35, 14)

    # Reverse the decay, slow it and leave a short, clean release at the arrival.
    lift_sample = butter(source(lift), [2400, 11500], "bandpass")
    power = np.cumsum(lift_sample ** 2)
    cut = int(np.searchsorted(power, power[-1] * 0.985)) + 1
    lift_audio = signal.resample(lift_sample[:max(round(MIX_SR * .065), cut)][::-1], round(MIX_SR * .296))
    lift_audio = fade(lift_audio, 25, 4)

    tick = butter(source(shut), [3800, 13000], "bandpass")[:round(MIX_SR * .047)]
    tick = fade(tick, .16, 7)
    shut_audio = np.zeros(round(MIX_SR * .115))
    for seconds, gain in [(0, .75), (.038, .32), (.061, .55)]:
        start = round(MIX_SR * seconds)
        shut_audio[start:start+len(tick)] += gain * tick

    return [
        ("rim-answer", rim, "Dry band-limited punctuation", rim_audio),
        ("glass-a4", glass, "Snare-excited A4 glass answer", glass_audio),
        ("air-pickup", lift, "Reversed and stretched hat intake", lift_audio),
        ("shutter", shut, "Three articulations of a short high hat", shut_audio),
    ]


def main():
    import onnxruntime as ort

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--weights", type=Path, required=True)
    args = parser.parse_args()
    acquire(args.weights)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 2
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(args.weights), opts, providers=["CPUExecutionProvider"])
    raw, rows = {}, []
    for kind in CLASSES:
        for seed in SEEDS:
            audio = infer(session, kind, seed)
            raw[(kind, seed)] = audio
            file = Path("raw") / f"{kind}-{seed}.wav"
            write_audio(args.output / file, audio, MODEL_SR)
            rows.append({"class": kind, "seed": seed, "file": str(file),
                         **descriptors(audio), "sha256": digest(args.output / file)})
    gestures = []
    for name, source, operation, audio in make_gestures(raw, rows):
        file = args.output / (name + ".wav")
        write_audio(file, audio, MIX_SR)
        gestures.append({"name": name, "file": file.name, "source_file": source["file"],
                         "source_seed": source["seed"], "source_class": source["class"],
                         "operation": operation, "frames": len(audio), "sha256": digest(file)})
    manifest = {"model": REPOSITORY, "revision": REVISION, "model_sha256": MODEL_SHA,
                "checkpoint_url": MODEL_URL, "checkpoint_license": "CC BY-NC 4.0",
                "model_credit": "sixf0ur", "inference_provider": session.get_providers()[0],
                "onnxruntime": ort.__version__, "numpy": np.__version__, "scipy": __import__("scipy").__version__,
                "steps": 3, "seed_engine": "NumPy PCG64", "raw_rate": MODEL_SR,
                "print_rate": MIX_SR, "print_peak_dbfs": -6, "sample_format": "PCM24 mono WAV",
                "raw": rows, "gestures": gestures}
    (args.output / "one-shots.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
