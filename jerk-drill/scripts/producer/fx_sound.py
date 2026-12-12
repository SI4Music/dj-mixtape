"""Render short wet signals and smooth backing rides. The lead only supplies analysis and sends."""

import numpy as np
from scipy import ndimage, signal

from .fx_score import HOP, KINDS, SAMPLE, envelope
from .phrase import sing, validate_phrase
from .sound import add, window
from .source import SR, F, db, filt, rms


def check(score, roles, n):
    if score["schema"] != "drill-fx-1":
        raise ValueError("Unsupported FX score")
    if not 0 <= score["guard_db"] <= 24 or not -18 <= score["old_send_db"] <= 0:
        raise ValueError("Invalid return gain")
    ids = set()
    for e in score["events"]:
        role = e["kind"]
        start = e["at"]
        dur = e["seconds"]
        if not e["id"] or e["id"] in ids or role not in KINDS:
            raise ValueError("Check cue IDs and kinds")
        ids.add(e["id"])
        if not (
            0 <= start
            and 0.05 <= dur <= 4
            and round(start * SR) + round(dur * SR) <= n
            and 0.12 <= e["beat_s"] <= 1.6
        ):
            raise ValueError("Invalid cue time or tempo " + e["id"])
        if not (-42 <= e["db"] <= -3 and -0.9 <= e["pan"] <= 0.9):
            raise ValueError("Invalid cue level or pan")
        if role in SAMPLE and e["asset"] not in roles[SAMPLE[role]]:
            raise ValueError("Unknown or incompatible sample")
        if role in ("throw", "reverse") and not 0 <= e["source_s"] < n / SR:
            raise ValueError("Missing source vowel")
        if role == "chime" and not (
            40 <= e["key"] <= 86 and -12 <= e["interval"] <= 12
        ):
            raise ValueError("Check chime voicing")
        if role == "phrase":
            validate_phrase(e, n / SR)
        if role == "pull" and abs(start + dur - e["arrival"]) > 0.00002:
            raise ValueError("Ride must end on its marked arrival")


def pitched(shot, key, n):
    """Excite inharmonic decaying partials, retaining the original attack."""
    f = 440 * 2 ** ((key - 69) / 12)
    t = np.arange(n) / SR
    y = np.zeros(n)
    for partial, level, tau in [
        (1, 1, 0.24),
        (2.003, 0.46, 0.145),
        (3.011, 0.17, 0.120),
        (4.21, 0.075, 0.06),
    ]:
        y += level * np.sin(2 * np.pi * f * t * partial) * np.exp(-t / tau)
    src = shot[: min(n, round(0.09 * SR))]
    y[: len(src)] += (
        0.48 * src / (np.max(abs(src)) + 1e-7) * np.exp(-t[: len(src)] * 30)
    )
    return y * window(n, 0.003, 0.052)


