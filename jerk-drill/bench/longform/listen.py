"""Prepare a private blind two-by-two audition with shared audio outside the manipulated notes."""

import itertools
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import soundfile as sf

# isort: split
from common import HERE, write

# isort: split
from producer import blind, longform
from producer.source import SR, load
from producer.theme import name


def build(brief, root, dest, title):
    dest.mkdir(parents=True, exist_ok=True)
    if any((dest / p).exists() for p in ["session.json", "listening.html"]):
        raise FileExistsError("Use a new study folder")
    with tempfile.TemporaryDirectory() as scratch:
        folder = Path(scratch)
        cells = []
        for cue, reply in itertools.product((0, 1), repeat=2):
            tag = f"cue{cue}-reply{reply}"
            path = root / tag
            longform.audit(brief, path, folder / tag)
            report = load(folder / tag / "memory.json")
            score = load(path / "composition.json")
            plan = score["development"]["plan"]
            ids = score["development"]["statement_ids"]
            notes = {p["statement"]: p for p in report["statements"]}
            if (report["experiment"]["cue"], report["experiment"]["reply"]) != (
                cue,
                reply,
            ):
                raise ValueError("Mislabeled take")
            receipt = load(path / "receipt.json")
            fixed = [
                (
                    e["time"],
                    e["duration"],
                    e["gain"],
                    e["pan"],
                    e["lane"],
                    e["bar"],
                    e["slot"],
                    e["statement"],
                )
                if e.get("statement") in ids
                else e
                for e in score["events"]
            ]
            identity = [
                fixed,
                plan,
                ids,
                score["kit"],
                receipt["lead"],
                receipt["previous"],
                receipt["effects"],
            ]
            if not cells:
                reference = identity
            if reference != identity:
                raise ValueError("Non-pitch dimensions or source recording differ")
            n = len(plan["reply_slots"])
            phrases = [[e["pitch"] for e in notes[i]["notes"]] for i in ids]
            if cells:
                if any(
                    sorted(x) != sorted(y)
                    for x, y in zip(phrases, cells[0]["phrases"], strict=True)
                ):
                    raise ValueError("Keep pitch inventory constant")
                if reply == 1 and phrases[:-1] != cells[-1]["phrases"][:-1]:
                    raise ValueError("Cue order changed")
                if reply == 0 and phrases[-1] != cells[0]["phrases"][-1]:
                    raise ValueError("Reply changed")
                if (
                    reply == 1
                    and len(cells) == 3
                    and phrases[-1] != cells[1]["phrases"][-1]
                ):
                    raise ValueError("Reply changed")
                if phrases[-1][:-n] != cells[0]["phrases"][-1][:-n]:
                    raise ValueError("Call changed")
            cells.append(
                {
                    "tag": tag,
                    "chart": report["score"],
                    "audio": report["audio"],
                    "experiment": report["experiment"],
                    "phrases": phrases,
                    "cue_notes": " ".join(map(name, phrases[-2])),
                    "reply_notes": " ".join(map(name, phrases[-1][-n:])),
                    "lufs": receipt["levels"]["mix"]["lufs_i"],
                    "peak": receipt["levels"]["mix"]["true_peak_dbtp"],
                }
            )
        if not np.ptp([s["lufs"] for s in cells]) <= 0.2:
            raise ValueError("Match the full songs first")
        begin = max(0, int(notes[ids[0]]["start_s"]) - 3)
        duration = (
            min(int(receipt["frames"] / SR), int(notes[ids[-1]]["end_s"]) + 5) - begin
        )
        cues = [round(notes[i]["start_s"] - begin, 4) for i in ids[:-1]]
        answer = round(notes[ids[-1]]["notes"][-n]["time"] - begin, 4)
        cuts = [
            [
                round(notes[i]["start_s"] - begin - 0.25, 4),
                round(notes[i]["end_s"] - begin + 0.45, 4),
            ]
            for i in ids[:-1]
        ]
        cuts.append(
            [round(answer - 0.25, 4), round(notes[ids[-1]]["end_s"] - begin + 0.45, 4)]
        )
        if (
            cuts[0][0] < 0
            or cuts[-1][-1] > duration
            or any(a[1] >= b[0] for a, b in itertools.pairwise(cuts))
        ):
            raise ValueError("Need space around each response")
        # Shared decoded bed from 00. Only use 10 for the earlier cues and 01 for the return.
        sources = []
        for i in (0, 2, 1):
            path = root / cells[i]["tag"] / "mix.flac"
            wav = folder / f"{i}.wav"
            scan, src = blind.matched(wav, -19, blind.clip(path, begin, duration, wav))
            cells[i]["encoded"] = scan
            sources.append(src)
        pcm = sf.read(folder / "0.mp3", dtype="float32")[0]
        wave = np.array([np.max(np.abs(v)) for v in np.array_split(pcm, 195)])
        config = {
            "title": title,
            "begin": begin,
            "seconds": duration,
            "cues": cues,
            "answer": answer,
            "cuts": cuts,
            "wave": (wave / wave.max()).round(4).tolist(),
            "cells": cells,
        }
        write(dest / "session.json", config)
        data = json.dumps(
            dict(config, sources=sources), ensure_ascii=False, allow_nan=False
        ).replace("<", "\\u003c")
        (dest / "listening.html").write_text(
            (HERE / "study.html.in").read_text().replace("@@CONFIG@@", data)
        )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3]), sys.argv[4])
