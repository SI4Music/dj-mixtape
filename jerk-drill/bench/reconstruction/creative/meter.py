"""Estimate beats, downbeats and major/minor chords on two complete recordings.

Install the upstream madmom version named in model-lock.json with its model
submodule. Run with one BLAS thread. All times use decoded audio seconds.
"""
import argparse
import json
import subprocess
import tempfile
from pathlib import Path

import numpy as np
from madmom.audio.chroma import DeepChromaProcessor
from madmom.features.chords import DeepChromaChordRecognitionProcessor
from madmom.features.downbeats import RNNDownBeatProcessor, DBNDownBeatTrackingProcessor


def transcribe(path, beat_model, beat_decoder, chroma_model, chord_decoder):
    # madmom's WAV path can cast float PCM directly to int16. Supply the
    # same PCM representation to the network for every container and codec.
    with tempfile.TemporaryDirectory() as tmp:
        pcm = Path(tmp) / "mono.wav"
        subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-ar", "44100", "-ac", "1", "-c:a", "pcm_s16le", str(pcm)], check=True)
        activations = beat_model(str(pcm))
        chroma = chroma_model(str(pcm))
    beats = beat_decoder(activations)
    chords = chord_decoder(chroma)
    return {
        "beats": [[round(float(t), 3), int(i)] for t, i in beats],
        "chords": [[round(float(row["start"]), 3), round(float(row["end"]), 3), str(row["label"])] for row in chords],
        "downbeat_strength": [round(float(activations[int(np.clip(round(t * 100), 0, len(activations)-1)), 1]), 3) for t, i in beats if i == 1],
        "chroma_10hz": np.round(chroma.astype(float), 3).tolist(),
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--release", required=True, type=Path)
    p.add_argument("--previous", required=True, type=Path)
    p.add_argument("--original", type=Path)
    p.add_argument("--out", required=True, type=Path)
    args = p.parse_args()
    models = RNNDownBeatProcessor(num_threads=1), DBNDownBeatTrackingProcessor(beats_per_bar=[3, 4], fps=100, num_threads=1), DeepChromaProcessor(), DeepChromaChordRecognitionProcessor()
    args.out.mkdir(exist_ok=True, parents=True)
    inputs = [("release", args.release), ("previous", args.previous)]
    if args.original:
        inputs.append(("original", args.original))
    for name, path in inputs:
        result = transcribe(path, *models)
        print(name, len(result["beats"]), "beats and", len(result["chords"]), "chord spans", flush=True)
        (args.out / (name + "-music.json")).write_text(json.dumps(result, separators=(",", ":")))


if __name__ == "__main__":
    main()
