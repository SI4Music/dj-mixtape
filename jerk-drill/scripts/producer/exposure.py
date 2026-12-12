"""Build a full-history, truncated-history and omitted-response study from verified masters."""

import base64
import hashlib
import itertools
import json
import math
import subprocess
import tempfile
from copy import deepcopy
from pathlib import Path

import numpy as np
import soundfile as sf

from . import context, longform, performance
from .blind import measure
from .source import SR, digest, load, save
from .theme import name

TEMPLATE = Path(__file__).resolve().parents[2] / "assets" / "context.html.in"
TAGS = ("cue0-reply0", "cue0-reply1", "cue1-reply0", "cue1-reply1", "space")
Q = ("fit", "recognition", "surprise", "release", "enjoyment")


def omit(chart):
    out = deepcopy(chart)
    dev = out.pop("development")
    sid = dev["statement_ids"][-1]
    count = len(dev["plan"]["reply_slots"])
    t = sorted(
        (x for x in out["events"] if x.get("statement") == sid), key=lambda x: x["time"]
    )
    if len(t) <= count or not count or any(e["lane"] != "pluck" for e in t):
        raise ValueError("Expected a pluck call followed by a removable reply")
    out["events"] = [e for e in out["events"] if e not in t[-count:]]
    for key in ("order", "slots"):
        out["statements"][sid][key] = out["statements"][sid][key][:-count]
    out["statements"][sid]["reason"] = (
        "Keep the written call and leave the response empty."
    )
    return out


def omission(brief, printed, out):
    if out.exists():
        raise FileExistsError("Choose a new chart path")
    chart = load(printed / "composition.json")
    if (
        chart["brief"] != digest(brief)
        or digest(printed / "composition.json")
        != load(printed / "receipt.json")["score"]
    ):
        raise ValueError("Mismatched clock or chart")
    muted = omit(chart)
    performance.validate(muted, load(brief))
    save(out, muted)
    return {"removed_notes": len(chart["events"]) - len(muted["events"])}


def checks(brief, paths):
    docs = []
    info = []
    ref = None
    base_events = None
    for tag, path in zip(TAGS, paths, strict=True):
        chart = load(path / "composition.json")
        rec = load(path / "receipt.json")
        file = path / "mix.flac"
        audio = sf.info(file)
        if not (
            rec["score"] == digest(path / "composition.json")
            and digest(brief) == chart["brief"]
            and rec["lead"] == chart["lead"]
            and digest(file) == rec["levels"]["mix"]["sha256"]
            and rec["frames"] == audio.frames == load(brief)["frames"]
            and audio.channels == 2
            and audio.samplerate == SR
        ):
            raise ValueError("Restore matching masters, clocks and scored prints")
        performance.validate(chart, load(brief))
        if tag == "space":
            if chart != omit(docs[0]):
                raise ValueError(
                    "Space must omit only the selected reply of cue0-reply0"
                )
        else:
            dev = chart["development"]
            if f"cue{dev['cue_order']}-reply{dev['reply_order']}" != tag:
                raise ValueError("Incorrect cue or reply code")
            ids = dev["statement_ids"]
            fixed = [
                {k: v for k, v in e.items() if k not in ("key", "source_index")}
                if e.get("statement") in ids
                else e
                for e in chart["events"]
            ]
            if any(e["lane"] != "pluck" for e in fixed if e.get("statement") in ids):
                raise ValueError("Change only the selected plucks")
            if base_events is None:
                base_events = fixed
            elif fixed != base_events:
                raise ValueError(
                    "Check timing, velocity, articulation and accompaniment"
                )
        same = [
            chart["kit"],
            rec["lead"],
            rec["previous"],
            rec["effects"],
            rec["frames"],
        ]
        if ref and ref != same:
            raise ValueError("Sources differ")
        ref = same
        docs.append(chart)
        info.append(
            {
                "tag": tag,
                "score": rec["score"],
                "audio": rec["levels"]["mix"]["sha256"],
                "lufs": rec["levels"]["mix"]["lufs_i"],
                "peak": rec["levels"]["mix"]["true_peak_dbtp"],
            }
        )
    if np.ptp([i["lufs"] for i in info]) > 0.2:
        raise ValueError("Match the masters before editing the comparison")
    return docs, info