def effect(e, mono, data):
    n = round(e["seconds"] * SR)
    u = e["beat_s"]
    y = np.zeros((n, 2), F)
    pan = e["pan"]
    kind = e["kind"]
    alt = e.get("variant", 0)
    if kind in ("throw", "reverse"):
        k = round(e["source_s"] * SR)
        z = mono[max(0, k - round(0.094 * SR)) : min(len(mono), k + round(0.085 * SR))]
        if len(z) < 0.045 * SR or rms(z) < 0.007:
            return y
        z = filt(z, [285, 5000], "bandpass") * window(len(z), 0.016, 0.036)
        if kind == "throw":
            # Progressive bandwidth loss on the echoes. No continuous delay feed.
            for i, b in enumerate([0, 0.625, 1.125, 1.5] if alt else [0, 0.75, 1.5]):
                at = round(u * b * SR)
                if at >= n:
                    break
                z = filt(z, 4200 / (1 + i * 0.65))
                speed = 1 if i == 0 else (1 - 0.014 * i if alt else 1 + 0.007 * i)
                buf = np.interp(np.arange(0, len(z), speed), np.arange(len(z)), z)
                add(y, at, buf, 0.68**i, pan * (-1) ** i)
        else:
            # Only the reverse diffuse field, never a reversed lyric.
            rng = np.random.default_rng(e["seed"])
            common = rng.normal(size=n)
            for ch in (0, 1):
                ir = 0.68 * common + 0.54 * rng.normal(size=n)
                ir *= np.exp(-np.arange(n) / n * 3.6)
                tail = signal.fftconvolve(z[::-1], ir, mode="full")[:n][::-1]
                y[:, ch] = tail * np.sqrt(1 + (-1 if ch == 0 else 1) * pan)
    elif kind == "phrase":
        sing(e, mono, y)
    elif kind == "air":
        raw = data[e["asset"]]
        wet = signal.resample(raw, n)
        p = np.linspace(0, 1, n)
        low = filt(wet, 1800)
        wave = (low + (wet - low) * p**1.7) * p**1.35
        y[:, 0] = wave * np.sqrt(1 - pan * (2 * p - 1))
        y[:, 1] = wave * np.sqrt(1 + pan * (2 * p - 1))
    elif kind == "chime":
        for i, (frac, interval) in enumerate([(0, 0), (0.58, e["interval"])]):
            at = round(frac * u * SR)
            if n - at < 0.055 * SR:
                continue
            add(
                y,
                at,
                pitched(data[e["asset"]], e["key"] + interval, n - at),
                1 if not i else 0.67,
                pan * (-1) ** i,
            )
    elif kind == "rake":
        raw = data[e["asset"]]
        begin = max(0, int(np.argmax(abs(raw[: round(0.08 * SR)]))) - round(0.005 * SR))
        sample = raw[begin : begin + round(SR * 0.105)]
        pattern = (
            [(0, 0.93), (0.39, 0.44), (0.68, 0.77)]
            if alt
            else [(0, 0.9), (0.52, 0.66), (0.765, 0.45)]
        )
        for i, (position, gain) in enumerate(pattern):
            rate = (0.9, 0.71, 0.54)[i] if alt else (0.68, 0.86, 1.05)[i]
            w = np.interp(
                np.arange(0, len(sample), rate), np.arange(len(sample)), sample
            )
            w *= np.exp(-np.arange(len(w)) / (SR * 0.028)) * window(
                len(w), 0.001, 0.012
            )
            add(y, round(position * n), w, gain, pan * (-1) ** i)
    else:
        raise ValueError("Unknown send")
    y = filt(y, [245, 6700 if kind != "rake" else 5900], "bandpass", 3)
    y *= window(
        n, 0.002 if kind == "rake" else 0.006, 0.015 if kind == "rake" else 0.032
    )[:, None]
    return y


def guard_curve(env, base, attenuation):
    # Include 20 ms of lookahead and a gradual recovery after syllables.
    a = ndimage.maximum_filter1d(env, size=8, origin=1)
    a = ndimage.gaussian_filter1d(np.clip((a / base - 0.13) / 0.56, 0, 1), 1.3)
    return 10 ** (-attenuation * a / 20)


