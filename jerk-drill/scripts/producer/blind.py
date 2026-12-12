"""Build a self-contained blind comparison deck. Never upload responses automatically."""

import base64
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path
import numpy as np
import soundfile as sf

from .source import load, save, digest, SR
from .search import FEATURES
from render import measure

TEMPLATE = Path(__file__).resolve().parents[2] / "assets" / "blind.html.in"


def stamp(data):
    serialized = json.dumps(
        data, sort_keys=True, allow_nan=False, separators=(",", ":")
    ).encode()
    return hashlib.sha256(serialized).hexdigest()


def clip(path, offset, length, wav):
    if length < 4 or offset < 0:
        raise ValueError("Select at least four aligned seconds")
    n = round(SR * length)
    x, sr = sf.read(
        path, start=round(offset * SR), frames=n, always_2d=True, dtype="float32"
    )
    if sr != SR or x.shape != (n, 2) or not np.isfinite(x).all():
        raise ValueError(f"Check stereo timeline and passage length in {path}")
    fade = np.linspace(0, 1, 600)[:, None]
    x[:600] *= fade
    x[-600:] *= fade[::-1]
    sf.write(wav, x, SR, subtype="FLOAT")
    info = measure(wav)
    if None in (info["lufs_i"], info["true_peak_dbtp"]):
        raise ValueError("Cannot audition silence")
    return info


def matched(wav, target, info):
    dest = wav.with_suffix(".mp3")
    change = target - info["lufs_i"]
    for _ in range(9):
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-y",
                "-i",
                str(wav),
                "-af",
                f"volume={change:.4f}dB",
                "-map_metadata",
                "-1",
                "-c:a",
                "libmp3lame",
                "-b:a",
                "160k",
                "-ar",
                str(SR),
                str(dest),
            ],
            check=True,
        )
        scan = measure(dest)
        err = target - scan["lufs_i"]
        if abs(err) <= 0.03:
            break
        change += err * 0.71
    if (
        abs(err) > 0.03
        or scan["true_peak_dbtp"] > -1
        or sf.info(dest).frames != sf.info(wav).frames
    ):
        raise ValueError(
            f"Encoded audition failed on {wav.name}. Target {target}, measured {scan}, frames {sf.info(dest).frames} vs {sf.info(wav).frames}"
        )
    return dict(**scan, sha256=digest(dest)), base64.b64encode(
        dest.read_bytes()
    ).decode()


def build(spec, dest):
    config = load(spec)
    files = {}
    manifest = {"title": config["title"], "pairs": []}
    seen = {}
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch)
        for i, pair in enumerate(config["pairs"]):
            if not pair["artist"].strip() or len(pair["sides"]) != 2:
                raise ValueError("Need an artist and two sides")
            start = pair["start"]
            duration = pair["seconds"]
            # LAME can add 1 to 46 samples for tiny remainders after the last MP3 frame.
            frames = round(duration * SR)
            if 0 < frames % 1152 < 48:
                duration = (frames - frames % 1152) / SR
            trial = dict(
                id=f"p{i}",
                artist=pair["artist"],
                song=pair["song"],
                start=start,
                seconds=duration,
                sides=[],
            )
            waves = []
            for j, side in enumerate(pair["sides"]):
                p = spec.parent / side["path"]
                wav = root / f"{i}-{j}.wav"
                info = clip(p, side.get("offset", start), duration, wav)
                waves.append((wav, info))
            goal = min(
                [-18] + [e["lufs_i"] - e["true_peak_dbtp"] - 2.8 for _, e in waves]
            )
            for side, (wav, info) in zip(pair["sides"], waves):
                key = (digest(wav), round(goal, 4))
                if key not in seen:
                    result, data = matched(wav, goal, info)
                    seen[key] = result
                    files[result["sha256"]] = data
                result = seen[key]
                row = dict(label=side["label"], **result)
                if side.get("stats"):
                    row["stats"] = {k: float(side["stats"][k]) for k in FEATURES}
                trial["sides"].append(row)
            a, b = trial["sides"]
            trial["identity"] = a["sha256"] == b["sha256"]
            if trial["identity"] != (a["label"] == b["label"]):
                raise ValueError("Identical sides must have identical labels")
            trial["spread_lu"] = round(abs(a["lufs_i"] - b["lufs_i"]), 4)
            manifest["pairs"].append(trial)
    if not any(t["identity"] for t in manifest["pairs"]) or all(
        t["identity"] for t in manifest["pairs"]
    ):
        raise ValueError("Include an identical-audio control and a real contrast")
    manifest["study"] = stamp(manifest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    save(dest.with_suffix(".json"), manifest)
    data = json.dumps(manifest, ensure_ascii=False).replace("<", "\\u003c")
    dest.write_text(
        TEMPLATE.read_text()
        .replace("MANIFEST_DATA", data)
        .replace("AUDIO_DATA", json.dumps(files))
    )
    return manifest
