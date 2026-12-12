"""Arrange sends and backing rides against each recording's local clock and lead activity."""

from collections import Counter

import numpy as np
import soundfile as sf
from scipy import ndimage

from .foley import ASSETS, ROLES
from .source import SR, digest, load, read, save

STOCK = ASSETS / "stock"
KINDS = ("throw", "reverse", "rake", "chime", "air", "phrase", "pull")
SAMPLE = {"rake": "tick", "air": "air", "chime": "ring"}
HOP = 441


def paths(session, version):
    if version not in ("first", "edit", "control", "other", "prior", "custom"):
        raise ValueError("Unknown performance")
    return {
        name: session
        / ((version + "-" if name in ("kick", "sub", "drums") else "") + name + ".wav")
        for name in ("lead", "music", "motif", "sends", "kick", "sub", "drums")
    }


def fingerprint(brief, session, version, bank):
    doc = load(brief)
    if doc.get("task") != "original-only" or doc.get("schema") != 1:
        raise ValueError("Expected an original-only brief")
    receipt = load(session / "receipt.json")
    if digest(brief) != receipt["brief_sha256"]:
        raise ValueError("Session and brief differ")
    files = paths(session, version)
    for name, p in files.items():
        if not p.exists():
            raise ValueError(
                "Create a full --print-stems session first. Missing " + str(p)
            )
        i = sf.info(p)
        if (
            i.samplerate != SR
            or i.frames != doc["frames"]
            or i.channels != (1 if name in ("kick", "sub") else 2)
        ):
            raise ValueError("Mismatched stem " + name)
    master = session / (version + ".flac")
    master_hash = digest(master)
    if master_hash != receipt["routes"][version]["master"]["sha256"]:
        raise ValueError("Baseline master changed")
    return {
        "brief": digest(brief),
        "master": master_hash,
        "stems": {k: digest(p) for k, p in files.items()},
        "bank": digest(bank / "bank.json"),
    }


def read_bank(folder):
    assets = load(folder / "bank.json")
    if assets["schema"] != 1:
        raise ValueError("Unsupported sound bank")
    by_role = {k: [] for k in ROLES}
    data = {}
    for a in assets["sounds"]:
        path = folder / a["file_name"]
        if (
            not path.resolve().is_relative_to(folder.resolve())
            or a["id"] in data
            or digest(path) != a["sha256"]
        ):
            raise ValueError("Check sound bank contents")
        data[a["id"]] = read(path, True)
        by_role[a["role"]].append(a["id"])
    return by_role, data, assets