def ride_gain(n, level):
    # Keep the last 15 ms for a smooth return ahead of the kick.
    a = min(n // 3, round(SR * 0.050))
    b = min(n // 3, round(SR * 0.015))
    p = np.ones(n, F)
    p[:a] = 0.5 - 0.5 * np.cos(np.linspace(0, np.pi, a))
    p[-b:] = 0.5 + 0.5 * np.cos(np.linspace(0, np.pi, b))
    return 10 ** (p * level / 20)


def arrange_returns(lead, score, roles, data, mute=(), keep_rides=False):
    check(score, roles, len(lead))
    if set(mute) - set(KINDS):
        raise ValueError("Unknown mute group")
    mono = lead.mean(1)
    env, base = envelope(lead)
    guards = guard_curve(env, base, score["guard_db"])
    original = np.zeros_like(lead)
    protected = np.zeros_like(lead)
    pulls = np.ones(len(lead), F)
    sends = np.ones(len(lead), F)
    log = []
    warnings = []
    # Scale each effect by its loudest 50 ms against the measured lead reference.
    for e in score["events"]:
        k = e["kind"]
        i = round(e["at"] * SR)
        n = round(e["seconds"] * SR)
        r = slice(i, i + n)
        if e.get("bypass", False):
            continue
        if k in mute and (not keep_rides or k == "pull"):
            continue
        if k == "pull":
            pulls[r] = np.minimum(pulls[r], ride_gain(n, e["db"]))
            log.append(
                {"id": e["id"], "kind": k, "time_s": e["at"], "ride_db": e["db"]}
            )
            continue
        y = effect(e, mono, data)
        anchor = np.sqrt(
            ndimage.uniform_filter1d(
                np.mean(y * y, 1), round(0.05 * SR), mode="constant"
            ).max()
        )
        if anchor < 1e-6:
            warnings.append(
                {"id": e["id"], "reason": "silent source", "time_s": e["at"]}
            )
            continue
        if k in mute:
            sends[r] = np.minimum(sends[r], ride_gain(n, score["old_send_db"]))
            continue
        y *= min(
            base * 10 ** (e["db"] / 20) / anchor, 0.175 / max(np.max(abs(y)), 1.0e-9)
        )
        wet = project(y, i, guards)
        original[r] += y
        protected[r] += wet
        sends[r] = np.minimum(sends[r], ride_gain(n, score["old_send_db"]))
        change = float(db(rms(wet) / rms(y)))
        if change < -9:
            warnings.append(
                {
                    "id": e["id"],
                    "time_s": e["at"],
                    "reason": "mostly masked, move or remove",
                }
            )
        log.append(
            {
                "id": e["id"],
                "time_s": e["at"],
                "kind": k,
                "guard_change_db": round(change, 3),
                "peak_dbfs": round(float(db(abs(wet).max())), 3),
                "wet_rms": round(float(rms(wet)), 7),
            }
        )
    return protected, original, pulls, sends, log, warnings


def project(y, i, guards):
    g = np.interp(
        np.arange(i, i + len(y)), np.arange(len(guards)) * HOP + HOP / 2, guards
    ).astype(F)
    mid = y.mean(1, keepdims=True)
    return mid * g[:, None] + (y - mid) * np.sqrt(g[:, None])


def revise_positions(lead, score, bars, roles, data):
    """One bounded retry. A suppressed pickup may move earlier, with an explicit bypass option."""
    from copy import deepcopy

    check(score, roles, len(lead))
    v = lead.mean(1)
    env, base = envelope(lead)
    guard = guard_curve(env, base, score["guard_db"])
    starts = [b["start"] for b in bars]
    revised = deepcopy(score)
    changes = []
    for e in revised["events"]:
        if e.get("bypass") or e["kind"] == "pull":
            continue
        y = effect(e, v, data)
        t = e["at"]
        u = e["beat_s"]
        if rms(y) < 1e-6:
            before = -120.0
        else:
            before = float(db(rms(project(y, round(t * SR), guard)) / rms(y)))
        if before >= -9.0:
            continue
        options = []
        if e["kind"] in ("rake", "air", "reverse") and before > -100:
            for slots in range(1, 9):
                at = round(t - u * slots * 0.25, 6)
                if at < 0.02:
                    continue
                if any(
                    k["kind"] != "pull"
                    and not k.get("bypass")
                    and k is not e
                    and k["at"] - 0.035 < at + e["seconds"]
                    and k["at"] + k["seconds"] + 0.035 > at
                    for k in revised["events"]
                ):
                    continue
                loss = float(db(rms(project(y, round(at * SR), guard)) / rms(y)))
                if loss >= -7 and loss > before + 3:
                    options.append((loss - 0.55 * slots, at, loss))
        if options:
            _, at, loss = max(options)
            e["at"] = at
            e["bar"] = max(0, int(np.searchsorted(starts, at, side="right")) - 1)
            e["reason"] = "Move the suppressed effect to an earlier opening"
            choice = "moved"
        else:
            e["bypass"] = True
            choice = "bypassed"
            loss = None
        changes.append(
            {
                "id": e["id"],
                "kind": e["kind"],
                "action": choice,
                "original_s": t,
                "after_s": e["at"] if choice == "moved" else None,
                "guard_before_db": round(before, 3),
                "guard_after_db": round(loss, 3) if loss is not None else None,
            }
        )
    revised["events"].sort(key=lambda e: e["at"])
    revised["changes"] = changes
    return revised
