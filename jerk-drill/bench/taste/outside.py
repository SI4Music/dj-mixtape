"""Analyze anonymous song excerpts for two independent, pre-existing listening tests."""

import csv
import hashlib
import json
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
import numpy as np
import soundfile as sf
from producer.ears import Ears
from producer.musicality import describe
from producer.source import digest


def clips(x, sr, net=None):
    rows = []
    for at in (0.2, 0.5, 0.8):
        centre = int(
            np.clip(round(len(x) * at), round(sr * 2.5), len(x) - round(sr * 2.5))
        )
        y = x[centre - round(sr * 2.5) : centre + round(sr * 2.5)]
        features = describe(y, sr)
        if net is not None:
            start = int(np.clip(centre - sr * 15, 0, max(0, len(x) - sr * 30)))
            features.update(net.hear(x[start : start + sr * 30], sr))
        rows.append(features)
    return rows


def same_brief(path, out, models):
    import duckdb

    if (
        digest(path)
        != "7cbb4924a8243ab34c1a24b2e8d0f465ea5234a6af073d903a1e48ae05d226ed"
    ):
        raise ValueError("Use the pinned release of Same-Brief")
    net = Ears(models)
    with (
        duckdb.connect(config={"threads": 1}) as db,
        tempfile.TemporaryDirectory() as temp,
    ):
        q = db.execute(
            "select sample_id,audio from read_parquet(?) order by sample_id",
            [str(path)],
        )
        while row := q.fetchone():
            k, a = row
            dest = out / (k + ".json")
            if dest.exists():
                continue
            media = Path(temp) / ("input" + Path(a["path"]).suffix)
            media.write_bytes(a["bytes"])
            process = subprocess.run(
                [
                    "ffmpeg",
                    "-nostdin",
                    "-v",
                    "error",
                    "-i",
                    str(media),
                    "-ar",
                    "24000",
                    "-ac",
                    "1",
                    "-f",
                    "f32le",
                    "-",
                ],
                check=True,
                stdout=subprocess.PIPE,
            )
            x = np.frombuffer(process.stdout, dtype="<f4")
            result = {
                "id": k,
                "sha256": hashlib.sha256(a["bytes"]).hexdigest(),
                "windows": clips(x, 24000, net),
            }
            dest.write_text(json.dumps(result))
            media.unlink()
            print(k, flush=True)


def med(folder, out):
    ref = Path(__file__).resolve().parent.parent / "listener/results/med-features.csv"
    lut = {digest(x): x for x in folder.glob("*/*.mp3")}
    result = {}
    for entry in csv.DictReader(ref.open()):
        x, sr = sf.read(lut[entry["sha256"]], dtype="float32")
        result[entry["recording"]] = clips(x, sr)
    out.write_text(json.dumps(result))


if __name__ == "__main__":
    {"med": med, "brief": same_brief}[sys.argv[1]](*map(Path, sys.argv[2:]))
