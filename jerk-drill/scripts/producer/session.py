"""Write a tempo map and note tracks to a standard MIDI file for a DAW."""

import numpy as np

from .source import digest, load

PPQ = 960


def export(brief, session, version, out, fx_score=None, composition=None):
    import mido

    plan = load(brief)
    chart = load(session / (version + "-score.json"))
    motif = load(session / "answer.json")["events"]
    bars = plan["bars"]
    labels = [b["section"] for b in bars]
    if composition:
        from .performance import validate

        chart = load(composition)
        if (
            version != "edit"
            or chart["brief"] != digest(brief)
            or chart["baseline_score"] != digest(session / "edit-score.json")
        ):
            raise ValueError("Check composition and selected version")
        validate(chart, plan)
        labels = [r["role"] for r in chart["form"]]
    start = bars[0]["start"]
    # Preserve a partial pickup as real time before the first downbeat.
    initial = (bars[0]["end"] - start) / 4
    lead_ticks = round(PPQ * start / initial)
    seconds = [b["start"] for b in bars] + [bars[-1]["end"]]
    ticks = lead_ticks + np.arange(len(seconds)) * 4 * PPQ

    def clock(t):
        return max(0, round(np.interp(t, seconds, ticks)))

    midi = mido.MidiFile(ticks_per_beat=PPQ)

    def put(name, items):
        track = midi.add_track(name)
        last = 0
        for at, _, msg in sorted(items, key=lambda e: e[:2]):
            track.append(msg.copy(time=int(at - last)))
            last = at

    def tempo(value):
        return mido.MetaMessage("set_tempo", tempo=round(1e6 * value))

    timing = [
        (0, 0, tempo(initial)),
        (0, 1, mido.MetaMessage("time_signature", numerator=4, denominator=4)),
    ]
    for i, b in enumerate(bars):
        timing.append((ticks[i], 1, tempo((b["end"] - b["start"]) / 4)))
        if i == 0 or labels[i] != labels[i - 1]:
            timing.append((ticks[i], 2, mido.MetaMessage("marker", text=labels[i])))
    put("Bar grid", timing)
    percussion = {"kick": 36, "snare": 38, "clap": 39, "hat": 42}
    lanes = {"Kit": [], "808": [], "Vowel": [], "Keys": []}
    if composition:
        lanes.update({"Pluck": [], "Low strings": [], "High strings": []})
    for control, val in ((101, 0), (100, 0), (6, 24), (38, 0), (101, 127), (100, 127)):
        lanes["808"].append(
            (
                0,
                -1,
                mido.Message("control_change", channel=0, control=control, value=val),
            )
        )
    for e in chart["events"] + motif:
        lane = e["lane"]
        if lane == "swell":
            continue
        name = {"sub": "808", "vowel": "Vowel", "keys": "Keys"}.get(lane, "Kit")
        if lane == "strings":
            name = "High strings" if e["part"] else "Low strings"
        elif lane == "pluck":
            name = "Pluck"
        channel = {
            "808": 0,
            "Vowel": 1,
            "Keys": 2,
            "Kit": 9,
            "Pluck": 4,
            "Low strings": 5,
            "High strings": 6,
        }[name]
        note = percussion.get(lane, e.get("key"))
        s = clock(e["time"])
        t = max(s + 1, clock(e["time"] + (e["duration"] or 0.046)))
        if lane == "sub":
            lanes[name].append(
                (s, 1, mido.Message("pitchwheel", channel=channel, pitch=0))
            )
            if e["glide"] != note:
                for u in np.linspace(0, 1, 17):
                    at = s + int((t - s) * (0.58 + 0.33 * u))
                    pitch = round((e["glide"] - note) * 8191 / 24 * u * u * (3 - 2 * u))
                    lanes[name].append(
                        (
                            at,
                            2,
                            mido.Message("pitchwheel", channel=channel, pitch=pitch),
                        )
                    )
        vel = min(127, max(1, round(95 * e["gain"])))
        lanes[name].append(
            (s, 3, mido.Message("note_on", channel=channel, note=note, velocity=vel))
        )
        lanes[name].append(
            (t, 0, mido.Message("note_off", channel=channel, note=note, velocity=0))
        )
    for k, events in lanes.items():
        put(k, events)
    if fx_score is not None:
        score = load(fx_score)
        if (
            score["version"] != version
            or score["inputs"]["brief"] != digest(brief)
            or score["inputs"]["master"] != digest(session / (version + ".flac"))
        ):
            raise ValueError("FX cues belong to a different performance")
        cues = []
        answers = []
        for e in score["events"]:
            if e.get("bypass"):
                continue
            label = f"{e['id']} {e['kind']}".encode("latin1", "replace").decode(
                "latin1"
            )
            cues.append((clock(e["at"]), 0, mido.MetaMessage("marker", text=label)))
            if e["kind"] != "phrase":
                continue
            for beat, pitch, length, gain in e["notes"]:
                seconds_at = e["at"] + beat * e["beat_s"]
                start = clock(seconds_at)
                finish = max(start + 1, clock(seconds_at + length * e["beat_s"]))
                answers.append(
                    (
                        start,
                        1,
                        mido.Message(
                            "note_on",
                            channel=3,
                            note=round(pitch),
                            velocity=min(127, round(100 * gain)),
                        ),
                    )
                )
                answers.append(
                    (
                        finish,
                        0,
                        mido.Message(
                            "note_off", channel=3, note=round(pitch), velocity=0
                        ),
                    )
                )
        put("FX cues", cues)
        if answers:
            put("Vocal answer", answers)
    midi.save(out)
    return {
        "tracks": len(midi.tracks),
        "tempo_events": len(bars) + 1,
        "version": version,
    }
