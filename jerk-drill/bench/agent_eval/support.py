"""Shared I/O for the Drill Bench agent evaluation."""
import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
BENCH = HERE.parent
sys.path.insert(0, str(BENCH))
sys.path.insert(0, str(BENCH.parent / "scripts"))
PROTOCOL = json.loads((HERE / "protocol.json").read_text())


def rows(path):
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def write_rows(path, records):
    if not records:
        raise ValueError(f"Empty table for {path}")
    keys = list(dict.fromkeys(k for row in records for k in row))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=keys)
        writer.writeheader()
        writer.writerows(records)
    tmp.replace(path)


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, ensure_ascii=False, allow_nan=False, indent=2) + "\n")
    tmp.replace(path)


def digest(text):
    return hashlib.sha256(text.encode()).hexdigest()


def catalogue():
    path = BENCH / "corpus.csv"
    if hashlib.sha256(path.read_bytes()).hexdigest() != PROTOCOL["case_lock_sha256"]:
        raise ValueError("The agent protocol requires its declared corpus edition")
    return rows(path)


def audio(path, rate=48000):
    data, sr = sf.read(path, always_2d=True, dtype="float32")
    if sr != rate or not np.all(np.isfinite(data)):
        raise ValueError(f"Unexpected audio format or samples in {path}")
    return data
