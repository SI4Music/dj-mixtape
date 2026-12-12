"""Separate time-aligned diagnostic stems using the official TorchAudio checkpoint."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess

import numpy as np
from scipy.io import wavfile
import torch
import torchaudio

RATE = 44100
NAMES = ["drums", "bass", "other", "vocals"]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def separate(net, path, output, checkpoint):
    pcm = subprocess.check_output(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path),
                                   "-f", "f32le", "-ac", "2", "-ar", str(RATE), "-"])
    audio = torch.from_numpy(np.frombuffer(pcm, "<f4").reshape(-1, 2).T.copy())
    n = audio.shape[1]
    ref = audio.mean(0)
    level, bias = ref.std(), ref.mean()
    audio = (audio - bias) / level
    block, fade = 10 * RATE, RATE
    result = torch.zeros((len(NAMES), 2, n))
    weight = torch.zeros(n)
    with torch.inference_mode():
        for i in range(0, n, block - fade):
            j = min(i + block, n)
            x = audio[:, i:j]
            y = net(torch.nn.functional.pad(x, (0, block - x.shape[1]))[None])[0, :, :, :j-i]
            w = torch.ones(j-i)
            if i:
                w[:fade] = torch.linspace(0, 1, fade)
            if j < n:
                w[-fade:] = torch.linspace(1, 0, fade)
            result[:, :, i:j] += y * w
            weight[i:j] += w
            if j == n:
                break
    assert weight.min() > 0
    result = result / weight * level + bias / len(NAMES)
    output.mkdir(parents=True, exist_ok=True)
    for name, stem in zip(NAMES, result):
        wavfile.write(output/(name+".wav"), RATE, stem.T.contiguous().numpy())
    receipt = dict(frames=n, input_sha256=digest(path), checkpoint_sha256=checkpoint,
                   torchaudio=torchaudio.__version__, files={k: digest(output/(k+".wav")) for k in NAMES})
    (output/"receipt.json").write_text(json.dumps(receipt, indent=2)+"\n")
    print(output.name, n, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--track", action="append", nargs=2, required=True)
    args = parser.parse_args()
    torch.set_num_threads(3)
    net = torchaudio.models.hdemucs_high(sources=NAMES)
    net.load_state_dict(torch.load(args.weights, map_location="cpu", weights_only=True))
    net.eval()
    sha = digest(args.weights)
    for label, path in args.track:
        separate(net, Path(path), args.out/label, sha)
