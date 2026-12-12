"""Derive indicators for a single pinned MusicPrefs parquet. No labels are used."""

import csv
import hashlib
import io
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import soundfile as sf
from producer.musicality import describe


def extract(src, dest):
    import duckdb

    pins = json.loads((Path(__file__).parent / "sources.json").read_text())
    file = next((r for r in pins["shards"] if r["file"] == src.name), None)
    with src.open("rb") as fp:
        if (
            not file
            or hashlib.file_digest(fp, "sha256").hexdigest() != file["sha256"]
            or dest.name != f"shard{file['index']}.csv"
        ):
            raise ValueError("Use the pinned MusicPrefs file and matching output index")
    with (
        duckdb.connect(config={"threads": 1}) as db,
        dest.with_suffix(".part").open("w") as out,
    ):
        q = db.execute("select audio,system,prompt from read_parquet(?)", [str(src)])
        count = 0
        while row := q.fetchone():
            a, system, prompt = row
            x, sr = sf.read(io.BytesIO(a["bytes"]), dtype="float32")
            record = dict(
                seconds=round(len(x) / sr, 3),
                name=a["path"],
                system=system,
                prompt_hash=hashlib.sha256(prompt.encode()).hexdigest(),
                **describe(x, sr),
            )
            if not count:
                writer = csv.DictWriter(out, record)
                writer.writeheader()
            writer.writerow(record)
            count += 1
        if count != 420:
            raise ValueError(f"Unexpected row count {count}")
    dest.with_suffix(".part").replace(dest)


if __name__ == "__main__":
    extract(*map(Path, sys.argv[1:]))
