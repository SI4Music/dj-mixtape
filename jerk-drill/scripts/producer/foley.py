"""Generate or ingest short unpitched textures, with an offline checkpoint and recorded provenance."""

import importlib.metadata as meta
import re
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from .source import SR, F, digest, filt, load, save

ASSETS = Path(__file__).resolve().parents[2] / "assets/fx"
ROLES = ("tick", "ring", "air")


def check_model(root):
    lock = load(ASSETS / "model-lock.json")
    if not root:
        raise ValueError("Supply a local AudioLDM snapshot with --model")
    for file, wanted in lock["files"].items():
        p = root / file
        if not p.is_file() or digest(p) != wanted:
            raise ValueError("Missing or unexpected model file " + file)
    return lock


def model_engine(root, spec):
    lock = check_model(root)
    import torch
    from diffusers import AudioLDMPipeline

    torch.set_num_threads(min(4, torch.get_num_threads()))
    pipe = AudioLDMPipeline.from_pretrained(
        str(root),
        local_files_only=True,
        use_safetensors=True,
        torch_dtype=torch.float32,
    )
    pipe.set_progress_bar_config(disable=True)

    def take(row):
        g = torch.Generator(device="cpu").manual_seed(row["seed"])
        with torch.inference_mode():
            samples = pipe(
                row["prompt"],
                negative_prompt=spec.get("negative", "speech, singing, music"),
                guidance_scale=spec["guidance"],
                generator=g,
                num_inference_steps=spec["steps"],
                audio_length_in_s=float(spec["duration"]),
            ).audios[0]
        return np.asarray(samples, dtype=F), pipe.vocoder.config.sampling_rate

    return take, {
        **lock,
        "packages": {
            k: meta.version(k)
            for k in (
                "torch",
                "transformers",
                "diffusers",
                "safetensors",
                "numpy",
                "scipy",
            )
        },
    }