def plan(docs, duration):
    design = docs[0]["development"]
    ids = design["statement_ids"]
    size = len(design["plan"]["reply_slots"])

    def notes(doc, sid):
        return sorted(
            (e for e in doc["events"] if e.get("statement") == sid),
            key=lambda x: x["time"],
        )

    def span(seq):
        return [
            round(seq[0]["time"] - 0.14, 5),
            round(seq[-1]["time"] + seq[-1]["duration"] + 0.4, 5),
        ]

    cue = [notes(docs[0], i) for i in ids[:-1]]
    target = notes(docs[0], ids[-1])[-size:]
    windows = [span(q) for q in cue] + [span(target)]

    def describe(d, i, n=None):
        seq = notes(d, i)
        return " ".join(name(q["key"]) for q in (seq[-n:] if n else seq))

    for i in ids:
        seqs = [notes(d, i) for d in docs[:4]]
        if any(
            sorted(x["key"] for x in v) != sorted(x["key"] for x in seqs[0])
            for v in seqs
        ):
            raise ValueError("Pitch inventories changed")
    first = max(0, math.floor(target[0]["time"]) - 8)
    end = min(
        math.floor(duration), math.ceil(target[-1]["time"] + target[-1]["duration"] + 4)
    )
    if not (
        0 < windows[0][0]
        and windows[-2][1] + 1 < first < windows[-1][0]
        and windows[-1][1] < end
        and all(a[1] < b[0] for a, b in itertools.pairwise(windows))
    ):
        raise ValueError(
            "Need separated cues before the last eight seconds of lead-in and room after the reply"
        )
    return {
        "histories": [[0] * len(cue), [1] * len(cue), []]
        + ([[0, 1], [1, 0]] if len(cue) == 2 else []),
        "clips": windows,
        "cues": [q[0]["time"] for q in cue],
        "target": target[0]["time"],
        "seconds": end,
        "short_start": first,
        "fade": 0.035,
        "cue_labels": [describe(docs[k], ids[-2]) for k in (0, 2)],
        "end_labels": [describe(docs[k], ids[-1], size) for k in (0, 1)] + ["Space"],
    }


def encode(file, dest, start, end, gain, tail=False):
    # Keep one gain for every source. Encode integer second windows with extra handles.
    filt = f"volume={gain:.4f}dB"
    if tail:
        filt += f",afade=t=out:st={end - start - 0.15}:d=0.15"
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-nostdin",
            "-v",
            "error",
            "-ss",
            str(start),
            "-i",
            str(file),
            "-t",
            str(end - start),
            "-af",
            filt,
            "-ar",
            str(SR),
            "-map_metadata",
            "-1",
            "-b:a",
            "160k",
            str(dest),
        ],
        check=True,
    )
    if sf.info(dest).frames != (end - start) * SR:
        raise ValueError("Encoded timeline drift")
    return {
        "at": start,
        "sha": digest(dest),
        "data": base64.b64encode(dest.read_bytes()).decode(),
    }


def build(brief, prints, space, out, title):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use a new folder")
    paths = [prints / k for k in TAGS[:-1]] + [space]
    docs, info = checks(brief, paths)
    trace = context.trace(docs[:-1])
    config = plan(docs, load(brief)["frames"] / SR)
    # Verify that the designed changes survive the full mix in each crossed cell.
    for i in range(4):
        ids = docs[i]["development"]["statement_ids"]
        with sf.SoundFile(paths[i] / "mix.flac") as f:
            margins = []
            for e in docs[i]["events"]:
                if e.get("statement") in ids:
                    f.seek(round(SR * e["time"]))
                    x = f.read(round(SR * 0.11), dtype="float32", always_2d=True).mean(
                        1
                    )
                    # The rendered pick includes a deterministic phase locked to absolute time.
                    margins.append(
                        longform.attack(x, e, origin=round(SR * e["time"]))["margin"]
                    )
        info[i].update(
            positive=sum(v > 0 for v in margins),
            checked=len(margins),
            minimum=min(margins),
        )
    with tempfile.TemporaryDirectory() as tmp:
        d = Path(tmp)
        gain = -19 - info[0]["lufs"]
        base = encode(
            paths[0] / "mix.flac", d / "base.mp3", 0, config["seconds"], gain, True
        )
        level = measure(d / "base.mp3")
        if level["true_peak_dbtp"] > -1:
            raise ValueError("Insufficient headroom")
        patches = []
        for j, (l, r) in enumerate(config["clips"]):
            stems = (1, 4) if j == len(config["clips"]) - 1 else (2,)
            patches.append(
                [
                    encode(
                        paths[k] / "mix.flac",
                        d / f"p{j}-{k}.mp3",
                        max(0, math.floor(l) - 1),
                        min(config["seconds"], math.ceil(r) + 1),
                        gain,
                    )
                    for k in stems
                ]
            )
    header = dict(
        schema="context-study-1",
        title=title,
        **config,
        prints=info,
        trace=trace,
        dimensions=list(Q),
        gain=gain,
        base_levels=level,
        base_hash=base["sha"],
        patch_hashes=[[v["sha"] for v in q] for q in patches],
    )
    header["study"] = hashlib.sha256(
        json.dumps(header, sort_keys=True).encode()
    ).hexdigest()
    out.mkdir(exist_ok=True, parents=True)
    data = json.dumps(
        dict(header, base=base, patches=patches),
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).replace("<", "\\u003c")
    (out / "index.html").write_text(TEMPLATE.read_text().replace("@@CONFIG@@", data))
    save(out / "manifest.json", header)
    return {
        "study": header["study"],
        "seconds": config["seconds"],
        "short_start": config["short_start"],
        "mismatch_cost": trace["windows"]["all_statements"]["mismatch_cost"],
        "listener_votes": 0,
    }
