"""An adversarial second listening pass. Never promote a print on a learned utility alone."""

import json
from collections import Counter
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.fft import irfft, rfft

from . import musicality as cues
from .source import digest, load, save

MODEL = Path(__file__).resolve().parents[2] / "bench/taste/results/pair_model.json"
SHIFTS = (-1.5, 0, 1.5)
QUESTIONS = {
    "rhythm": "Check the chart. Undo one changed kick attack while keeping the bass fixed. Does the next sung line still land?",
    "pitch": "Keep the drums. Mute just the melodic reply. Does its last note help the vocal cadence?",
    "texture": "Keep the score. Bypass the last timbre change at matched level. Are the consonants still distinct?",
    "voice": "Leave the singer fixed. Return the accompaniment under the pickup to its previous level. Check the words.",
    "copy": "Restore the complete phrase. Check whether the singer or tail was accidentally repeated.",
    "filter": "Keep the same notes. Compare the tonal balance and consonants with the filter bypassed.",
    "same": "Move the comparison to a passage containing the edit.",
}


def repetition(y):
    # Normalized autocorrelation at possible whole-waveform copy lengths.
    lags = np.arange(round(0.25 * cues.RATE), round(2.3 * cues.RATE) + 1)
    ac = irfft(abs(rfft(y.astype(float), len(y) * 2)) ** 2)
    energy = np.r_[0.0, np.cumsum(y.astype(float) ** 2)]
    den = np.sqrt(energy[len(y) - lags] * np.maximum(energy[-1] - energy[lags], 0))
    match = ac[lags] / np.maximum(den, 1e-8)
    peak = np.argmax(match)
    return float(match[peak]), float(lags[peak] / cues.RATE)


def response(a, b):
    # Detect a shared performance passing through a nearly stationary linear filter.
    def stft(x):
        return rfft(
            np.lib.stride_tricks.sliding_window_view(x, 1024)[::512] * np.hanning(1024)
        )[:, 10:447]

    x, y = stft(a), stft(b)
    xx, yy = [(abs(z) ** 2).mean(0) for z in (x, y)]
    coh = abs((x.conj() * y).mean(0)) ** 2 / np.maximum(xx * yy, 1e-14)
    usable = (xx > xx.max() * 1e-8) & (yy > yy.max() * 1e-8)
    if usable.sum() < 50:
        return 0.0, 0.0
    diff = 10 * np.log10(xx[usable] / yy[usable])
    return float(np.median(coh[usable])), float(np.ptp(np.percentile(diff, [5, 95])))


def sample(x, sr):
    z = cues.mono5(x, sr)
    return (z, np.array(list(cues.describe(x, sr).values())), *repetition(z))


def contrasts(model, a, b):
    x, dx, peak, lag = a
    y, dy, other, delay = b
    coherence, span = response(x, y)
    beta = np.array([model[t]["beta"] for t in ("musicality", "fidelity")])
    signed = (dx - dy) * beta
    music, sound = signed.sum(1)
    m = signed[0]
    flags = []
    if np.mean((x - y) ** 2) < 1e-8:
        flags.append("same")
    if max(peak, other) >= 0.96:
        flags.append("copy")
    if coherence >= 0.98 and span >= 8:
        flags.append("filter")
    return {
        "music": round(float(music), 7),
        "sound": round(float(sound), 7),
        "parts": {
            k: round(float(s.sum()), 7)
            for k, s in zip(
                ("rhythm", "pitch", "texture"),
                np.split(m, [len(cues.RHYTHM), len(cues.RHYTHM + cues.PITCH)]),
            )
        },
        "cue": cues.FIELDS[int(np.argmax(abs(m)))],
        "coherence": round(coherence, 5),
        "span_db": round(span, 3),
        "repeat": round(max(peak, other), 5),
        "lag": round(lag if peak >= other else delay, 5),
        "flags": flags,
    }


def energy_track(path):
    """Per-channel energy, no cancellation in the mono sum."""
    power = []
    with sf.SoundFile(path) as inp:
        hop = inp.samplerate // 10
        if hop * 10 != inp.samplerate:
            raise ValueError("Need 100 ms framing")
        for audio in inp.blocks(blocksize=200 * hop, dtype="float32", always_2d=True):
            n = len(audio) // hop
            if n:
                power.extend(
                    (audio[: n * hop].reshape(n, -1).astype(float) ** 2).mean(1)
                )
    return np.asarray(power)


def gaps(power):
    if not len(power) or not np.isfinite(power).all() or np.max(power) < 1e-12:
        raise ValueError("Expected active audio")
    ref = np.percentile(power, 85)
    quiet = power < ref * 0.001
    edges = np.flatnonzero(np.diff(np.r_[0, quiet, 0])).reshape(-1, 2)
    return [
        [int(a) / 10, int(b) / 10]
        for a, b in edges
        if b - a >= 20 and a > 20 and b < len(power) - 20
    ]


