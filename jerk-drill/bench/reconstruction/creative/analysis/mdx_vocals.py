"""Run the published UVR Voc FT stereo vocal estimator on a release-timeline file."""
import argparse
import hashlib
import json
import subprocess
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort
from scipy import fft, signal
from scipy.io import wavfile

MODEL_SHA256 = "534b2070fcc7df514b13ef660dc8cbb328679c2374d04354a5c42bb14ecce111"
RATE, FFT, HOP, BINS, FRAMES = 44100, 7680, 1024, 3072, 256
CHUNK = (FRAMES - 1) * HOP
CONTEXT, CROSSFADE = 16 * HOP, 8 * HOP


def read_audio(path):
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-map", "0:a:0",
                                    "-ar", str(RATE), "-ac", "2", "-f", "f32le", "pipe:1"])
    return np.frombuffer(data, np.float32).reshape(-1, 2).T


def spectrum(chunk, window):
    padded = np.pad(chunk, ((0, 0), (FFT // 2, FFT // 2)), mode="reflect")
    blocks = np.lib.stride_tricks.sliding_window_view(padded, FFT, axis=1)[:, ::HOP]
    ft = fft.rfft(blocks * window, axis=-1, workers=1)[:, :, :BINS].transpose(0, 2, 1)
    stacked = np.stack([ft.real, ft.imag], axis=1).reshape(1, 4, BINS, FRAMES)
    stacked[:, :, :3, :] = 0
    return np.ascontiguousarray(stacked, dtype=np.float32)


def waveform(prediction, window, denominator):
    packed = prediction[0].reshape(2, 2, BINS, FRAMES)
    ft = (packed[:, 0] + 1j * packed[:, 1]).transpose(0, 2, 1)
    frames = fft.irfft(ft, n=FFT, axis=-1, workers=1) * window
    out = np.zeros((2, CHUNK + FFT), np.float32)
    for i in range(FRAMES):
        out[:, i * HOP:i * HOP + FFT] += frames[:, i]
    return out[:, FFT // 2:-FFT // 2] / denominator


def separate(session, audio, common_peak=None):
    if audio.shape[1] == 0 or not np.isfinite(audio).all():
        raise ValueError("Expected finite, nonempty stereo audio")
    signal_peak = float(np.max(np.abs(audio)))
    if signal_peak < 1e-9:
        return np.zeros_like(audio)
    max_peak = signal_peak if common_peak is None else float(common_peak)
    gain = 0.9 / max(max_peak, 1e-6)
    length = audio.shape[1]
    step = CHUNK - 2 * CONTEXT - CROSSFADE
    core = CHUNK - 2 * CONTEXT
    window = signal.windows.hann(FFT, sym=False).astype(np.float32)
    sum_square = np.zeros(CHUNK + FFT, np.float32)
    for i in range(FRAMES):
        sum_square[i * HOP:i * HOP + FFT] += window ** 2
    denominator = sum_square[FFT // 2:-FFT // 2]
    weight = np.ones(core, np.float32)
    weight[:CROSSFADE] = np.sin((np.arange(CROSSFADE) + .5) * np.pi / (2 * CROSSFADE)) ** 2
    weight[-CROSSFADE:] = weight[:CROSSFADE][::-1]
    estimates, weights = np.zeros_like(audio), np.zeros(length, np.float32)
    inp = session.get_inputs()[0].name
    for start in range(0, length, step):
        a = max(0, start - CONTEXT)
        b = min(length, start - CONTEXT + CHUNK)
        offset = CONTEXT - start + a
        chunk = np.zeros((2, CHUNK), np.float32)
        chunk[:, offset:offset + b - a] = audio[:, a:b] * gain
        pred = session.run(None, {inp: spectrum(chunk, window)})[0]
        estimate = waveform(pred, window, denominator)
        take = min(core, length - start)
        estimates[:, start:start + take] += estimate[:, CONTEXT:CONTEXT + take] * weight[:take]
        weights[start:start + take] += weight[:take]
        if (start // step) % 8 == 0:
            print(f"  {min(length, start+take)/RATE:.1f}/{length/RATE:.1f} seconds", flush=True)
    return estimates / weights / gain


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--threads", type=int, default=2)
    p.add_argument("--start", type=float, default=0)
    p.add_argument("--duration", type=float)
    args = p.parse_args()
    model_hash = hashlib.sha256(args.model.read_bytes()).hexdigest()
    if model_hash != MODEL_SHA256:
        raise ValueError("Model bytes do not match the UVR Voc FT release")
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = args.threads
    opts.inter_op_num_threads = 1
    session = ort.InferenceSession(str(args.model), sess_options=opts, providers=["CPUExecutionProvider"])
    audio = read_audio(args.input)
    start = round(args.start * RATE)
    end = start + round(args.duration * RATE) if args.duration is not None else audio.shape[1]
    audio = audio[:, start:end]
    before = time.monotonic()
    vocal = separate(session, audio)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    wavfile.write(args.output, RATE, vocal.T.astype(np.float32))
    info = {"source": args.input.name, "source_sha256": hashlib.sha256(args.input.read_bytes()).hexdigest(),
            "model": "UVR-MDX-NET-Voc_FT", "model_sha256": model_hash, "runtime": ort.__version__,
            "output": args.output.name, "output_sha256": hashlib.sha256(args.output.read_bytes()).hexdigest(),
            "sample_rate": RATE, "start_seconds": args.start, "samples": int(vocal.shape[1]),
            "seconds": round(vocal.shape[1] / RATE, 5), "wall_seconds": round(time.monotonic() - before, 3)}
    args.output.with_suffix(".json").write_text(json.dumps(info, indent=2) + "\n")
    print(json.dumps(info), flush=True)


if __name__ == "__main__":
    main()