def envelope(lead):
    x = lead.mean(axis=1)
    e = np.sqrt(np.mean(x[: len(x) // HOP * HOP].reshape(-1, HOP) ** 2, axis=1))
    if not len(e) or e.max() <= 0.003:
        raise ValueError("No usable lead activity")
    base = float(np.clip(np.quantile(e[e > 0.003], 0.83), 0.025, 0.20))
    return e, base


def openings(e, base):
    z = ndimage.maximum_filter1d(e, size=6)
    edges = np.diff(np.r_[0, (z < base * 0.19).astype(int), 0])
    ans = []
    for i, j in zip(np.where(edges == 1)[0], np.where(edges == -1)[0]):
        if j - i < 21 or i < 30 or e[i - 25 : i].max() < 0.44 * base:
            continue
        k = i - 25 + int(np.argmax(ndimage.uniform_filter1d(e[i - 25 : i], 7)))
        ans.append((i * 0.01, j * 0.01, (k + 1) * 0.01))
    return ans


def arrange(doc, voice, roles, seed=401):
    bars = doc["bars"]
    end = doc["frames"] / SR
    if len(bars) < 2 or any(
        not 0 <= b["start"] < b["end"] <= end + 0.001 for b in bars
    ):
        raise ValueError("Check source bars")
    starts = np.array([b["start"] for b in bars])
    if not np.all(np.diff(starts) > 0):
        raise ValueError("Unordered bar starts")
    env, base = envelope(voice)
    gaps = openings(env, base)
    rng = np.random.default_rng(seed)
    events = []
    abstentions = []

    def index(t):
        return max(0, int(np.searchsorted(starts, t, side="right")) - 1)

    def beat(i):
        return (bars[i]["end"] - bars[i]["start"]) / 4

    def put(kind, at, seconds, level, pan, reason, **kwargs):
        if at < 0 or seconds < 0.05 or seconds > 4 or at + seconds > end - 0.01:
            abstentions.append(
                {"reason": "outside performance", "kind": kind, "at": round(at, 4)}
            )
            return
        idx = index(at)
        if kind in SAMPLE:
            ids = roles[SAMPLE[kind]]
            if not ids:
                abstentions.append(
                    {"reason": "missing sample role", "kind": kind, "at": round(at, 4)}
                )
                return
            n = sum(v["kind"] == kind for v in events)
            kwargs["asset"] = ids[(seed + n) % len(ids)]
        events.append(
            dict(
                kind=kind,
                at=round(float(at), 6),
                seconds=round(float(seconds), 6),
                beat_s=round(float(beat(idx)), 6),
                bar=idx,
                db=level,
                pan=pan,
                reason=reason,
                seed=int(rng.integers(1, 2**31)),
                **kwargs,
            )
        )

    # Protect the very first pickup. Change the arrangement on a later return.
    hooks = [
        i
        for i, b in enumerate(bars)
        if i > 0 and b["section"] == "hook" and bars[i - 1]["section"] != "hook"
    ]
    for j, i in enumerate(hooks):
        t = bars[i]["start"]
        u = beat(i - 1)
        direction = (-1) ** j
        main = i == doc["hook"]
        span = u * (1.5 if main else (0.75 if j % 2 == 0 else 1.0))
        put(
            "pull",
            t - span,
            span,
            -14 if main else -8,
            0,
            "Thin the backing before the downbeat",
            arrival=t,
        )
        q = int(t * 100)
        reach = env[q : q + round(135 * u)]
        if (main or j % 2 == 0) and len(reach) and reach.max() > base * 0.45:
            k = q + int(np.argmax(ndimage.uniform_filter1d(reach, 8)))
            put(
                "reverse",
                t - u * 1.9,
                u * 1.9 - 0.018,
                -12,
                0.34 * direction,
                "Let the incoming vowel rise into the pickup",
                source_s=round(k / 100, 4),
            )
        else:
            put(
                "air",
                t - u * 1.5,
                u * 1.5 - 0.026,
                -15,
                -0.38 * direction,
                "Breathe into the return without doubling a word",
            )
        if main or j % 3 == 1:
            put(
                "rake",
                t - u * 1.02,
                0.92 * u,
                -10,
                -0.35 * direction,
                "Displaced reply before the missing beat",
                variant=j % 2,
            )
    # Stagger phrase replies. Prefer a long opening near the end of a four-bar phrase.
    choices = []
    for a, b, src in gaps:
        idx = index(a)
        bar = bars[idx]
        u = beat(idx)
        if bar["section"] in ("intro", "tail") or a < 1 or b - a < 0.58 * u:
            continue
        tick = u / 4
        start = bar["start"] + np.ceil((a - bar["start"]) / tick) * tick
        if b - start < 0.165 or any(
            v["at"] - 1.3 * u < start < v["at"] + v["seconds"] + 1.5 * u for v in events
        ):
            continue
        weight = (
            min(2.5, (b - start) / u)
            + (0.65 if bar["phrase"] % 4 == 3 else 0)
            + (0.25 if bar["section"] == "hook" else 0)
        )
        choices.append((weight, start, b, src, idx))
    picks = []
    for choice in sorted(choices, reverse=True):
        if any(abs(choice[-1] - c[-1]) < 4 for c in picks):
            continue
        picks.append(choice)
    for j, (weight, t, b, src, i) in enumerate(sorted(picks, key=lambda v: v[1])):
        u = beat(i)
        length = b - t
        sign = (-1) ** j
        if (
            j % 3 == 1
            and length >= u * 0.90
            and bars[i]["root"] is not None
            and roles["ring"]
        ):
            key = 60 + int(bars[i]["root"])
            put(
                "chime",
                t,
                min(1.88 * u, length + 0.06),
                -13,
                sign * 0.42,
                "Answer on the estimated harmony",
                key=key,
                interval=7 if j % 2 else int(bars[i]["third"]),
            )
        elif length < 0.75 * u and roles["tick"]:
            put(
                "rake",
                t,
                min(1.05 * u, length + 0.04),
                -13,
                sign * 0.34,
                "Punctuate a short breath",
                variant=j % 2,
            )
        else:
            put(
                "throw",
                t,
                min(length + 0.14, 2.05 * u),
                -11 if bars[i]["section"] == "hook" else -13,
                sign * 0.46,
                "Return only the last voiced slice",
                source_s=round(src, 5),
                variant=j % 2,
            )
    events.sort(key=lambda e: e["at"])
    for i, e in enumerate(events):
        e["id"] = f"cue-{i + 1:03d}"
    return {
        "events": events,
        "abstentions": abstentions,
        "analysis": {
            "voice_rms": round(base, 6),
            "openings": len(gaps),
            "hook_bars": hooks,
            "clock_flags": doc["clock"]["flags"],
        },
    }


def plan(brief, session, out, bank=STOCK, version="edit", seed=401):
    if out.exists():
        raise FileExistsError("Choose a new score path")
    inputs = fingerprint(brief, session, version, bank)
    roles, _, meta = read_bank(bank)
    arrangement = arrange(load(brief), read(session / "lead.wav"), roles, seed)
    if not arrangement["events"]:
        raise ValueError("No suitable phrases. Review the clock and lead.")
    score = dict(
        schema="drill-fx-1",
        inputs=inputs,
        version=version,
        seed=seed,
        intent="Keep the pickup, vary the return, let the lead finish each word.",
        guard_db=14.0,
        old_send_db=-3.0,
        **arrangement,
    )
    save(out, score)
    return {
        "events": dict(Counter(v["kind"] for v in score["events"])),
        "analysis": score["analysis"],
        "origin": meta["origin"]["model"],
    }


def swap(scorefile, original, replacement, out):
    """Rebind by index within role. Leave every performance and mix decision fixed."""
    if out.exists():
        raise FileExistsError("Choose a new score path")
    score = load(scorefile)
    if score["inputs"]["bank"] != digest(original / "bank.json"):
        raise ValueError("The original bank and the cue score differ")
    source = read_bank(original)[0]
    target = read_bank(replacement)[0]
    mapping = {}
    for e in score["events"]:
        role = SAMPLE.get(e["kind"])
        if not role:
            continue
        if not target[role]:
            raise ValueError("No replacement sound for " + role)
        old = e["asset"]
        new = target[role][source[role].index(old) % len(target[role])]
        mapping[old] = new
        e["asset"] = new
    score["replaced_bank"] = {
        "source": score["inputs"]["bank"],
        "score": digest(scorefile),
        "mapping": mapping,
    }
    score["inputs"]["bank"] = digest(replacement / "bank.json")
    save(out, score)
    return mapping
