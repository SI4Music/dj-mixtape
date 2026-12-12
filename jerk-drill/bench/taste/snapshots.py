"""Optional local reconstruction of the fixed Arena sample and the stereo gap audit."""

import csv
import hashlib
import io
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf
from arena_eval import build
from learn import ROOT
from producer.musicality import describe
from producer.taste import energy_track, gaps


def arena(tree, work):
    # The frozen manifest contains public battle IDs. Never export prompt or user strings.
    table = {
        r["battle"]: r for r in csv.DictReader((ROOT / "results/arena.csv").open())
    }
    ids = []
    out = work / "features"
    out.mkdir(parents=True, exist_ok=True)
    users = {}
    for p in sorted((tree / "battle_data").glob("*/*.json")):
        if p.stem not in table:
            continue
        r = json.loads(p.read_text())
        saved = table[p.stem]
        assert p.stem == r["battle_uuid"] and r["preference"] == saved["label"]
        g = users.setdefault(r["user_pseudonym"], saved["group"])
        assert g == saved["group"]
        style = bool(
            re.search(
                r"\b(?:trap|drill|rap|rapper|hip[\s\-]?hop|boom bap|rapping|phonk|grime|v[\s\-]?pop)\b",
                r["prompt"],
                re.IGNORECASE,
            )
        )
        assert style == (saved["stratum"] == "related")
        ids.append(
            {
                "id": p.stem,
                "vocal": not r["is_instrumental"],
                "style": style,
                "user": g,
                "choice": r["preference"],
                "seconds": min(
                    r["total_listening_time_a"], r["total_listening_time_b"]
                ),
                "prebaked": r["is_prebaked"],
            }
        )
        pair = []
        for side in "ab":
            file = (tree / r["audio_" + side]).resolve()
            if not file.is_relative_to(tree.resolve()):
                raise ValueError("Use local Arena paths")
            with file.open("rb") as src:
                data = src.read(411000)
            sha = hashlib.sha256(data).hexdigest()
            if sha != saved["prefix_" + side]:
                raise ValueError("Different recording")
            with sf.SoundFile(io.BytesIO(data)) as media:
                sr = media.samplerate
                x = media.read(10 * sr, dtype="float32")
            windows = [
                describe(x[int(a * sr) : int((a + 5) * sr)], sr) for a in (0, 2.5, 5)
            ]
            pair.append({"hash": sha, "windows": windows})
        (out / (p.stem + ".json")).write_text(json.dumps(pair))
    ids.sort(key=lambda r: hashlib.sha256(("taste01:" + r["id"]).encode()).digest())
    assert len(ids) == 668
    (work / "arena_index.json").write_text(json.dumps(ids))
    build(work, work / "arena.csv")


def structure(folder, features, dest):
    result = {}
    for i in range(1, 35):
        k = f"S{i:03}"
        w = json.loads((features / (k + ".json")).read_text())
        assert w["id"] == k
        p = energy_track(folder / (k + ".flac"))
        result[k] = {
            "gaps": gaps(p),
            "seconds": len(p) / 10,
            "estimates": {
                f: round(float(np.mean([z[f] for z in w["windows"]])), 4)
                for f in ("CE", "PQ", "Musicality", "Naturalness")
            },
        }
    dest.write_text(json.dumps(result, indent=2) + "\n")


if __name__ == "__main__":
    {"arena": arena, "structure": structure}[sys.argv[1]](*map(Path, sys.argv[2:]))
