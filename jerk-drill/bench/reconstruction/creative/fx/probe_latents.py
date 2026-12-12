"""Test whether one exported RAVE coordinate changes spectral colour at a fixed source note."""
import argparse
import csv
from pathlib import Path

import numpy as np
from scipy import signal
import torch

from make_one_shots import digest, write_audio
from synthesize_rave import MODEL_SEED, RATE, acquire, crop, oscillator

SETTINGS = ((None, 0), (1, .8), (3, 1.2), (5, -1.4))


def synthesize(weights, control_name, channel, offset):
    torch.manual_seed(MODEL_SEED)
    model = torch.jit.load(str(weights), map_location="cpu").eval()
    dry = oscillator(control_name)
    with torch.inference_mode():
        z = model.encode(torch.from_numpy(dry[None, None, :]))
        if channel is not None:
            frame_at = np.arange(z.shape[-1]) * 512 / RATE
            opening = np.clip((frame_at - .62) / .12, 0, 1)
            closing = np.clip((1.55 - frame_at) / .16, 0, 1)
            z[:, channel] += torch.tensor(opening * closing * offset, dtype=z.dtype)
        return model.decode(z).numpy().flatten()


def measure(audio):
    # Fixed absolute sustain window shared by all conditions, before cropping and normalization.
    segment = audio[int(.89 * RATE):int(1.20 * RATE)]
    frequencies, psd = signal.welch(segment, RATE, nperseg=8192)
    energy = np.sum(psd)
    return {"peak_band_hz": round(float(frequencies[np.argmax(psd)]), 2),
            "centroid_hz": round(float(np.sum(frequencies * psd) / energy), 2),
            "energy_above_1800_pct": round(float(100 * np.sum(psd[frequencies > 1800]) / energy), 3)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    acquire(args.weights)
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    rows = []
    for name in ("bow", "reed"):
        for channel, offset in SETTINGS:
            out = synthesize(args.weights, name, channel, offset)
            isolated, _, _ = crop(out)
            label = "unchanged" if channel is None else f"ch{channel}"
            file = args.output / "latent" / f"{name}-{label}.wav"
            write_audio(file, isolated, RATE)
            rows.append({"source": name, "channel_zero_based": "unchanged" if channel is None else channel,
                         "offset": offset, "start_s": .89, "end_s": 1.20, **measure(out),
                         "file": "latent/" + file.name, "sha256": digest(file)})
    with (args.output / "latent-ablation.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    main()
