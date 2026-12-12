"""Produce a private level-matched comparison and a short sequential sample from original-only sessions."""

import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.blind import build, clip
from producer.source import SR, save


def trials():
    song = "Chúc Phúc Cho Em"
    artist = "Minh Vương M4U"
    pairs = []
    paths = {
        "Earlier mix": "return/before",
        "Rhythm change": "return/rhythm",
        "Melodic parts": "return/melody",
        "New arrangement": "return/mix",
        "Late pocket": "late/mix",
        "First draft": "lift/mix",
    }

    def pair(t, n, left, right, title=song, act=artist):
        pairs.append(
            {
                "song": title,
                "artist": act,
                "start": t,
                "seconds": n,
                "sides": [
                    {"path": paths[s] + ".flac", "label": s} for s in (left, right)
                ],
            }
        )

    earlier = "Earlier mix"
    new = "New arrangement"
    pair(1, 13, earlier, "Melodic parts")
    pair(66, 16, earlier, new)
    pair(88, 14, earlier, "Rhythm change")
    pair(95, 12, new, "Late pocket")
    pair(117, 12, earlier, new)
    pair(181, 13, "Late pocket", new)
    pair(206, 17, earlier, new)
    pair(208, 13, "Rhythm change", new)
    pair(218, 14, "First draft", new)
    pair(228, 16, earlier, new)
    pair(248, 12, "Melodic parts", new)
    pair(164, 11, new, new)
    return {"title": "Five notes · matched arrangements", "pairs": pairs}


def preview(work, dest):
    with tempfile.TemporaryDirectory() as t:
        root = Path(t)
        x = []
        for j, part in enumerate(["before", "mix"]):
            p = root / (part + ".wav")
            scan = clip(work / "return" / (part + ".flac"), 66.6, 15.4, p)
            x.append(sf.read(p)[0] * 10 ** ((-17 - scan["lufs_i"]) / 20))
        wave = np.vstack([x[0], np.zeros((round(0.6 * SR), 2)), x[1]])
        sf.write(root / "preview.wav", wave, SR, subtype="PCM_24")
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(root / "preview.wav"),
                "-c:a",
                "libmp3lame",
                "-b:a",
                "224k",
                str(dest),
            ],
            check=True,
        )
        levels = [
            clip(dest, t, 15.4, root / f"check-{i}.wav") for i, t in enumerate([0, 16])
        ]
        if (
            abs(levels[0]["lufs_i"] - levels[1]["lufs_i"]) > 0.2
            or max(d["true_peak_dbtp"] for d in levels) > -1.2
        ):
            raise ValueError("Check preview loudness")
        print(levels, flush=True)
        return levels


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("work", "out"):
        p.add_argument(k, type=Path)
    a = p.parse_args()
    a.out.mkdir(parents=True, exist_ok=True)
    spec = a.work / "listening.json"
    save(spec, trials())
    levels = preview(a.work, a.out / "five-notes-AB.mp3")
    save(a.out / "preview.json", levels)
    data = build(spec, a.out / "five-notes-blind.html")
    print(len(data["pairs"]), max(r["spread_lu"] for r in data["pairs"]))
