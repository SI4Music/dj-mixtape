"""Export a private hidden-label deck plus a quick sequential excerpt."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.blind import build, clip
from producer.source import SR, save


def trials():
    main = "Chúc Phúc Cho Em", "Minh Vương M4U"
    yes = "Written answer", "authored/mix.flac"
    no = "Answer muted", "isolated/mix.flac"
    pairs = []

    def add(song, t, length, left, right):
        pairs.append(
            {
                "song": song[0],
                "artist": song[1],
                "start": t,
                "seconds": length,
                "sides": [{"label": a, "path": b} for a, b in [left, right]],
            }
        )

    shaped = "Backing revision", "shaped/authored/mix.flac"
    add(main, 193, 17, ("Earlier mix", "authored/before.flac"), shaped)
    add(main, 195, 14, yes, shaped)
    add(main, 234, 14, yes, shaped)
    add(main, 266, 11.4, no, yes)
    add(main, 192.5, 17, ("Earlier mix", "authored/before.flac"), yes)
    add(main, 203, 16, no, yes)
    add(
        main,
        155,
        10,
        ("First cue score", "first/mix.flac"),
        ("Revised score", "prints/db-6bbc63b179/mix.flac"),
    )
    add(main, 248, 15, no, yes)
    for t in [50, 156]:
        add(
            main,
            t,
            8,
            ("Synthesized sources", "synthetic/mix.flac"),
            ("AudioLDM sources", "authored/mix.flac"),
        )
    for title, artist, slug, start, seconds in [
        ("Thương Nhau Đến Thế", "Gia Huy", "731eb26433", 69, 11),
        ("Vết Thương", "Hoàng Khang", "24c38e8e70", 139, 12),
        ("Lo Người Ướt Áo", "Nguyễn Thạc Bảo Ngọc", "2b648888e9", 209, 12),
    ]:
        base = f"prints/db-{slug}/"
        add(
            (title, artist),
            start,
            seconds,
            ("Earlier mix", base + "before.flac"),
            ("Revised score", base + "mix.flac"),
        )
    add(main, 220, 10, yes, yes)
    return {"title": "Jerk drill • Voice and space", "pairs": pairs}


def preview(work, dest, paths, start, duration):
    with tempfile.TemporaryDirectory() as tmp:
        p = Path(tmp)
        parts = []
        for i, name in enumerate(paths):
            path = p / f"{i}.wav"
            info = clip(work / name, start, duration, path)
            parts.append(sf.read(path)[0] * 10 ** ((-18 - info["lufs_i"]) / 20))
        x = np.vstack([parts[0], np.zeros((round(0.6 * SR), 2)), parts[1]])
        sf.write(p / "preview.wav", x, SR, "PCM_24")
        subprocess.run(
            [
                "ffmpeg",
                "-loglevel",
                "error",
                "-y",
                "-i",
                str(p / "preview.wav"),
                "-c:a",
                "libmp3lame",
                "-b:a",
                "224k",
                str(dest),
            ],
            check=True,
        )
        for i, t in enumerate([0, duration + 0.6]):
            print("Excerpt", i + 1, clip(dest, t, duration, p / f"check{i}.wav"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("work", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    spec = args.work / "listen-spec.json"
    save(spec, trials())
    preview(
        args.work,
        args.out / "drill-fx-preview.mp3",
        ["isolated/mix.flac", "authored/mix.flac"],
        266,
        11.4,
    )
    preview(
        args.work,
        args.out / "chuc-phuc-cho-em-compare.mp3",
        ["authored/before.flac", "shaped/authored/mix.flac"],
        193.6,
        16.4,
    )
    deck = build(spec, args.out / "drill-fx-listen.html")
    print(
        len(deck["pairs"]),
        "pairs, worst spread",
        max(p["spread_lu"] for p in deck["pairs"]),
    )
