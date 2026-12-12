"""Retrieve only the public research inputs, outside of the installable skill."""

import argparse
import csv
import hashlib
import json
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = "https://raw.githubusercontent.com/riesacassano/Scramble_Music/ef8764a2042b7356c13360583dba2024e809cc8f/data/"
TABLES = {
    "prediction_repo.csv": (
        REPO + "E1-E2-E4/prediction.csv",
        "9f22c17399f5fc14391465b8cdafe5cdba0c5d77948d1d0d8178a219219e9825",
    ),
    "memory_repo.csv": (
        REPO + "E1-E2-E4/memory.csv",
        "4a7c942b89476c093a7391a6c6a2ac4eb86342bf9eab888920c4ec6d768e70ea",
    ),
    "stevmfiles_data.csv": (
        "https://osf.io/download/5k8jp/",
        "9763ab7e54d2db291274c8273096fd82a3d36daffee6aad9378adab98bfdd3b8",
    ),
    "rzyatfiles_1_Behavioral Rating.zip": (
        "https://osf.io/download/5h4f3/",
        "743c01d183a6a1f9d7477ab1ef84f117260a512b1eec696cbf41fd06582e6e6d",
    ),
}


def inputs(folder):
    yield from TABLES.items()
    with (folder / "prediction_repo.csv").open() as f:
        people = sorted({r["exp_subject_id"] for r in csv.DictReader(f)})
    for s in people:
        if not s.isdigit():
            raise ValueError("Expected numeric research index")
        yield (
            "reports/" + s + ".csv",
            (REPO + "primary/individual_participants/" + s + ".csv", None),
        )
    for name, url, digest in json.loads((HERE / "stimuli.json").read_text()):
        yield name, (url, digest)


def checked(p, expected):
    if expected and hashlib.sha256(p.read_bytes()).hexdigest() != expected:
        raise ValueError(f"Check the published version of {p.name}")
    return p


def write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True)
    path.write_text(
        json.dumps(data, indent=2, allow_nan=False, ensure_ascii=False) + "\n"
    )


def obtain(folder, download):
    for key, (url, sha) in inputs(folder):
        p = folder / key
        if not p.exists() and download:
            p.parent.mkdir(parents=True, exist_ok=True)
            for j in range(4):
                try:
                    with urllib.request.urlopen(url, timeout=60) as r:
                        payload = r.read()
                    if sha and hashlib.sha256(payload).hexdigest() != sha:
                        raise ValueError("Unrecognized content")
                    p.write_bytes(payload)
                    time.sleep(1)
                    break
                except urllib.error.HTTPError as e:
                    if e.code != 429 or j == 3:
                        raise
                    t = e.headers.get("Retry-After", "120")
                    time.sleep(int(t) if t.isdigit() else 120)
        if not p.is_file():
            raise FileNotFoundError(p)
        checked(p, sha)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("folder", type=Path)
    cli.add_argument("--download", action="store_true")
    args = cli.parse_args()
    obtain(args.folder, args.download)
