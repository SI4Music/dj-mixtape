"""Audit written motifs, acoustic returns and expectations without assigning a taste score."""

import itertools

import numpy as np

from . import ensemble, form_memory, memory, motif, performance, recurrence
from .source import SR, digest, load, read, save


def attack(mix, e, origin=0):
    """Matched-filter localization for this renderer's dry pick. The other pitches are controls."""
    if e["lane"] != "pluck":
        return None
    start = round(e["time"] * SR) - origin
    y = mix[start : start + round(SR * min(0.105, e["duration"]))].astype(float)
    scores = {}
    for shift in (0, -7, -5, -2, -1, 1, 2, 5, 7):
        x = ensemble.strike(dict(e, key=e["key"] + shift))[: len(y)].astype(float)
        scores[shift] = float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-10))
    return {
        "correlation": round(scores[0], 5),
        "margin": round(scores[0] - max(scores[s] for s in scores if s), 5),
    }


def local_chord(e, bars):
    b = bars[e["bar"]]
    if b.get("root") is None or b.get("third") not in (3, 4):
        return None
    offset = (e["key"] - b["root"]) % 12
    return {
        "root": b["root"],
        "offset": offset,
        "role": {0: "root", b["third"]: "third", 7: "fifth"}.get(
            offset, "outside triad"
        ),
    }


def map_phrases(score, bars, mix):
    lines = []
    for index, statement in enumerate(score["statements"]):
        notes = sorted(
            [e for e in score["events"] if e.get("statement") == index],
            key=lambda e: e["time"],
        )
        if not notes:
            continue
        lines.append((notes[0]["time"], index, notes))
    output = []
    previous = []
    for _, index, notes in sorted(lines):
        keys = [e["key"] for e in notes]
        stamps = [e["time"] for e in notes]
        # Actual bar position instead of elapsed seconds keeps local tempo changes out of the rhythm.
        ticks = [16 * e["bar"] + e["slot"] for e in notes]
        if any(a >= b for a, b in itertools.pairwise(ticks)):
            raise ValueError("Use ordered monophonic motif statements")
        eligible = [i for i, r in enumerate(output) if r["end_s"] <= stamps[0]]
        history = [previous[j] for j in eligible]
        match = memory.recall((keys, ticks), history)
        if match:
            ref = output[eligible[match.pop("earlier_index")]]
            match.update(
                statement=ref["statement"], gap_bars=notes[0]["bar"] - ref["bar"]
            )
        series = []
        for j, e in enumerate(notes):
            note = {
                "time": e["time"],
                "pitch": e["key"],
                "chord": local_chord(e, bars),
                "print_check": attack(mix, e),
            }
            if j:
                p = memory.predict(keys[:j], [a for a, _ in history])
                step = int(np.clip(keys[j] - keys[j - 1], -12, 12))
                q = memory.prior(keys[:j])
                heard = memory.recognized(keys[:j], ticks[:j], history)
                guarded = p if heard else q
                note.update(
                    memory.describe(p, step),
                    population_bits=round(float(-np.log2(q[step + 12])), 4),
                    recognized_opening=heard,
                    guarded=memory.describe(guarded, step),
                )
            series.append(note)
        source = score.get("motif", {}).get("notes", [])
        n = min(len(source), len(notes))
        origin = None
        if n >= 3 and all("eighth" in b for b in source[:n]):
            ref = [b["key"] for b in source[:n]]
            grid = [2 * b["eighth"] for b in source[:n]]
            if min(np.diff(grid)) > 0:
                origin = {
                    "notes_compared": n,
                    "change": memory.relation(ref, grid, keys[:n], ticks[:n]),
                    "extra_notes": len(notes) - n,
                }
        output.append(
            {
                "against_vocal": origin,
                "statement": index,
                "bar": notes[0]["bar"],
                "lane": notes[0]["lane"],
                "start_s": stamps[0],
                "end_s": round(stamps[-1] + notes[-1]["duration"], 6),
                "nearest": match,
                "notes": series,
            }
        )
        previous.append((keys, ticks))
    return output


