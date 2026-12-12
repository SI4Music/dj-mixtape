"""Build an offline phrase navigator for the earlier, build and flow prints of one song."""

import argparse
import base64
import json
import sys
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer.direction import WHY
from producer.search import meter
from producer.source import SR, digest, load


def build(brief, folder, mp3s, title, out):
    doc = load(brief)
    log = load(folder / "decisions.json")
    chart = load(folder / "played.json")
    if (
        digest(brief) != log["brief"]
        or digest(folder / "played.json") != log["played"]
        or log["intent"] != "flow"
    ):
        raise ValueError("Choose the matching flow chart")
    rows = []
    for s in log["segments"]:
        a, z = s["start"], s["stop"]
        tones = [
            p["key"] for p in chart["events"] if a <= p["bar"] < z and "statement" in p
        ]
        layers = list(dict.fromkeys(x["role"] for x in chart["form"][a:z]))
        rows.append(
            {
                "start": doc["bars"][a]["start"],
                "end": doc["bars"][z - 1]["end"],
                "bars": f"{a}–{z - 1}" if z > a + 1 else str(a),
                "tones": tones,
                "layers": layers,
                "choice": s["choice"],
                "why": s["reason"],
                "other": WHY[s["runner_up"]],
                "gap": s["margin"],
                "voice": s["voice"],
                "drums": s["drums_db"],
                "bass": s["bass_db"],
            }
        )
    audio = []
    for p in mp3s:
        if (
            p.suffix.lower() != ".mp3"
            or sf.info(p).frames != doc["frames"]
            or sf.info(p).samplerate != SR
        ):
            raise ValueError("Check the common stereo clock")
        scan = meter(p)
        if scan["true_peak_dbtp"] > -1:
            raise ValueError("Check the encoded true peak")
        audio.append(
            {"lu": scan["lufs_i"], "data": base64.b64encode(p.read_bytes()).decode()}
        )
    data = json.dumps(
        {"rows": rows, "audio": audio, "title": title, "duration": doc["frames"] / SR},
        ensure_ascii=False,
    ).replace("<", "\\u003c")
    out.write_text((ROOT / "room.html.in").read_text().replace("__PAYLOAD__", data))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for k in ["brief", "folder", "earlier", "build", "flow", "out"]:
        parser.add_argument("--" + k, required=True, type=Path)
    parser.add_argument("--title", required=True)
    a = parser.parse_args()
    build(a.brief, a.folder, [a.earlier, a.build, a.flow], a.title, a.out)
