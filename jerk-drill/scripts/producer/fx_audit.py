"""Assess timing and spill on isolated returns and reopen the two exported masters."""

import numpy as np
import soundfile as sf

from .fx import inputs
from .fx_score import STOCK
from .fx_sound import arrange_returns
from .search import meter
from .source import SR, db, digest, filt, load, read, rms, save

STEP = round(SR * 0.04)


def power(x):
    y = x[: len(x) // STEP * STEP].reshape(len(x) // STEP, -1)
    return np.mean(y * y, axis=1, dtype=np.float64)


def share(energy, mask):
    if not energy.sum() > 1e-10:
        return None
    return float(energy[mask].sum() / energy.sum())


def db_ratio(a, b):
    if a is None or b is None or b < 1e-10 or a < 1e-10:
        return None
    return round(float(10 * np.log10(a / b)), 4)


def exposure(lead, raw, wet, halfbar):
    # Independent detector on the centre channel, 40 ms non-overlapping frames.
    voice = power(lead.mean(axis=1))
    active = voice > 0.045**2
    raw_e = power(filt(raw, [1500, 4500], "bandpass", 3))
    wet_e = power(filt(wet, [1500, 4500], "bandpass", 3))
    shift = round(halfbar / 0.04)
    full = power(wet)
    if full.sum() < 1e-10:
        return {
            "status": "silent return",
            "raw_share": None,
            "wet_share": None,
            "shift_share": None,
            "guard_delta_db": None,
            "wet_change_db": None,
            "sub_share": None,
            "mono_share": None,
            "active_s": 0,
            "active_cells": int(active.sum()),
        }
    a, b, c = (
        share(raw_e, active),
        share(wet_e, active),
        share(np.roll(wet_e, shift), active),
    )

    def val(x):
        return round(float(x), 7) if x is not None else None

    return {
        "status": "measured"
        if active.any() and not active.all()
        else "no activity contrast",
        "raw_share": val(a),
        "wet_share": val(b),
        "shift_share": val(c),
        "guard_delta_db": db_ratio(b, a),
        "wet_change_db": db_ratio(full.sum(), power(raw).sum()),
        "sub_share": val(power(filt(wet, 110, "lowpass", 4)).sum() / full.sum()),
        "mono_share": val(power(wet.mean(1)).sum() / full.sum()),
        "active_s": round(float(0.04 * (full > 1e-6).sum()), 3),
        "active_cells": int(active.sum()),
    }


def scores(lead, score, roles, data, doc, mutes=(), keep_rides=False):
    wet, raw, _ride, _send, events, warnings = arrange_returns(
        lead, score, roles, data, mutes, keep_rides
    )
    measurements = exposure(lead, raw, wet, doc["clock"]["median_bar_s"] / 2)
    return {"measurements": measurements, "events": len(events), "warnings": warnings}


def checks(brief, session, printed, bank=STOCK):
    score, lead, roles, data, _ = inputs(brief, session, printed / "score.json", bank)
    receipt = load(printed / "print.json")
    if receipt["score_sha256"] != digest(printed / "score.json"):
        raise ValueError("Changed FX score")
    doc = load(brief)
    audit = scores(
        lead, score, roles, data, doc, receipt["mute"], receipt.get("keep_rides", False)
    )
    y = {}
    levels = {}
    for label in ["before", "mix"]:
        p = printed / (label + ".flac")
        if (
            sf.info(p).frames != doc["frames"]
            or digest(p) != receipt["delivery"][label]["sha256"]
        ):
            raise ValueError("Changed print or timeline")
        m = meter(p)
        levels[label] = m
        if m["true_peak_dbtp"] > -1.2:
            raise ValueError("True peak over delivery ceiling")
        y[label] = read(p)
    if abs(levels["mix"]["lufs_i"] - levels["before"]["lufs_i"]) > 0.20001:
        raise ValueError("Unmatched delivery levels")
    changes = []
    for e in score["events"]:
        if e.get("bypass") or e["kind"] in receipt["mute"]:
            continue
        a = round(e["at"] * SR)
        b = a + round(e["seconds"] * SR)
        ref = y["before"][a:b]
        new = y["mix"][a:b]
        relative = float(db(rms(new - ref) / max(1e-8, rms(ref))))
        contrast = None
        if e["kind"] == "pull" and b + round(SR * 0.3) < len(y["mix"]):

            def jump(z, a=a, b=b):
                return db(rms(z[b : b + round(0.30 * SR)]) / max(rms(z[a:b]), 1e-7))

            contrast = round(float(jump(y["mix"]) - jump(y["before"])), 4)
        changes.append(
            {
                "id": e["id"],
                "at": e["at"],
                "kind": e["kind"],
                "relative_delta_db": round(relative, 4),
                "arrival_delta_db": contrast,
            }
        )
    if len(receipt["events"]) != audit["events"]:
        raise ValueError("Inconsistent cue count")
    watch = []
    m = audit["measurements"]
    if m["status"] != "measured":
        watch.append(m["status"])
    if m["sub_share"] is not None and m["sub_share"] > 0.01:
        watch.append("sub energy in effects")
    if m["mono_share"] is not None and m["mono_share"] < 0.5:
        watch.append("check mono fold")
    watch.extend(
        f"Check {x['id']} at {x['at']} s"
        for x in changes
        if x["relative_delta_db"] < -35
    )
    return dict(
        **audit, levels=levels, cues=changes, watch=watch, listener_status="unrated"
    )


def audit(brief, session, printed, out, bank=STOCK):
    result = checks(brief, session, printed, bank)
    save(out, result)
    return {
        "measurements": result["measurements"],
        "watch": result["watch"],
        "levels": result["levels"],
    }