def crop(x, rate, role):
    """Prefer a transient with space after it or the most energetic sustained wash."""
    if (
        x.ndim != 1
        or not 16000 <= rate <= 192000
        or not 0.12 * rate <= len(x) <= rate * 12
        or not np.isfinite(x).all()
    ):
        raise ValueError(
            "Expected 0.12 to 12 seconds of finite mono samples at 16 to 192 kHz"
        )
    z = filt(x, [160, min(7400, 0.45 * rate)], "bandpass", 3, sr=rate)
    if np.max(np.abs(z)) < 1e-6:
        raise ValueError("Missing usable FX signal")
    hop = round(0.005 * rate)
    rms = np.sqrt(
        np.mean(z[: len(z) // hop * hop].reshape(-1, hop) ** 2, axis=1) + 1e-15
    )
    if role == "air":
        span = min(len(rms), 140)
        frame = np.argmax(ndimage.uniform_filter1d(rms, span, mode="constant"))
        left = max(0, min(len(z) - hop * span, (frame - span // 2) * hop))
    else:
        pre = ndimage.uniform_filter1d(rms, 8, origin=3, mode="constant")
        frame = np.argmax(
            (rms - 0.7 * pre) * np.clip((len(rms) - np.arange(len(rms))) / 17, 0, 1)
        )
        left = max(0, (int(frame) - 3) * hop)
    right = min(
        len(z), left + round(rate * {"tick": 0.26, "air": 0.72, "ring": 0.84}[role])
    )
    g = np.gcd(rate, SR)
    y = signal.resample_poly(z[left:right], SR // g, rate // g)
    if len(y) < 0.06 * SR or np.max(abs(y)) < 1e-6:
        raise ValueError("Shot too short or silent")
    a = min(len(y) // 3, round(SR * (0.025 if role == "air" else 0.002)))
    b = min(len(y) // 3, round(SR * (0.06 if role != "tick" else 0.023)))
    y[:a] *= np.sin(np.linspace(0, np.pi / 2, a)) ** 2
    y[-b:] *= np.cos(np.linspace(0, np.pi / 2, b)) ** 2
    y = (y * 0.5 / max(1.0e-7, np.max(abs(y)))).astype(F)
    energy = np.abs(np.fft.rfft(y)) ** 2
    return y, {
        "cut_s": [left / rate, right / rate],
        "peak_at_s": float(np.argmax(np.abs(y)) / SR),
        "centroid_hz": round(
            float(energy @ np.fft.rfftfreq(len(y), 1 / SR) / energy.sum()), 2
        ),
        "crest_db": round(float(20 * np.log10(0.5 / np.sqrt(np.mean(y * y)))), 3),
    }


def synth(row):
    """Produce deterministic source material from modal oscillators and filtered noise."""
    rng = np.random.default_rng(row["seed"])
    t = np.arange(SR) / SR
    noise = rng.standard_normal(len(t)).astype(F)
    if row["role"] == "tick":
        x = (
            filt(noise, [700, 6900], "bandpass") * 0.2
            + np.sin(2 * np.pi * rng.uniform(680, 1060) * t) * 0.55
        ) * np.exp(-80 * t)
        x += 0.48 * np.roll(x, round(SR * 0.038))
    elif row["role"] == "air":
        x = filt(noise, [840, 6900], "bandpass") * (np.sin(np.pi * t) ** 3)
    else:
        root = rng.uniform(520, 830)
        x = sum(
            np.sin(2 * np.pi * root * k * t) * np.exp(-t * k * 6) / k
            for k in [1, 2.018, 3.14, 5.07]
        )
    return np.asarray(x, dtype=F), SR


def build(spec_path, out, model=None):
    spec = load(spec_path)
    names = set()
    if not 1 <= len(spec["sounds"]) <= 32:
        raise ValueError("Choose 1 to 32 sounds")
    for r in spec["sounds"]:
        if (
            not re.fullmatch("[a-z][a-z0-9_-]{0,40}", r["id"])
            or r["id"] in names
            or r["role"] not in ROLES
        ):
            raise ValueError("Check unique sound IDs and roles")
        names.add(r["id"])
        if spec["engine"] != "files" and not isinstance(r.get("seed"), int):
            raise ValueError("Give each generated sound an integer seed")
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use an empty output directory")
    if spec["engine"] == "audioldm":
        if not (
            1 <= spec["duration"] <= 10
            and 4 <= spec["steps"] <= 100
            and 1 <= spec["guidance"] <= 8
        ):
            raise ValueError("Invalid diffusion settings")
        if any(not r.get("prompt", "").strip() for r in spec["sounds"]):
            raise ValueError("Missing sound description")
        take, origin = model_engine(model, spec)
    elif spec["engine"] == "synth":
        take, origin = synth, {"model": "none", "license": "procedural synthesis"}
    elif spec["engine"] == "files" and spec.get("rights", "").strip():

        def take(row):
            path = spec_path.parent / row["file"]
            if sf.info(path).duration > 12:
                raise ValueError("Supply short cleared sources")
            data, sr = sf.read(path, always_2d=True, dtype="float32")
            return data.mean(1), sr

        origin = {"model": "supplied sounds", "license": spec["rights"]}
    else:
        raise ValueError("Expected synth, audioldm or files with a rights note")
    out.mkdir(parents=True, exist_ok=True)
    (out / "raw").mkdir()
    sounds = []
    for row in spec["sounds"]:
        x, rate = take(row)
        y, details = crop(x, rate, row["role"])
        dest = out / (row["id"] + ".wav")
        raw = out / "raw" / dest.name
        sf.write(raw, x, rate, subtype="FLOAT")
        sf.write(dest, y, SR, subtype="PCM_24")
        sounds.append(
            dict(
                **row,
                analysis=details,
                file_name=dest.name,
                sha256=digest(dest),
                raw_hash=digest(raw),
                raw_sr=rate,
            )
        )
    receipt = {"schema": 1, "origin": origin, "spec": spec, "sounds": sounds}
    save(out / "bank.json", receipt)
    return {
        "sounds": len(sounds),
        "engine": spec["engine"],
        "license": origin["license"],
    }


def fetch_model(out):
    """Obtain only the pinned configs and SafeTensors files. Do not load executable model code."""
    import shutil
    import urllib.request

    lock = load(ASSETS / "model-lock.json")
    root = (
        "https://huggingface.co/" + lock["model"] + "/resolve/" + lock["revision"] + "/"
    )
    for name, wanted in lock["files"].items():
        target = out / name
        if target.exists():
            if digest(target) != wanted:
                raise ValueError(
                    "Existing model data differs. Choose a clean directory."
                )
            continue
        target.parent.mkdir(parents=True, exist_ok=True)
        part = target.with_name(target.name + ".part")
        try:
            with (
                urllib.request.urlopen(root + name, timeout=180) as req,
                part.open("wb") as f,
            ):
                shutil.copyfileobj(req, f, 1024 * 1024)
            if digest(part) != wanted:
                raise ValueError("Checkpoint file mismatch " + name)
            part.replace(target)
        finally:
            part.unlink(missing_ok=True)
    return check_model(out)
