"""Check a matched pair of composition prints and a deliberately misplaced accompaniment."""

import sys
from pathlib import Path

import numpy as np
from scipy.signal import find_peaks

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import compose_audit, direction, performance, pocket, songwriting
from producer.source import digest, energies, filt, load, read


def attacks(lead):
    # A separate high-frequency onset detector. These are candidates, not phoneme boundaries.
    high = filt(lead, 2100, "highpass")
    x = energies(high, np.arange(0, len(high), 441))
    diff = np.maximum(x[3:] - x[:-3], 0)
    peaks, _ = find_peaks(
        diff, distance=12, height=max(0.0008, np.percentile(diff, 96))
    )
    return (peaks + 3) * 0.01


def occupied(events):
    return {e["bar"] for e in events if e["lane"] in ("kick", "sub")}


def metrics(score, peaks, quiet, loud):
    events = score["events"]
    low = occupied(events)
    notes = [e["time"] for e in events if e["lane"] == "pluck"]
    summary = compose_audit.event_summary(events)
    return {
        "first_kick_s": next((e["time"] for e in events if e["lane"] == "kick"), None),
        "quiet_played": len(low & quiet),
        "loud_played": len(low & loud),
        "bass_s": summary["bass_seconds"],
        "pluck": len(notes),
        "pluck_near": sum(bool(np.any(abs(peaks - t) <= 0.06)) for t in notes),
        "sub_phrases": sum(p.get("lane") == "sub" for p in score["statements"]),
        "collisions": summary["crowded_hits"],
        "slides_over_octave": summary["long_slides"],
    }


def check(brief, session, mapfile, stems, fx, old, old_audio, plan, new_audio):
    doc = load(brief)
    bars = doc["bars"]
    theme = load(mapfile)
    lead = read(session / "lead.wav", True)
    audit = load(plan / "decisions.json")
    score = load(plan / "played.json")
    reference = load(old)
    assert audit["played"] == digest(plan / "played.json")
    for audio, chart, p in [
        (old_audio, reference, old),
        (new_audio, score, plan / "played.json"),
    ]:
        receipt = load(audio.parent / "receipt.json")
        assert receipt["score"] == digest(p) and receipt["levels"]["mix"][
            "sha256"
        ] == digest(audio)
        assert receipt["effects"] == audit["effects"] == (digest(fx) if fx else None)
        assert chart["lead"] == receipt["lead"] == digest(session / "lead.wav")
        assert chart["brief"] == digest(brief) and chart["pitch_map"] == digest(mapfile)
        assert chart["kit"] == score["kit"] and chart["direction"] == score["direction"]
        performance.validate(chart, doc)
        assert all(p["matches_intent"] for p in compose_audit.statements(chart))
    evidence = direction.acoustic(doc, stems)
    # Extreme subsets only. This is a source-following diagnostic, partly shared with the planner.
    quiet = set(np.flatnonzero(np.max(evidence, 1) < -20))
    loud = set(np.flatnonzero(np.min(evidence, 1) > -5))
    voice, blocked = direction.register(
        lead, load(session / "answer.json")["events"], load(fx) if fx else None
    )
    peaks = attacks(lead)
    offset = len(bars) // 2
    design, _ = direction.plan(
        doc, theme, np.roll(evidence, offset, axis=0), voice, blocked
    )
    events = pocket.rhythm(
        bars, songwriting.forms(bars, theme, design), score["direction"]
    )
    for j, s in enumerate(design["statements"]):
        songwriting.statement(bars, theme["motif"]["notes"], s, events, j)
    shifted = occupied(events)
    result = {
        "bars": len(bars),
        "phrases": len(audit["segments"]),
        "close": sum(s["margin"] < 0.05 for s in audit["segments"]),
        "quiet": len(quiet),
        "loud": len(loud),
        "shifted_quiet_played": len(quiet & shifted),
        "shifted_loud_played": len(loud & shifted),
    }
    for label, chart in [("old", reference), ("new", score)]:
        result.update(
            {label + "_" + k: v for k, v in metrics(chart, peaks, quiet, loud).items()}
        )
    return result