def experiment(report, score):
    if "development" not in score:
        return None
    setup = score["development"]
    n = len(setup["plan"]["reply_slots"])
    ids = setup["statement_ids"]
    phrases = {s["statement"]: s for s in report}
    cues = [phrases[i] for i in ids[:-1]]
    target = phrases[ids[-1]]
    answer = target["notes"][-n:]
    checks = [e["print_check"] for j in ids for e in phrases[j]["notes"]]
    return {
        "cue": setup["cue_order"],
        "reply": setup["reply_order"],
        "delay_bars": target["bar"] - cues[-1]["bar"],
        "delay_seconds": round(answer[0]["time"] - cues[-1]["start_s"], 3),
        "reply_notes": [e["pitch"] for e in answer],
        "reply_bits": [e["surprise_bits"] for e in answer],
        "guarded_bits": [e["guarded"]["surprise_bits"] for e in answer],
        "ending": answer[-1]["chord"],
        "strongest_template": sum(x["margin"] > 0 for x in checks),
        "tested_notes": len(checks),
        "weakest_margin": min(x["margin"] for x in checks),
        "preference": None,
    }


def prompts(rows):
    if len(rows) < 2:
        return []
    first = rows[0]
    eligible = [
        s for s in rows if s["bar"] - first["bar"] >= 16 and len(s["notes"]) >= 3
    ]
    if not eligible:
        return []
    last = eligible[-1]

    def pitches(s):
        return [n["pitch"] for n in s["notes"]]

    repeated = [s for s in eligible if pitches(s) == pitches(first)]
    questions = [
        {
            "times": [first["start_s"], last["start_s"]],
            "test": "Play both in context. Can the opening idea be sung back after the last reply?",
        }
    ]
    if repeated:
        questions.append(
            {
                "times": [first["start_s"], repeated[-1]["start_s"]],
                "test": "The pitches repeat. Compare a missing last note with the written answer. Keep the pickup clear.",
            }
        )
    ranked = [
        (n["surprise_bits"] - n["population_bits"], n["time"], s["start_s"])
        for s in eligible
        for n in s["notes"][1:]
    ]
    if ranked and max(ranked)[0] > 0:
        bits, t, start = max(ranked)
        questions.append(
            {
                "times": [start, t],
                "excess_bits": round(bits, 4),
                "test": "The earlier statements made this interval less expected. Keep this note fixed and change the lead-in. Does the surprise serve the return?",
            }
        )
    return questions


def audit(brief, printed, out, plan=None):
    doc = load(brief)
    receipt = load(printed / "receipt.json")
    chart = printed / "composition.json"
    score = load(chart)
    audio = printed / "mix.flac"
    if not (
        digest(brief) == score["brief"]
        and digest(chart) == receipt["score"]
        and digest(audio) == receipt["levels"]["mix"]["sha256"]
        and score["lead"] == receipt["lead"]
        and doc["frames"] == receipt["frames"]
    ):
        raise ValueError(
            "Use the original clock, chart and decoded print from one composition"
        )
    performance.validate(score, doc)
    mono = read(audio, True)
    if len(mono) != doc["frames"]:
        raise ValueError("Timeline length mismatch")
    bars = doc["bars"]
    rows = map_phrases(score, bars, mono)
    report = {
        "schema": "drill-memory-1",
        "score": receipt["score"],
        "audio": receipt["levels"]["mix"]["sha256"],
        "sections": form_memory.timeline(bars),
        "audio_returns": recurrence.landmarks(bars, mono, SR),
        "statements": rows,
        "prompts": prompts(rows),
        "experiment": experiment(rows, score),
        "listener_preference": None,
        "interpretation": "Section roles and note intervals have different alphabets. Never add their bits. Acoustic repeats and chord tones are inspection points only.",
    }
    options = motif.develop(score, doc, load(plan)) if plan else {}
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise FileExistsError("Choose an empty destination")
    for tag, s in options.items():
        save(out / (tag + ".json"), s)
    save(out / "memory.json", report)
    return {
        "sections": len(report["sections"]),
        "landmarks": len(report["audio_returns"]),
        "statements": len(rows),
        "experiment": report["experiment"],
        "charts": list(options),
        "listener_preference": None,
    }
