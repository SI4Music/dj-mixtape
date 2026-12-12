"""Decode the pinned Same-Brief recordings for the chronological controls."""

import hashlib
import subprocess
import sys
import tempfile
from pathlib import Path


def decode(source, dest):
    import duckdb

    with source.open("rb") as f:
        if (
            hashlib.file_digest(f, "sha256").hexdigest()
            != "7cbb4924a8243ab34c1a24b2e8d0f465ea5234a6af073d903a1e48ae05d226ed"
        ):
            raise ValueError("Unexpected samples.parquet")
    dest.mkdir(exist_ok=True, parents=True)
    with (
        duckdb.connect(config={"threads": 1}) as db,
        tempfile.TemporaryDirectory() as tmp,
    ):
        q = db.execute("select sample_id,audio from read_parquet(?)", [str(source)])
        while row := q.fetchone():
            key, a = row
            raw = Path(tmp) / ("song" + Path(a["path"]).suffix)
            raw.write_bytes(a["bytes"])
            subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-n",
                    "-i",
                    str(raw),
                    "-ar",
                    "12000",
                    "-ac",
                    "1",
                    "-sample_fmt",
                    "s16",
                    str(dest / (key + ".flac")),
                ],
                check=True,
            )


if __name__ == "__main__":
    decode(Path(sys.argv[1]), Path(sys.argv[2]))
