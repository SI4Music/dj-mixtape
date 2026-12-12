"""Hold the singer, bed, effect score and mix controls fixed while changing the performance."""

from pathlib import Path

import numpy as np
import soundfile as sf

from .bank import DEFAULT, samples
from .dynamics import automation, band, delta
from .ensemble import parts
from .fx import inputs, match, null_error, routing
from .fx_score import STOCK
from .fx_sound import arrange_returns
from .search import meter, write_audio
from .sound import master, rhythm
from .source import SR, F, digest, load, read, save


def validate(score, doc):
    n = doc["frames"] / SR
    if score["schema"] != "drill-composition-1" or len(score["form"]) != len(
        doc["bars"]
    ):
        raise ValueError("Check form and clock")
    bass_end = 0.0
    seen = set()
    for e in sorted(score["events"], key=lambda x: x["time"]):
        k = e["lane"]
        t = e["time"]
        d = e["duration"]
        if "damping" in e and (k != "hat" or not 0 <= e["damping"] <= 2):
            raise ValueError("Invalid hat damping")
        if k not in ("sub", "kick", "snare", "clap", "hat", "pluck", "strings"):
            raise ValueError("Unknown instrument")
        if not (
            0 <= t < n
            and 0 <= d <= 16
            and t + d <= n + 0.00001
            and 0 < e["gain"] <= 1.4
            and -0.92 <= e["pan"] <= 0.92
        ):
            raise ValueError("Invalid note timing, pan or velocity")
        if not 0 <= e["bar"] < len(doc["bars"]):
            raise ValueError("Bar outside chart")
        b = doc["bars"][e["bar"]]
        if not b["start"] - 0.0001 <= t < b["end"] or not 0 <= e["slot"] < 16:
            raise ValueError("Note outside declared bar")
        identity = (k, round(t * SR), e.get("key"))
        if identity in seen:
            raise ValueError("Stacked duplicate event")
        seen.add(identity)
        if k in ("sub", "strings", "pluck") and not (
            d > 0.012 and isinstance(e["key"], int) and 25 <= e["key"] <= 94
        ):
            raise ValueError("Invalid pitched note")
        if k == "strings" and e.get("part") not in (0, 1):
            raise ValueError("Unknown string voice")
        if k == "sub":
            if not (
                25 <= e["key"] <= 46
                and 25 <= e["glide"] <= 46
                and t >= bass_end - 0.000002
            ):
                raise ValueError("Overlapping or invalid sub-bass notes")
            bass_end = t + d


def verify(brief, session, score, kit):
    doc = load(brief)
    if not (
        digest(brief)
        == score["brief"]
        == load(session / "receipt.json")["brief_sha256"]
        and digest(session / "lead.wav") == score["lead"]
        and digest(session / "edit-score.json") == score["baseline_score"]
    ):
        raise ValueError("Restore the selected lead, session and edit")
    names = score["kit"]["names"]
    if set(names) != {"kick", "hat", "snare"} or any(
        Path(v).name != v or digest(kit / v) != score["kit"]["sha256"][v]
        for v in names.values()
    ):
        raise ValueError("Kit sample identity changed")
    validate(score, doc)
    return doc


def mix_rhythm(kick, sub, drums, shape, doc, ride):
    if shape:
        gain = automation(shape, doc, ride)
        kick *= gain("kick")
        sub *= gain("sub")
        drums += band(drums, 4250, "highpass") * (gain("top") - 1)[:, None]
        drums *= gain("drums")[:, None]
    return kick * ride, sub * ride, drums * ride[:, None]


def base(brief, session, doc, fx_score, bank, previous):
    if fx_score:
        fx, lead, roles, data, _ = inputs(brief, session, fx_score, bank)
        if fx["version"] != "edit" or previous is None:
            raise ValueError("Supply the full previous edit print with its FX score")
        wet, raw, ride, send, *_ = arrange_returns(lead, fx, roles, data)
        del raw
        shape = fx.get("shape")
    else:
        lead = read(session / "lead.wav")
        wet = np.zeros_like(lead)
        ride = send = np.ones(len(lead), F)
        shape = None
    p = session / "edit.flac"
    if (
        digest(p)
        != load(session / "receipt.json")["routes"]["edit"]["master"]["sha256"]
    ):
        raise ValueError("Changed baseline print")
    bed, change = routing(lead, session, "edit", wet, ride, send)
    del wet, send
    if shape:
        change += delta(shape, doc, session, "edit", ride)
    total = bed + change
    del bed, change
    previous = previous or p
    check = null_error(master(total), previous)
    old_kick, old_sub, old_drums = mix_rhythm(
        read(session / "edit-kick.wav", True),
        read(session / "edit-sub.wav", True),
        read(session / "edit-drums.wav"),
        shape,
        doc,
        ride,
    )
    common = total - old_drums - (old_kick + old_sub)[:, None] - lead
    return lead, common, total, shape, ride, check


def render(
    brief,
    session,
    scorefile,
    out,
    fx_score=None,
    bank=STOCK,
    previous=None,
    kit=DEFAULT,
    stems=False,
    contrasts=False,
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Choose an empty output folder")
    score = load(scorefile)
    doc = verify(brief, session, score, kit)
    previous = previous or (session / "edit.flac" if not fx_score else None)
    lead, common, old, shape, ride, check = base(
        brief, session, doc, fx_score, bank, previous
    )
    events = score["events"]
    kick, sub, drums = mix_rhythm(
        *rhythm(events, samples(kit, score["kit"]["names"]), doc["frames"]),
        shape,
        doc,
        ride,
    )
    pluck, strings = parts(events, lead)
    dry = lead + common + drums + (kick + sub)[:, None]
    out.mkdir(parents=True, exist_ok=True)
    if stems:
        folder = out / "stems"
        folder.mkdir()
        for key, array in [
            ("lead", lead),
            ("bed", common),
            ("kit", drums),
            ("kick", kick),
            ("808", sub),
            ("pluck", pluck),
            ("strings", strings),
        ]:
            sf.write(folder / (key + ".wav"), array, SR, subtype="FLOAT")
    del kick, sub, drums, common, lead
    levels = match(previous, meter(previous), master(dry + pluck + strings), out)
    if contrasts:
        for label in ("rhythm", "melody"):
            signal = master(dry if label == "rhythm" else old + pluck + strings)
            path = out / (label + ".flac")
            write_audio(path, signal)
            gain = levels["mix"]["lufs_i"] - meter(path)["lufs_i"]
            write_audio(path, signal * 10 ** (gain / 20))
            m = meter(path)
            if (
                abs(m["lufs_i"] - levels["mix"]["lufs_i"]) > 0.201
                or m["true_peak_dbtp"] > -1.2
            ):
                raise ValueError("Contrast outside delivery bounds")
            levels[label] = dict(**m, sha256=digest(path), gain_db=round(gain, 4))
    (out / "composition.json").write_bytes(scorefile.read_bytes())
    info = {
        "schema": "composition-print-1",
        "score": digest(scorefile),
        "lead": score["lead"],
        "previous": digest(previous),
        "effects": digest(fx_score) if fx_score else None,
        "baseline_reconstruction": check,
        "frames": doc["frames"],
        "levels": levels,
        "stem_order": "lead + bed + kit + (kick + 808) + pluck + strings",
        "listener_status": "unrated",
    }
    save(out / "receipt.json", info)
    return info
