"""Score returns and subtractions on an existing, verifiable composition print."""

from collections import Counter
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
import soundfile as sf
from scipy import ndimage, signal

from . import performance
from .bank import samples
from .ensemble import parts
from .fx import match, null_error
from .fx_score import envelope, openings
from .layer_audit import audit
from .layer_sound import SOURCES, WET, amp, follow, n, returns
from .search import meter, write_audio
from .sound import master, rhythm, window
from .source import SR, F, digest, load, read, save

BUSES = ("motion", "focus", *WET)
DUCK = {
    "double": 1.5,
    "echo": 10,
    "bloom": 8,
    "glass": 5,
    "room": 2,
    "brush": 4,
    "grit": 0,
}
PROTECTED = {**DUCK, "room": 6.4, "brush": 6, "bloom": 8.1, "echo": 11.5}
SCHEMA = "performance-layers-1"
DONORS = ("glass", "echo", "bloom", "brush")


def parent(brief, session, printed, kit):
    song = load(printed / "composition.json")
    doc = performance.verify(brief, session, song, kit)
    receipt = load(printed / "receipt.json")
    stamp = {
        "composition": digest(printed / "composition.json"),
        "master": digest(printed / "mix.flac"),
        "brief": digest(brief),
        "lead": song["lead"],
        "effects": receipt["effects"],
        "previous": receipt["previous"],
    }
    if (
        receipt["schema"] != "composition-print-1"
        or receipt["frames"] != doc["frames"]
        or stamp["master"] != receipt["levels"]["mix"]["sha256"]
        or stamp["composition"] != receipt["score"]
        or stamp["lead"] != receipt["lead"]
    ):
        raise ValueError("The printed performance, clock or receipt changed")
    return doc, song, stamp


def event(bus, start, end, db, why, seed, **extra):
    return dict(
        bus=bus,
        source=extra.pop("source", SOURCES.get(bus, "bed")),
        start=round(float(start), 5),
        end=round(float(end), 5),
        db=db,
        why=why,
        seed=seed,
        **extra,
    )


def validate(score, stamp, frames):
    if score["schema"] != SCHEMA or score["inputs"] != stamp:
        raise ValueError("Choose the matching composition print")
    if set(score["duck_db"]) != set(WET) or any(
        not 0 <= d <= 18 for d in score["duck_db"].values()
    ):
        raise ValueError("Check keyed return depths")
    if set(score["trim_db"]) != set(BUSES) or any(
        not -40 <= d <= 6 for d in score["trim_db"].values()
    ):
        raise ValueError("Check bus trims")
    used = set()
    for e in score["events"]:
        bus = e["bus"]
        key = bus, e["source"], n(e["start"])
        if (
            bus not in BUSES
            or key in used
            or not e["why"].strip()
            or not isinstance(e["seed"], int)
            or not 0 <= e["seed"] <= 2**32 - 1
            or not 0 <= key[-1] < n(e["end"]) <= frames
            or n(e["end"]) - key[-1] < n(0.12)
            or not -48 <= e["db"] <= (-1 if bus in WET or bus == "focus" else 4)
        ):
            raise ValueError("Check cue, timing, role and gain")
        used.add(key)
        if bus == "motion":
            if e["source"] not in (
                "bed",
                "sides",
                "kick",
                "drums",
                "top",
                "sub",
                "image",
                "air",
                "body",
            ):
                raise ValueError("Unknown ride")
        elif e["source"] != SOURCES.get(bus, "bed"):
            raise ValueError("Check the donor bus")
        if bus in DONORS:
            if not (
                0.08 <= e["take"] <= 0.48
                and 0 <= n(e["source_at"]) <= frames - n(e["take"])
                and e["end"] - e["start"] <= 6
            ):
                raise ValueError("Invalid sample crop or return duration")
            if bus == "echo" and not -0.85 <= e["pan"] <= 0.85:
                raise ValueError("Echo pan")
        if bus in ("motion", "focus") and (
            e["db"] < 0 and amp(score["trim_db"][bus]) * (1 - amp(e["db"])) > 1
        ):
            raise ValueError("Avoid inverting the original bus with a delta trim")
        if bus in ("motion", "focus") and any(
            p["bus"] == bus
            and p["source"] == e["source"]
            and p["end"] > e["start"]
            and e["end"] > p["start"]
            for p in score["events"]
            if p is not e
        ):
            raise ValueError("Overlapping gain edits on a source")