def read_windows(path, centres):
    data = []
    with sf.SoundFile(path) as inp:
        sr = inp.samplerate
        for at in centres:
            start = round((at - 4) * sr)
            if start < 0 or start + sr * 8 > len(inp):
                raise ValueError("Need four seconds on each side")
            inp.seek(start)
            x = inp.read(sr * 8, dtype="float32", always_2d=True)
            group = []
            for shift in SHIFTS:
                lo = round((shift + 1.5) * sr)
                cut = x[lo : lo + 5 * sr]
                if np.max(np.abs(cut.mean(1))) < 1e-7 or cut.mean(1).std() < 1e-7:
                    group.append(None)
                else:
                    group.append(sample(cut, sr))
            data.append(group)
    return data


def opposed(x, y):
    return bool(x * y < 0)


def compare(model, alt, base, new, old):
    passages = []
    for i, (x, y) in enumerate(zip(alt, base)):
        a, b = new["windows"][i], old["windows"][i]
        if abs(a["centre"] - b["centre"]) > 1e-6:
            raise ValueError("Different clocks")
        gap = (
            None
            if None in [a["voice_db"], b["voice_db"]]
            else round(a["voice_db"] - b["voice_db"], 3)
        )
        if any(v is None for v in x + y):
            passages.append(
                {
                    "centre": a["centre"],
                    "flags": ["silent"],
                    "question": "Move to an audible part of the phrase.",
                    "voice_db": gap,
                }
            )
            continue
        views = [contrasts(model, l, r) for l, r in zip(x, y)]
        m = np.array([v["music"] for v in views])
        f = np.array([v["sound"] for v in views])
        flags = sorted({s for v in views for s in v["flags"]})
        # Treat an equal excerpt as a missing comparison. Do not average a shortcut into a verdict.
        parts = {
            k: round(float(np.mean([v["parts"][k] for v in views])), 7)
            for k in views[0]["parts"]
        }
        focus = max(parts, key=lambda k: abs(parts[k]))
        if gap is not None and gap < -0.8:
            focus = "voice"
        if flags:
            focus = flags[0]
        passages.append(
            {
                "centre": round(a["centre"], 4),
                "flags": flags,
                "view": views,
                "voice_db": gap,
                "sign_change": bool(m.min() < 0 < m.max()),
                "disagree": opposed(m.mean(), f.mean()),
                "parts": parts,
                "focus": focus,
                "question": QUESTIONS[focus],
                "music": round(float(m.mean()), 7),
                "sound": round(float(f.mean()), 7),
            }
        )
    valid = [p for p in passages if not p["flags"]]
    review = (
        [p for p in passages if p["flags"] and p["flags"] != ["same"]]
        or valid
        or passages
    )
    spot = max(
        review,
        key=lambda p: (
            p.get("disagree", False),
            p.get("sign_change", False),
            abs(p.get("music", 0) - p.get("sound", 0)),
        ),
    )
    usable = len(valid) == len(passages)
    by_shift = (
        [
            round(float(np.mean([p["view"][i]["music"] for p in valid])), 7)
            for i in range(len(SHIFTS))
        ]
        if usable
        else []
    )

    def avg(k):
        return round(float(np.mean([p[k] for p in valid])), 7) if usable else None

    return {
        "passages": passages,
        "usable": usable,
        "shift_margins": by_shift,
        "shift_flip": bool(by_shift and min(by_shift) < 0 < max(by_shift)),
        "music": avg("music"),
        "sound": avg("sound"),
        "focus": spot["centre"],
        "question": spot["question"],
    }


def single_kick(path, base):
    # Use actual print provenance before naming the instrument. Model contributions cannot supply it.
    charts = []
    for f in (path, base):
        p = f.with_name("composition.json")
        r = f.with_name("receipt.json")
        if not p.is_file() or not r.is_file():
            return None
        receipt = load(r)
        if receipt["score"] != digest(p) or receipt["levels"]["mix"][
            "sha256"
        ] != digest(f):
            return None
        charts.append(Counter(json.dumps(e, sort_keys=True) for e in load(p)["events"]))
    delta = (charts[0] - charts[1]) + (charts[1] - charts[0])
    if sum(delta.values()) != 1:
        return None
    e = json.loads(next(iter(delta)))
    if e["lane"] == "kick":
        return e["time"]
    return None


