"""Rebuild a selected arrangement with only the original performance and its numeric score."""
import argparse
import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

from refine_kick import selected_rendition


def worker(directory):
    import soundfile as sf
    from rebuild import rebuild

    audio_dir = (directory / "inputs").resolve()
    output = (directory / "out").resolve()
    allowed = {audio_dir / name for name in ("vocals.wav", "other.wav")}
    ffmpeg_reads = []
    original_open = sf.SoundFile.__init__

    def checked_audio(instance, file, *args, **kwargs):
        if isinstance(file, (str, Path)):
            resolved = Path(file).resolve()
            if resolved not in allowed and not resolved.is_relative_to(output):
                raise ValueError(f"Undeclared audio input: {file}")
        return original_open(instance, file, *args, **kwargs)

    def check_process(event, args):
        if event != "subprocess.Popen":
            return
        _, argv, _, _ = args
        if Path(argv[0]).name != "ffmpeg" or argv.count("-i") != 1:
            raise ValueError("Replay requested an unexpected subprocess")
        source = Path(argv[argv.index("-i") + 1]).resolve()
        if source not in allowed:
            raise ValueError("FFmpeg requested an undeclared input")
        ffmpeg_reads.append(source.name)

    sf.SoundFile.__init__ = checked_audio
    sys.addaudithook(check_process)
    score = json.loads((directory / "arrangement.json").read_text())
    rebuild(audio_dir, score, output)
    if set(ffmpeg_reads) != {s.name for s in allowed}:
        raise ValueError("Source audio inputs differed from the replay contract")
    (directory / "inputs-used.json").write_text(json.dumps(ffmpeg_reads))


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def run(work, results, cases):
    from waveform import waveform_check
    sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent_eval"))
    from support import write_json, write_rows

    items = json.loads((work / "manifest.json").read_text())
    valid = {item["case_id"] for item in items}
    if set(cases) - valid:
        raise ValueError("A requested case has no verified audio pair")
    existing = results / "source-only-replay.csv"
    records = {}
    if existing.exists():
        with existing.open() as stream:
            records = {r["case_id"]: r for r in csv.DictReader(stream)}
    for item in items:
        key = item["case_id"]
        base = work / key
        if (cases and key not in cases) or not (base / "completed.json").exists():
            continue
        rendition = selected_rendition(base)
        score = rendition / "score.json"
        master = rendition / "render/reconstruction.wav"
        identity = dict(score_sha256=digest(score), master_file_sha256=digest(master))
        if all(records.get(key, {}).get(k) == v for k, v in identity.items()):
            continue
        with tempfile.TemporaryDirectory(prefix="drill-replay-") as temp:
            directory = Path(temp)
            inputs = directory / "inputs"
            inputs.mkdir()
            for name in ("vocals.wav", "other.wav"):
                source = base / "original/separated" / name
                try:
                    os.link(source, inputs / name)
                except OSError:
                    shutil.copyfile(source, inputs / name)
            shutil.copyfile(score, directory / "arrangement.json")
            subprocess.run([sys.executable, str(Path(__file__).resolve()), "--worker", str(directory)],
                           check=True, cwd=directory)
            replay = waveform_check(master, directory / "out/reconstruction.wav")
            if not replay["sample_identical"]:
                raise ValueError(f"Source-only replay does not reproduce the selected master for {key}")
            ffmpeg_reads = json.loads((directory / "inputs-used.json").read_text())
            records[key] = {"case_id": key, "song": item["song"], **identity,
                            "sample_identical_to_selected_render": True, "pcm_sha256": replay["target_pcm_sha256"],
                            "ffmpeg_original_inputs": ",".join(ffmpeg_reads)}
            write_rows(existing, [records[r["case_id"]] for r in items if r["case_id"] in records])
            if key == "db-6bbc63b179":
                write_json(results / "replay.json", {"case_id": key, "rerender_decoded_pcm_identical": True,
                           "reconstruction_pcm_sha256": replay["target_pcm_sha256"], "source_stems": ffmpeg_reads,
                           "ffmpeg_source_reads": len(ffmpeg_reads), "target_audio_opened_during_rebuild": False})
            print(f"Replayed {item['song']} from original inputs", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path)
    parser.add_argument("--results", type=Path)
    parser.add_argument("--case", action="append", default=[])
    parser.add_argument("--worker", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.worker:
        worker(args.worker)
    elif args.work and args.results:
        run(args.work.resolve(), args.results.resolve(), args.case)
    else:
        parser.error("Provide --work and --results")
