"""Isolate source roles for the fixed Drill Bench arrangements in a Demucs environment."""
import argparse
import json
from pathlib import Path
import sys
import tempfile

import numpy as np
import soundfile as sf
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("queue", type=Path)
    p.add_argument("--threads", type=int, default=2)
    args = p.parse_args()
    torch.set_num_threads(args.threads)
    model = get_model("htdemucs").eval()
    for job in json.loads(args.queue.read_text()):
        folder = Path(job["folder"])
        destination = folder / "separated"
        try:
            if not destination.exists():
                data, rate = sf.read(folder / "source.wav", dtype="float32", always_2d=True)
                if rate != model.samplerate or data.shape[1] != model.audio_channels:
                    raise ValueError("Source format does not match the separator")
                audio = torch.from_numpy(np.ascontiguousarray(data.T))
                mono = audio.mean(0)
                mean, deviation = mono.mean(), mono.std().clamp_min(1e-7)
                with torch.inference_mode():
                    stems = apply_model(model, ((audio - mean) / deviation)[None],
                                        shifts=0, overlap=0.25, device="cpu")[0] * deviation + mean
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    staged = Path(temp) / "separated"
                    staged.mkdir()
                    for role in ("vocals", "other", "bass", "drums"):
                        sf.write(staged / (role + ".wav"), stems[model.sources.index(role)].T.numpy(),
                                 rate, subtype="FLOAT")
                    staged.rename(destination)
            print(json.dumps({"id": job["id"], "ok": True}), flush=True)
        except (ValueError, OSError, RuntimeError) as exc:
            print(json.dumps({"id": job["id"], "error": str(exc)}), flush=True)


if __name__ == "__main__":
    main()
