"""Check a written score and its decoded exports. Keep human preference unmeasured."""

import itertools

import numpy as np
import soundfile as sf

from .performance import validate
from .pocket import stats
from .search import meter
from .sound import master
from .source import SR, db, digest, load, read, save


def event_summary(events):
    result = stats(events)
    sub = sorted((e for e in events if e["lane"] == "sub"), key=lambda e: e["time"])
    kick = np.array([e["time"] for e in events if e["lane"] == "kick"])
    beats = [e["time"] for e in events if e["lane"] == "snare"]

    def near(t, ms):
        return bool(len(kick) and min(abs(kick - t)) < ms / 1000)

    return dict(
        **result,
        sub_onsets_near_kicks=sum(near(e["time"], 35) for e in sub),
        crowded_hits=sum(near(t, 40) for t in beats),
        long_slides=sum(abs(e["key"] - e["glide"]) > 12 for e in sub),
        overlap=sum(
            a["time"] + a["duration"] > b["time"] + 0.000002
            for a, b in itertools.pairwise(sub)
        ),
        bass_seconds=round(sum(e["duration"] for e in sub), 3),
        events_by_lane={
            k: sum(e["lane"] == k for e in events)
            for k in sorted({e["lane"] for e in events})
        },
    )


def statements(score):
    result = []
    for j, phrase in enumerate(score["statements"]):
        run = [e for e in score["events"] if e.get("statement") == j]
        original = [score["motif"]["notes"][q]["key"] for q in phrase["order"]]
        authored = [e["key"] for e in run]
        check = len(authored) == len(original) and all(
            (a - b - phrase.get("shift", 0)) % 12 == 0
            for a, b in zip(authored, original)
        )
        result.append(
            {
                "id": j,
                "time": run[0]["time"] if run else None,
                "lane": phrase.get("lane", "pluck"),
                "pitches": authored,
                "matches_intent": check,
                "reason": phrase.get("reason", ""),
            }
        )
    return result


def confirm_stems(folder, session, receipt):
    def stereo(key):
        return read(folder / (key + ".wav"))

    def mono(key):
        return read(folder / (key + ".wav"), True)

    y = stereo("lead")
    if not np.array_equal(y, read(session / "lead.wav")):
        raise ValueError("Lead samples changed")
    y += stereo("bed")
    y += stereo("kit")
    y += (mono("kick") + mono("808"))[:, None]
    for k in ("pluck", "strings"):
        y += stereo(k)
    pred = master(y) * 10 ** (receipt["levels"]["mix"]["gain_db"] / 20)
    ref = read(folder.parent / "mix.flac")
    delta = float(db(np.linalg.norm(pred - ref) / np.linalg.norm(ref)))
    if delta > -90:
        raise ValueError("Check summed stems against the actual print")
    return {"same_lead": True, "relative_rms_db": round(delta, 3)}


def audit(brief, session, printed, out):
    if out.exists():
        raise FileExistsError("Choose a new report path")
    receipt = load(printed / "receipt.json")
    score = load(printed / "composition.json")
    doc = load(brief)
    if not (
        digest(printed / "composition.json") == receipt["score"]
        and digest(brief) == score["brief"]
        and digest(session / "lead.wav") == score["lead"] == receipt["lead"]
        and digest(session / "edit-score.json") == score["baseline_score"]
    ):
        raise ValueError("Recheck score and source fingerprints")
    validate(score, doc)
    levels = {}
    if not {"before", "mix"} <= set(receipt["levels"]) or set(receipt["levels"]) - {
        "before",
        "mix",
        "melody",
        "rhythm",
    }:
        raise ValueError("Check print labels")
    for key, level in receipt["levels"].items():
        p = printed / (key + ".flac")
        info = sf.info(p)
        if (
            info.frames != doc["frames"]
            or info.samplerate != SR
            or info.channels != 2
            or digest(p) != level["sha256"]
        ):
            raise ValueError("Changed master or clock")
        levels[key] = meter(p)
    if (
        np.ptp([v["lufs_i"] for v in levels.values()]) > 0.201
        or max(v["true_peak_dbtp"] for v in levels.values()) > -1.2
    ):
        raise ValueError("Unmatched or over-ceiling print")
    old = event_summary(load(session / "edit-score.json")["events"])
    new = event_summary(score["events"])
    motives = statements(score)
    questions = [
        f"Check the written transformation at statement {e['id']}"
        for e in motives
        if not e["matches_intent"]
    ]
    for e in score["events"]:
        if e["lane"] == "sub" and abs(e["key"] - e["glide"]) > 12:
            questions.append(f"Review glide at {e['time']:.3f} s")
    if new["crowded_hits"]:
        questions.append("Inspect kick and snare arrivals closer than 40 ms")
    check = (
        confirm_stems(printed / "stems", session, receipt)
        if (printed / "stems").exists()
        else None
    )
    result = {
        "previous": old,
        "composition": new,
        "levels": levels,
        "stems": check,
        "motives": motives,
        "clock_flags": score["clock_flags"],
        "review": questions,
        "listener_status": "unrated",
    }
    save(out, result)
    return {"previous": old, "composition": new, "stems": check, "review": questions}
