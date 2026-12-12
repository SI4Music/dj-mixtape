"""Check a downloaded float session against the delivery on the original timebase."""

import io
import json
import sys
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.fx import null_error
from producer.layer_sound import amp
from producer.layers import BUSES, WET
from producer.sound import master
from producer.source import SR, db, digest, rms


def verify(archive, delivery):
    with ZipFile(archive) as z:
        receipt = json.loads(z.read("receipt.json"))
        if receipt["levels"]["mix"]["sha256"] != digest(delivery):
            raise ValueError("Wrong master file")
        if {p[:-4] for p in z.namelist() if p.endswith(".wav")} != {
            "parent",
            *receipt["buses"],
        }:
            raise ValueError("Check the track list")
        if set(receipt["buses"]) != set(BUSES) - set(receipt["muted"]):
            raise ValueError("Check mutes")

        def channel(key):
            with sf.SoundFile(io.BytesIO(z.read(key + ".wav"))) as f:
                if (
                    f.subtype != "FLOAT"
                    or f.samplerate != SR
                    or f.channels != 2
                    or f.frames != receipt["frames"]
                ):
                    raise ValueError("Check track timebase and format")
                x = f.read(dtype="float32")
                if not np.all(np.isfinite(x)):
                    raise ValueError("Invalid track")
                return x

        parent = channel("parent")
        space = np.zeros_like(parent)
        wet = np.zeros_like(parent)
        for k in BUSES:
            if k not in receipt["muted"]:
                x = channel(k)
                if k in WET:
                    wet += x
                else:
                    space += x
    y = master(parent + space + wet)
    check = null_error(y, delivery)
    rendered = sf.read(delivery, dtype="float32")[0]
    expected = y * amp(receipt["levels"]["mix"]["gain_db"])
    check["delivery_residual_db"] = round(
        float(db(rms(rendered - expected) / rms(rendered))), 3
    )
    if check["delivery_residual_db"] > -88:
        raise ValueError("Check delivery gain")
    return check


if __name__ == "__main__":
    print(json.dumps(verify(*map(Path, sys.argv[1:])), indent=2))
