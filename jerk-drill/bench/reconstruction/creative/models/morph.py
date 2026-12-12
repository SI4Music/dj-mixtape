"""Make and audit a pitched one-shot with the official YuE2 listening VAE."""

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from scipy import signal
from yue2.modeling_vae import YuE2VAE

RATE = 48000
STRIDE = 1920
WINDOW = 46080
START = 7680
MODEL = "m-a-p/YuE2-Vae"
REVISION = "152733a19ad43aa67e367f9b5503ef8075bb5126"
WEIGHT_HASH = "807ce9d5149fa27c5ad3e6582058469852e908f6c5acc8c8aa338e7ab7751346"


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def source(path):
    data, rate = sf.read(path, always_2d=True)
    if data.shape[1] > 2:
        raise ValueError("Expected a mono or stereo source")
    if data.shape[1] == 1:
        data = np.repeat(data, 2, axis=1)
    gcd = math.gcd(RATE, rate)
    data = signal.resample_poly(data, RATE // gcd, rate // gcd, axis=0)
    rms5 = np.sqrt(
        np.maximum(
            0,
            signal.convolve(np.mean(data**2, axis=1), np.ones(240) / 240, mode="same"),
        )
    )
    if np.max(rms5) <= 1e-7:
        raise ValueError("Source has no onset")
    onset = int(np.flatnonzero(rms5 >= 0.12 * np.max(rms5))[0])
    window = np.zeros((WINDOW, 2))
    offset = START - onset
    left, right = max(offset, 0), min(WINDOW, offset + len(data))
    window[left:right] = data[left - offset : right - offset]
    harmonic_rms = np.sqrt(np.mean(window[START + 1920 : START + 6720] ** 2))
    if harmonic_rms <= 1e-6:
        raise ValueError("The body of the input is silent")
    gain = min(0.13 / harmonic_rms, 0.9 / np.max(abs(window)))
    return window * gain, {
        "file": path.name,
        "sha256": digest(path),
        "onset_s": onset / RATE,
        "gain": float(gain),
    }


def blend_shape(seconds, strength):
    p = np.clip((seconds - 0.045) / 0.14, 0, 1)
    return strength * p * p * (3 - 2 * p)


def crop(audio):
    result = np.asarray(audio, dtype=np.float64)[START - 240 : START + 25920].copy()
    result[:240] *= np.linspace(0, 1, 240)[:, None]
    result[-720:] *= np.linspace(1, 0, 720)[:, None]
    rms = np.sqrt(np.mean(result[: int(0.42 * RATE)] ** 2))
    if rms <= 1e-7:
        raise RuntimeError("Silent output")
    return result * min(0.10 / rms, 0.82 / np.max(abs(result)))


def profile(audio):
    mono = np.mean(audio, axis=1)
    body = mono[round(0.065 * RATE) : round(0.235 * RATE)]
    w, psd = signal.periodogram(body, RATE, window="hann", nfft=65536)
    plausible = (w >= 85) & (w <= 2000)
    top = np.argmax(psd[plausible])
    dominant = w[plausible][top]
    spec = np.sqrt(psd)
    centroid = np.dot(w, spec) / (np.sum(spec) + 1e-15)
    tail = audio[round(0.35 * RATE) : round(0.48 * RATE)]
    head = audio[round(0.01 * RATE) : round(0.09 * RATE)]
    return {
        "dominant_body_hz": round(float(dominant), 2),
        "spectral_centroid_body_hz": round(float(centroid), 1),
        "tail_to_attack_db": round(
            float(
                10 * np.log10((np.mean(tail**2) + 1e-12) / (np.mean(head**2) + 1e-12))
            ),
            2,
        ),
        "peak_dbfs": round(float(20 * np.log10(np.max(abs(audio)))), 2),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--glass", required=True, type=Path)
    p.add_argument("--bow", required=True, type=Path)
    p.add_argument("--model-dir", type=Path)
    p.add_argument("--output", required=True, type=Path)
    args = p.parse_args()
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if args.model_dir and digest(args.model_dir / "model.safetensors") != WEIGHT_HASH:
        raise ValueError("Unexpected VAE weights")
    refs = [source(path) for path in (args.glass, args.bow)]
    model = YuE2VAE.from_pretrained(
        str(args.model_dir or MODEL), revision=REVISION, device="cpu"
    )
    paths = args.output
    paths.mkdir(exist_ok=False, parents=True)
    wave = np.stack([item[0].T for item in refs])
    with torch.inference_mode():
        latent = model.encode(torch.tensor(wave, dtype=torch.float32), sample=False)
        if list(latent.shape) != [2, 64, WINDOW // STRIDE]:
            raise ValueError(f"Unexpected latent shape {tuple(latent.shape)}")
        a, b = latent[:1], latent[1:]
        times = (np.arange(latent.shape[-1]) + 0.5) * STRIDE / RATE - START / RATE
        curves = []
        for strength in (0.0, 0.45, 0.85):
            shape = torch.tensor(
                blend_shape(times, strength), dtype=torch.float32
            ).reshape(1, 1, -1)
            curves.append(a + (b - a) * shape)

        def decode(z):
            return model.decode(z).squeeze(0).transpose(0, 1).cpu().numpy().copy()

        glass_roundtrip, medium, strong = map(decode, curves)
        bow_roundtrip = decode(b)
    waveform_curve = blend_shape(
        (np.arange(len(glass_roundtrip)) - START) / RATE, 0.85
    )[:, None]
    control = glass_roundtrip + (bow_roundtrip - glass_roundtrip) * waveform_curve
    names = {
        "endpoint-glass": glass_roundtrip,
        "endpoint-bow": bow_roundtrip,
        "latent-045": medium,
        "latent-085": strong,
        "wave-crossfade-085": control,
    }
    profiles = {}
    trimmed = {}
    for name, wave in names.items():
        sound = crop(wave)
        trimmed[name] = sound
        out = paths / f"{name}.wav"
        sf.write(out, sound, RATE, subtype="PCM_24")
        profiles[name] = {**profile(sound), "sha256": digest(out)}
    lhs, rhs = trimmed["latent-085"], trimmed["wave-crossfade-085"]
    controls = {
        "strong_vs_wave_relative_rms_db": round(
            float(10 * np.log10(np.mean((lhs - rhs) ** 2) / np.mean(rhs**2))), 3
        ),
        "strong_vs_wave_correlation": round(
            float(np.corrcoef(lhs.ravel(), rhs.ravel())[0, 1]), 4
        ),
        "neutral_latent_max_delta_vs_a": float(torch.max(torch.abs(curves[0] - a))),
    }
    report = {
        "model": MODEL,
        "revision": REVISION,
        "weights_sha256": WEIGHT_HASH,
        "implementation": "1116bea76032bee5668e5f097294d082fa0b84f0",
        "torch": torch.__version__,
        "mode": "CPU, FP32, posterior means; no text or 3B song checkpoint",
        "rate": RATE,
        "files": profiles,
        "input_onsets": "5 ms RMS, 12% of its own peak",
        "preroll_s": START / RATE,
        "wet_start_s": 0.045,
        "wet_ramp_s": 0.14,
        "latent_frames": int(latent.shape[-1]),
        "sources": [m for _, m in refs],
        "control": "Sample-domain interpolation of each independently decoded endpoint using the same continuous curve",
        "checks": controls,
    }
    (paths / "morph.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"files": profiles, "checks": controls}), flush=True)


if __name__ == "__main__":
    main()