def reserve(events, notes):
    """Leave scored answers audible. A gap in the vocal might already be occupied."""
    protect = [
        (note["time"] - 0.09, note["time"] + note["duration"] + 0.11)
        for note in notes
        if note["lane"] == "pluck"
    ]
    kept = []
    withheld = []
    for cue in events:
        if cue["bus"] in ("echo", "brush", "bloom", "glass", "double") and any(
            cue["start"] < b and cue["end"] > a for a, b in protect
        ):
            withheld.append(
                {
                    "bus": cue["bus"],
                    "start": cue["start"],
                    "reason": "The composed pluck already answers here.",
                }
            )
        else:
            kept.append(cue)
    return kept, withheld


def draft(doc, song, lead):
    bars = doc["bars"]
    env, ref = envelope(lead)
    end = len(lead) / SR
    events = []

    def put(k, t, u, db, why, **kw):
        if t >= 0 and u - t >= 0.121 and u <= end - 0.001:
            events.append(event(k, t, u, db, why, 1200 + len(events), **kw))

    put(
        "focus",
        0,
        end - 0.002,
        -2.8,
        "Make space in the accompaniment during the words.",
    )
    last = -10
    for a, b, t in openings(env, ref):
        if b - a < 0.32 or a - last < 7 or t < 0.18:
            continue
        put(
            "echo",
            a - 0.025,
            min(b + 0.21, a + 1.2),
            -8,
            "Repeat the tail into the rest.",
            source_at=round(t - 0.126, 5),
            take=0.197,
            pan=0.58 if len(events) % 2 else -0.58,
        )
        last = a
    snares = np.array([e["time"] for e in song["events"] if e["lane"] == "snare"])
    # Prefer hook entrances and use the singer's local peaks if the chart lacks hooks.
    chosen = [
        i
        for i, b in enumerate(bars)
        if b["section"] == "hook" and (not i or bars[i - 1]["section"] != "hook")
    ]
    if not chosen:
        for i, b in enumerate(bars):
            j = round(b["start"] * 100)
            if env[j : round(b["end"] * 100)].max(initial=0) > ref and (
                not chosen or i - chosen[-1] >= 24
            ):
                chosen.append(i)
    previous = -20
    visits = 0
    for i in chosen:
        t = bars[i]["start"]
        if t - previous < 10:
            continue
        previous = t
        beat = (bars[i]["end"] - t) / 4
        stop = bars[min(i + 7, len(bars) - 1)]["end"]
        k = visits
        visits += 1
        if k % 3 != 2:
            a = round(100 * t)
            loc = env[a : a + round(130 * beat)]
            if loc.max(initial=0) > 0.45 * ref:
                pos = max(0, t + float(loc.argmax()) * 0.01 - 0.081)
                if pos + 0.18 < end:
                    put(
                        "bloom",
                        t - min(1.25, beat * 2.6),
                        t - 0.035,
                        -8,
                        "Anticipate the entrance with its own vowel.",
                        source_at=round(pos, 5),
                        take=0.18,
                    )
        put(
            "motion",
            max(0, t - 3.8 * beat),
            t,
            -4,
            "Narrow the approach.",
            source="sides",
        )
        if k == 0:
            put(
                "motion",
                max(0, t - 0.04),
                min(t + beat * 7.9, stop),
                -12,
                "Leave bass in front on first entry.",
                source="kick",
            )
        if k % 3 == 1 and stop - t > 1.7:
            put(
                "glass",
                t,
                t + min(3.9, beat * 7),
                -11,
                "Stretch the opening colour into a changing layer.",
                source_at=round(t + 0.073, 5),
                take=0.206,
            )
        if k or len(chosen) == 1:
            sn = snares[(snares >= t) & (snares < stop)]
            if len(sn):
                put("room", t, stop, -9, "Let the backbeat open up.")
                if sn[0] + 0.19 < end:
                    put(
                        "brush",
                        t - beat * 1.43,
                        t - 0.027,
                        -8,
                        "Answer with a pitched snare pickup.",
                        source_at=round(float(sn[0]), 5),
                        take=0.18,
                    )
            if any(
                e["lane"] == "sub" and t <= e["time"] < stop for e in song["events"]
            ):
                put("grit", t, stop, -10, "Carry the bass rhythm into small speakers.")
        j = round(100 * t)
        active = env[j : round(100 * min(stop, t + beat * 8))]
        if active.max(initial=0) > 0.5 * ref:
            at = max(t, t + 0.01 * active.argmax() - beat * 0.73)
            put(
                "double",
                at,
                min(at + beat * 3.9, stop),
                -14,
                "Singular word accent. Keep the answering line single.",
            )
    return events


