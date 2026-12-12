"""Add hand-cued, level-matched trials from local files, including full arrangements."""
import argparse
import csv
import json
from pathlib import Path
import re
import tempfile

from evaluate import audition
from review_mix import read_window
from render import number, write_json

HERE = Path(__file__).resolve().parent


def add(manifest, session, corpus):
    with corpus.open() as file:
        cases = {r["case_id"] for r in csv.DictReader(file)}
    extra = session/"pilot.json"
    existing = json.loads(extra.read_text()) if extra.exists() else []
    ids = {t["id"] for t in existing}
    session.mkdir(parents=True, exist_ok=True)
    for spec in json.loads(manifest.read_text()):
        key = spec["id"]
        if not re.fullmatch(r"[a-z0-9-]{1,60}", key) or key in ids:
            raise ValueError(f"Choose a unique trial ID for {key}")
        if spec.get("case_id") and spec["case_id"] not in cases:
            raise ValueError(f"Unknown corpus case in {key}")
        tracks = {}
        for role in ("original", "left", "right"):
            record = spec[role]
            src = manifest.parent/record["file"]
            tracks[role] = read_window(src, number(record["start_s"], "start_s", 0),
                                       number(record["duration_s"], "duration_s", .5))
        parent = session/"audio"
        parent.mkdir(exist_ok=True)
        dest = parent/key
        if dest.exists():
            raise FileExistsError(dest)
        with tempfile.TemporaryDirectory(dir=parent) as temp:
            audio = Path(temp)/"files"
            logs, spread, _ = audition(tracks, audio, metrics=False)
            audio.rename(dest)
        base = "audio/"+key+"/"
        existing.append({"id":key, "case_id":spec.get("case_id"), "song":spec["song"],
                         "artist":spec["artist"], "kind":spec["kind"], "label":spec["label"],
                         "cue":spec["cue"], "source":base+"original.flac", "left":base+"left.flac",
                         "right":base+"right.flac", "leftName":spec["leftName"], "rightName":spec["rightName"],
                         "spreadLU":spread,"levels":logs})
        if "dimensions" in spec:
            existing[-1]["dimensions"] = spec["dimensions"]
        ids.add(key)
        staged = extra.with_suffix(".tmp")
        write_json(staged, existing)
        staged.replace(extra)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("manifest",type=Path)
    p.add_argument("session",type=Path)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    args=p.parse_args()
    add(args.manifest,args.session,args.corpus)
