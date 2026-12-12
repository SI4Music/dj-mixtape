"""Transcribe one release-timed passage with the pinned SheetSage2 / MERT2 network."""

import argparse
import hashlib
import json
import math
import subprocess
import time
from pathlib import Path

import numpy as np
import torch
from transformers import AutoModel

SHEET_MODEL = "m-a-p/SheetSage2"
SHEET_REVISION = "b83c3d79a6d98bcffaf8f9ed112c90aa887887bc"
BASE_MODEL = "m-a-p/MERT-v2-FullSong"
BASE_REVISION = "d8ba1c745e733b3908ce6ad16ebeb17ac7600a42"
RATE = 24000


def digest_file(path):
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def get_model(model_dir, base_dir):
    torch.set_num_threads(2)
    torch.set_num_interop_threads(1)
    kwargs = {"trust_remote_code": True}
    if model_dir:
        kwargs["local_files_only"] = True
    else:
        kwargs.update(revision=SHEET_REVISION, code_revision=SHEET_REVISION)
    if base_dir:
        kwargs["base_model_path"] = str(base_dir)
    return (
        AutoModel.from_pretrained(str(model_dir or SHEET_MODEL), **kwargs).eval().cpu()
    )


def analyze(model, audio, start, duration, output, window_seconds):
    if output.exists():
        raise ValueError(f"The output already exists: {output}")
    source_hash = digest_file(audio)
    process = subprocess.run(
        [
            "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-nostdin",
            "-i",
            str(audio),
            "-ss",
            str(start),
            "-t",
            str(duration),
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(RATE),
            "-f",
            "f32le",
            "pipe:1",
        ],
        capture_output=True,
        check=True,
    )
    if digest_file(audio) != source_hash:
        raise RuntimeError("Source changed while decoding the passage")
    waveform = np.frombuffer(process.stdout, dtype="<f4").copy()
    seconds = len(waveform) / RATE
    if seconds < 0.2 or seconds + 0.01 < duration:
        raise ValueError(
            f"The audio contains only {seconds:.3f}s of the requested excerpt"
        )
    if window_seconds < seconds or window_seconds > 300:
        raise ValueError(
            "Use a window at least as long as the excerpt and no longer than 300 s"
        )
    # End the outer segmentation window at the requested passage boundary.
    # The encoder still attends to the released 300-second window, padded on the right.
    model.hparams.input_audio_length = window_seconds
    started = time.monotonic()
    result = model.transcribe(
        waveform,
        sampling_rate=RATE,
        output_dir=output,
        dtype="fp32",
        preset="default",
        overlap_seconds=0.0,
        lookahead_seconds=0.0,
    )
    record = {
        "model": SHEET_MODEL,
        "revision": SHEET_REVISION,
        "base_model": BASE_MODEL,
        "base_revision": BASE_REVISION,
        "source_filename": audio.name,
        "source_file_sha256": source_hash,
        "analyzed_waveform_sha256": hashlib.sha256(process.stdout).hexdigest(),
        "absolute_start_s": start,
        "end_exclusive_s": start + seconds,
        "source_frames_mono_24khz": len(waveform),
        "outer_window_s": window_seconds,
        "encoder_window_s": model.config.input_audio_length,
        "overlap_s": 0.0,
        "lookahead_s": 0.0,
        "dtype": "float32",
        "device": "cpu",
        "torch_threads": torch.get_num_threads(),
        "torch_version": torch.__version__,
        "elapsed_s": round(time.monotonic() - started, 3),
        "events": len(result["events"]),
        "warnings": result.get("warnings", []),
        "abc_error": result.get("abc_error"),
    }
    (output / "inference.json").write_text(
        json.dumps(record, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(record), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--model-dir", type=Path, help="Local pinned SheetSage2 adapter and code"
    )
    parser.add_argument(
        "--base-dir", type=Path, help="Local pinned MERT-v2-FullSong backbone and code"
    )
    parser.add_argument("--start", type=float, required=True)
    parser.add_argument("--duration", type=float, required=True)
    parser.add_argument("--window-seconds", type=float, default=300.0)
    parser.add_argument("--input", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, action="append", required=True)
    args = parser.parse_args()
    if len(args.input) != len(args.output) or len(set(args.output)) != len(args.output):
        parser.error("Supply one distinct output path for each input")
    if (
        not all(
            math.isfinite(x) for x in (args.start, args.duration, args.window_seconds)
        )
        or args.start < 0
        or args.duration <= 0
    ):
        parser.error("Use a nonnegative start and positive finite duration")
    if args.model_dir and not args.base_dir:
        parser.error("A local adapter requires the pinned local backbone directory")
    model = get_model(args.model_dir, args.base_dir)
    for audio, output in zip(args.input, args.output):
        analyze(model, audio, args.start, args.duration, output, args.window_seconds)


if __name__ == "__main__":
    main()