def plan(brief, session, printed, out, kit, protect_vocal=False):
    if out.exists():
        raise FileExistsError("Use a new layer score")
    doc, song, stamp = parent(brief, session, printed, kit)
    events, withheld = reserve(
        draft(doc, song, read(session / "lead.wav")), song["events"]
    )
    score = {
        "schema": SCHEMA,
        "inputs": stamp,
        "duck_db": PROTECTED if protect_vocal else DUCK,
        "trim_db": dict.fromkeys(BUSES, 0),
        "events": events,
        "withheld": withheld,
    }
    validate(score, stamp, doc["frames"])
    out.parent.mkdir(parents=True, exist_ok=True)
    save(out, score)
    return {
        "cues": Counter(e["bus"] for e in score["events"]),
        "withheld": len(withheld),
        "status": "draft",
    }


def rebuild(brief, session, printed, kit, fx_score, bank, previous, doc, song, stamp):
    prior = previous or session / "edit.flac"
    if stamp["effects"] != (digest(fx_score) if fx_score else None) or stamp[
        "previous"
    ] != digest(prior):
        raise ValueError("Use the parent FX score and pre-composition master")
    lead, common, old, shape, ride, check = performance.base(
        brief, session, doc, fx_score, bank, prior
    )
    del old
    events = song["events"]
    assets = samples(kit, song["kit"]["names"])
    kick, sub, drums = performance.mix_rhythm(
        *rhythm(events, assets, len(lead)), shape, doc, ride
    )
    pluck, strings = parts(events, lead)
    before = lead + common + drums + (kick + sub)[:, None] + pluck + strings
    del pluck, strings
    null = null_error(master(before), printed / "mix.flac")
    hits = [e for e in events if e["lane"] in ("snare", "clap")]
    snare = performance.mix_rhythm(*rhythm(hits, assets, len(lead)), shape, doc, ride)[
        2
    ]
    return (
        {
            "lead": lead,
            "bed": common,
            "kick": kick,
            "sub": sub,
            "drums": drums,
            "snare": snare,
        },
        before,
        {"edit": check, "parent": null},
    )


def edits(bus, events, tracks, control):
    out = np.zeros_like(tracks["bed"])
    for e in events:
        if e["bus"] != bus:
            continue
        src = e["source"]
        a, b = n(e["start"]), n(e["end"])
        fade = window(b - a, 0.042, 0.058)
        name = (
            "bed"
            if src in ("sides", "image", "air", "body")
            else ("drums" if src == "top" else src)
        )
        x = tracks[name][a:b]
        if src == "image":
            # Catch only unusually side-heavy passages. Follow the centre without changing it.
            mid = (x + tracks["lead"][a:b]).mean(1)
            side = x[:, 0] - x.mean(1)
            step = 441

            def energy(data, step=step):
                e = np.pad(data, (0, (-len(data)) % step)).reshape(-1, step)
                return np.maximum(
                    1e-6, ndimage.uniform_filter1d(np.mean(e**2, axis=1), 27)
                )

            ratio_db = 10 * np.log10(energy(side) / energy(mid))
            change = ndimage.gaussian_filter1d(np.clip((ratio_db + 8) / 7, 0, 1), 12)
            fade *= np.interp(
                np.arange(len(mid)), np.arange(len(change)) * step, change
            )
            x = np.column_stack([side, -side])
        if src == "sides":
            x = x - x.mean(1)[:, None]
        if src in ("top", "air", "body") or bus == "focus":
            # Zero-phase analysis keeps the subtraction aligned to the dry path.
            hz, mode = (
                ([1340, 4370], "bandpass") if bus == "focus" else (4750, "highpass")
            )
            if src == "air":
                hz, mode = 4950, "highpass"
                fade *= 1 - 0.35 * control[a:b]
            if src == "body":
                hz, mode = [185, 410], "bandpass"
            x = signal.sosfiltfilt(
                signal.butter(2, hz, btype=mode, fs=SR, output="sos").astype(F),
                x,
                axis=0,
            )
        if bus == "focus":
            fade *= control[a:b]
        if x.ndim == 1:
            x = x[:, None]
        out[a:b] += x * (fade * (amp(e["db"]) - 1))[:, None]
    return out


