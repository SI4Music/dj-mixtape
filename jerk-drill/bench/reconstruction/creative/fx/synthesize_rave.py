"""Play two original oscillators through IRCAM's orchestral RAVE export."""
import argparse
import json
import os
import urllib.request
from pathlib import Path

import numpy as np
from scipy import signal
import torch

from make_one_shots import digest, fade, write_audio

MODEL = "sol_ordinario_fast"
URL = "https://play.forum.ircam.fr/rave-vst-api/get_model/" + MODEL
SHA256 = "9a8d32002efd6f385b521d64691e0d2d90d691ca4c50e85149ea88c6be399793"
RATE = 44_100
CONTROL_SEED = 238
MODEL_SEED = 2150


def acquire(path):
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        temp = path.with_name(path.name + ".partial")
        urllib.request.urlretrieve(URL, temp)
        if digest(temp) != SHA256:
            temp.unlink()
            raise ValueError("IRCAM export did not match the preserved checkpoint")
        os.replace(temp, path)
    if digest(path) != SHA256:
        raise ValueError("Unexpected RAVE export")


def oscillator(patch):
    rng = np.random.default_rng(CONTROL_SEED)
    duration = .72 if patch == "bow" else .48
    t = np.arange(round(duration * RATE)) / RATE
    if patch == "bow":
        cents = -340 * (1 - np.clip(t / .24, 0, 1)) ** 1.65
        cents += 11 * np.sin(2 * np.pi * 5.1 * t) * (1 - np.exp(-t / .19))
        env = (1 - np.exp(-t / .077)) * np.exp(-np.maximum(t - .4, 0) / .142)
        partials = [1, .58, .31, .20, .14, .09, .075, .06]
        band = [850, 6800]
        breath = .13 * np.exp(-t / .092) + .023
    else:
        cents = 14 * np.exp(-t / .025) + 3 * np.sin(2 * np.pi * 4.3 * t)
        env = (1 - np.exp(-t / .0085)) * np.exp(-t / .165)
        partials = [1, .085, .62, .052, .23, .034, .12, .019]
        band = [1800, 5600]
        breath = .16 * np.exp(-t / .045)
    phase = np.cumsum(2 * np.pi * 440 * np.exp2(cents / 1200) / RATE)
    tone = sum(amp * np.sin((i + 1) * phase + .29 * i) for i, amp in enumerate(partials))
    air = signal.sosfilt(signal.butter(3, band, btype="bandpass", fs=RATE, output="sos"),
                         rng.standard_normal(len(t)))
    voice = (tone + air * breath) * env
    n = round(.025 * RATE)
    voice[-n:] *= np.linspace(1, 0, n) ** 2
    raw = np.zeros(196608, dtype=np.float32)
    start = round(.62 * RATE)
    raw[start:start + len(voice)] = .42 * voice / np.max(np.abs(voice))
    return raw


def crop(audio):
    high = signal.sosfilt(signal.butter(2, 230, btype="highpass", fs=RATE, output="sos"), audio)
    # The streaming decoder adds startup and release latency. Detect each print independently.
    begin, end = round(.62 * RATE), round(1.6 * RATE)
    length = round(RATE * .013)
    power = signal.fftconvolve(high[begin:end] ** 2, np.ones(length) / length, mode="same")
    active = np.flatnonzero(power > np.max(power) * .003)
    if not len(active):
        raise ValueError("No event found during the control note")
    i = begin + active[0] - round(.007 * RATE)
    j = begin + active[-1] + round(.024 * RATE)
    return fade(high[i:j], 4, 13), int(i), int(j)


def describe(audio):
    spectrum = np.abs(np.fft.rfft(audio, 65536)) ** 2
    f = np.fft.rfftfreq(65536, 1/RATE)
    frequencies, psd = signal.welch(audio, RATE, nperseg=2048)
    ratio = psd[(frequencies > 1200) & (frequencies < 6000)].sum() / psd[(frequencies > 270) & (frequencies < 700)].sum()
    window = round(RATE * .008)
    env = signal.fftconvolve(audio ** 2, np.ones(window) / window, mode="same")
    return {"frames": len(audio), "peak_band_hz": round(float(f[np.argmax(spectrum)]), 2),
            "energy_centroid_hz": round(float(frequencies @ psd / psd.sum()), 2),
            "upper_to_body_db": round(float(10 * np.log10(ratio)), 3),
            "peak_ms": round(float(np.argmax(env) * 1000 / RATE), 2)}


def render(name, path):
    torch.manual_seed(MODEL_SEED)
    model = torch.jit.load(str(path), map_location="cpu").eval()
    if int(model.sr) != RATE or model.encode_params.tolist() != [1, 1, 8, 512]:
        raise ValueError("Unexpected sample rate or encoder geometry")
    dry = oscillator(name)
    with torch.inference_mode():
        audio = model(torch.from_numpy(dry[None, None, :])).numpy().reshape(-1)
    return dry, audio


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    acquire(args.weights)
    prints = []
    for name in ("bow", "reed"):
        dry, wet = render(name, args.weights)
        for role, audio in (("oscillator", dry), ("rave", wet)):
            isolated, start, end = crop(audio)
            file = (Path("controls") if role == "oscillator" else Path()) / f"{role}-{name}-a4.wav"
            write_audio(args.output / file, isolated, RATE)
            prints.append({"source": name, "role": role, "file": str(file),
                           "crop_start": start, "crop_end": end, **describe(isolated),
                           "sha256": digest(args.output / file)})
    summary = {"model": MODEL, "checkpoint_url": URL, "checkpoint_sha256": SHA256, "author": "Axel Chemla–Romeu-Santos, IRCAM",
               "input": "Locally synthesized oscillator, shaped noise, A4 destination", "operating_mode": "encode/decode via forward",
               "sampling_rate_hz": RATE, "latent_channels": 8, "samples_per_latent_frame": 512,
               "model_seed": MODEL_SEED, "control_seed": CONTROL_SEED, "torch": torch.__version__,
               "provider": "CPU", "prints": prints}
    (args.output / "rave-gestures.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    main()