def analyze(items, decision, files):
    model = load(MODEL)
    if tuple(model["fields"]) != cues.FIELDS:
        raise ValueError("Wrong cue model")
    chosen = decision["selection"]
    if chosen not in items:
        raise ValueError("Missing selected print")
    eligible = [
        k
        for k in decision["order"]
        if k != chosen
        and not decision["vetoes"][k]
        and not decision.get("arc_checks", {}).get(k, {}).get("holds")
    ]
    if len(set(eligible)) != len(eligible):
        raise ValueError("Duplicate challenger")
    centres = [r["centre"] for r in items[chosen]["windows"]]
    if len(centres) != 3:
        raise ValueError("Expected three listening windows")

    local = decision["scope"] == "one passage with shifted boundaries"
    if local:
        # The earlier pass already moved this one phrase. Do not shift its offsets a second time.
        if not np.allclose(
            np.subtract(centres, centres[0]), [0, -1.5, 1.5], atol=1e-5, rtol=0
        ):
            raise ValueError("Unexpected local shifts")
        centres = centres[:1]

    def hear(key):
        p = files[key]
        if digest(p) != items[key]["sha256"]:
            raise ValueError("Audio digest mismatch")
        return read_windows(p, centres)

    breaks = {}
    incumbent = hear(chosen)
    breaks[chosen] = gaps(energy_track(files[chosen]))
    challenges = {}
    for k in eligible:
        if abs(items[k]["lufs"] - items[chosen]["lufs"]) > 0.201:
            raise ValueError("Match loudness before comparison")
        challenges[k] = compare(model, hear(k), incumbent, items[k], items[chosen])
        if local:
            at = single_kick(files[k], files[chosen])
            note = challenges[k]
            if at is not None and abs(at - centres[0]) < 2.5 and note["usable"]:
                question = f"One kick differs at {at:.3f} s. Does the attack help the line or spoil the deliberate gap before the bass?"
                note["question"] = question
                note["passages"][0]["question"] = question
                note["kick_seconds"] = at
        breaks[k] = gaps(energy_track(files[k]))
    return {
        "model": digest(MODEL),
        "selection": chosen,
        "decision": decision["status"],
        "listener_votes": 0,
        "mode": "diagnostic",
        "gaps": breaks,
        "shifts": SHIFTS,
        "scope": decision["scope"],
        "challenges": challenges,
    }


def report(audit, names):
    s = [
        "# Challenge the current choice",
        "",
        f"Existing decision **{audit['decision']}** · {names[audit['selection']]} · {audit['scope']}",
        "",
        "The two estimates concern musicality and fidelity on short instrumental clips. Positive margins point toward the challenger. No human votes were collected here. The choice stays unchanged.",
        "",
    ]
    for key, spans in audit["gaps"].items():
        for start, end in spans:
            s.extend(
                [
                    f"**{names[key]} · {start:.1f}–{end:.1f} s.** Deep pause inside the performance. Check the last word, tail and restart against the intended break.",
                    "",
                ]
            )
    if not audit["challenges"]:
        s.append("No eligible alternative remained.")
    for key, row in audit["challenges"].items():
        s += [
            "## " + names[key],
            "",
            f"Check around **{row['focus']:.2f} s**. {row['question']}",
            "",
        ]
        if row["usable"]:
            s += [
                f"Musicality {row['music']:+.3f} · fidelity {row['sound']:+.3f}. "
                + (
                    "Moving the boundaries reverses the overall musicality ordering."
                    if row["shift_flip"]
                    else "The aggregate comparison passes the sign reversal check."
                ),
                "",
            ]
        else:
            s += [
                "Withheld the overall estimate because at least one view is silent, identical or shows a potential shortcut.",
                "",
            ]
        for p in row["passages"]:
            prefix = f"- {p['centre']:.2f} s · "
            if p["flags"]:
                s.append(
                    prefix + "Check " + ", ".join(p["flags"]) + ". " + p["question"]
                )
                continue
            s.append(
                prefix
                + f"Musicality {p['music']:+.3f}, fidelity {p['sound']:+.3f}. "
                + ("The axes disagree. " if p["disagree"] else "")
                + (
                    "The musicality ordering flips with the crop. "
                    if p["sign_change"]
                    else ""
                )
                + p["question"]
            )
        s.append("")
    return "\n".join(s) + "\n"


def write(folder, items, decision, paths, names):
    audit = analyze(items, decision, paths)
    save(folder / "taste.json", audit)
    (folder / "taste.md").write_text(report(audit, names), encoding="utf-8")
    return audit


def attach(folder, items, decision, files, names):
    # A diagnostic failure may not invalidate or replace a previously verified render.
    try:
        write(folder, items, decision, files, names)
    except ValueError as err:
        (folder / "taste.md").write_text(
            "## Listening review unavailable\n\n" + str(err) + "\n", encoding="utf-8"
        )


def replay(folder, prints):
    items = load(folder / "evidence.json")
    decision = load(folder / "decision.json")
    keys = load(folder / "identity.json")["labels"]
    if not items:
        raise ValueError("Use an audit with distinct prints")
    names = keys if "arc_checks" in decision else {v: k for k, v in keys.items()}
    files = {digest(p / "mix.flac"): p / "mix.flac" for p in prints}
    if not set(items) <= set(files) or any(k != r["sha256"] for k, r in items.items()):
        raise ValueError("Supply all audited print folders")
    return write(folder, items, decision, files, names)