def buses(score, doc, tracks, muted):
    starts = [b["start"] for b in doc["bars"]]
    beats = [(b["end"] - b["start"]) / 4 for b in doc["bars"]]
    key = follow(tracks["lead"])
    for bus in BUSES:
        if bus in muted:
            continue
        events = score["events"]
        if bus in WET:
            x, silent = returns(
                bus, events, tracks, key, starts, beats, score["duck_db"][bus]
            )
        else:
            x, silent = edits(bus, events, tracks, key), []
        x *= amp(score["trim_db"][bus])
        yield bus, x, silent


def render(
    brief,
    session,
    printed,
    scorefile,
    out,
    kit,
    fx_score,
    bank,
    previous,
    mute=(),
    stems=False,
    controls=False,
    pack_stems=False,
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use an empty folder")
    if set(mute) - set(BUSES):
        raise ValueError("Unknown muted bus")
    score = load(scorefile)
    doc, song, stamp = parent(brief, session, printed, kit)
    validate(score, stamp, doc["frames"])
    tracks, before, checks = rebuild(
        brief, session, printed, kit, fx_score, bank, previous, doc, song, stamp
    )
    out.mkdir(parents=True, exist_ok=True)

    def stem(name, y):
        if pack_stems:
            with BytesIO() as stream:
                sf.write(stream, y, SR, subtype="FLOAT", format="WAV")
                with ZipFile(
                    out / "tracks.zip", "a", compression=ZIP_DEFLATED, compresslevel=2
                ) as archive:
                    archive.writestr(name + ".wav", stream.getbuffer())
        if stems:
            (out / "stems").mkdir(exist_ok=True)
            sf.write(out / "stems" / (name + ".wav"), y, SR, subtype="FLOAT")

    stem("parent", before)
    space = np.zeros_like(before)
    wet = np.zeros_like(before)
    rows = {}
    for key, x, silent in buses(score, doc, tracks, mute):
        if key in WET:
            wet += x
        else:
            space += x
        stem(key, x)
        rows[key] = {"peak": round(float(np.max(abs(x))), 6), "quiet_donors": silent}
    report = audit(tracks["lead"], before, space, wet)
    del tracks
    path = printed / "mix.flac"
    levels = match(path, meter(path), master(before + space + wet), out)
    if controls:
        for name, change in [("space", space), ("returns", wet)]:
            p = out / (name + ".flac")
            signal_out = master(before + change)
            write_audio(p, signal_out)
            target = levels["before"]["lufs_i"]
            gain = target - meter(p)["lufs_i"]
            write_audio(p, signal_out * amp(gain))
            m = meter(p)
            if abs(m["lufs_i"] - target) > 0.201 or m["true_peak_dbtp"] > -1.2:
                raise ValueError("Control outside delivery bounds")
            levels[name] = dict(**m, sha256=digest(p), gain_db=round(gain, 4))
        write_audio(out / "wet.flac", wet)
    info = {
        "schema": "layer-print-1",
        "inputs": stamp,
        "score": digest(scorefile),
        "frames": len(before),
        "checks": checks,
        "muted": list(mute),
        "buses": rows,
        "levels": levels,
        "listener_status": "unrated",
        "diagnostics": report,
        "packed_format": "WAV FLOAT stereo 44100" if pack_stems else None,
        "summing": "parent + (motion + focus) + sum(remaining returns) before master and mix gain",
    }
    (out / "layers.json").write_bytes(scorefile.read_bytes())
    save(out / "receipt.json", info)
    if pack_stems:
        with ZipFile(out / "tracks.zip", "a", compression=ZIP_DEFLATED) as archive:
            for filename in ("layers.json", "receipt.json"):
                archive.write(out / filename, filename)
            archive.writestr(
                "README.txt",
                "Import all WAV files as stereo at 44.1 kHz, aligned at sample zero. Keep all faders at unity and lower the monitor or master by 6 dB before playing. Files are 32-bit float before mastering and may exceed 0 dBFS. Start with parent, add motion and focus as signed corrections, then add each new effect once. Do not layer this session over a mastered file. The parent has the original voice, instruments and existing effects. Each file has the same duration. To reproduce the delivery use the summing order in receipt.json, the skill's master() and the mix gain from that file.\n",
            )
    return info
