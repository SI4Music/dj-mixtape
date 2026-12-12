"""Render hook trials, preserve alternatives, then print a complete arrangement."""

import csv, itertools, hashlib, re, subprocess
import numpy as np
import soundfile as sf
from .source import save, load, digest, validate, SR, db, rms, filt
from .edit import priorities, arrange
from .score import notes, POCKETS, BASS, replies
from .bank import catalog, palettes, samples, DEFAULT
from .sound import rhythm, blend, session, contour

FEATURES = (
    "offbeat",
    "coverage",
    "vocal_overlap",
    "snare_mask",
    "low_loss",
    "motion",
    "crest_db",
    "mono_loss",
)
ROUTES = ("edit", "first", "other", "control", "prior")


def meter(path):
    text = subprocess.run(
        [
            "ffmpeg",
            "-nostats",
            "-hide_banner",
            "-i",
            str(path),
            "-af",
            "ebur128=peak=true",
            "-f",
            "null",
            "-",
        ],
        capture_output=True,
        check=True,
    ).stderr.decode()

    def get(pattern):
        val = float(re.findall(pattern, text)[-1])
        if not np.isfinite(val):
            raise ValueError("Silent or invalid print")
        return val

    return dict(
        lufs_i=get(r"I:\s+([-\d.]+) LUFS"),
        true_peak_dbtp=get(r"Peak:\s+([-\d.]+) dBFS"),
        lra_lu=get(r"LRA:\s+([\d.]+) LU"),
    )


def inspect(y, parts, events, plan, vocal, offset):
    kick, sub, metal = parts
    kick_events = [e for e in events if e["lane"] == "kick"]
    if not kick_events:
        raise ValueError("Cue contains no kick. Mark another hook")
    off = np.mean([abs(e["slot"] % 4 - 2) < 1.8 for e in kick_events])
    points = np.array(
        [round(e["time"] * SR) - offset for e in events if e["lane"] == "snare"]
    )
    if not len(points):
        raise ValueError("Cue contains no snare")
    v = contour(vocal, 0.045)
    overlap = np.clip(v[np.clip(points, 0, len(v) - 1)] / 0.113, 0, 1).mean()
    mask = filt(metal.mean(1), [1400, 5400], "bandpass")
    mask = 20 * np.log10(
        0.0001 + rms(mask * np.clip(v / 0.1, 0, 1)) / max(0.0001, rms(v))
    )
    low = kick + sub
    loss = max(0, float(db(np.hypot(rms(kick), rms(sub)) / rms(low))))
    mono = y.mean(1)
    n = len(y) // 2205
    levels = np.sqrt((low[: n * 2205].reshape(n, -1) ** 2).mean(axis=1))
    motion = np.mean(abs(np.diff(levels))) / max(0.001, levels.mean())
    stats = dict(
        offbeat=off,
        coverage=np.mean(abs(sub) > 0.03),
        vocal_overlap=overlap,
        snare_mask=mask,
        low_loss=loss,
        motion=motion,
        crest_db=db(np.max(abs(y)) / rms(y)),
        mono_loss=db(rms(y) / rms(mono)),
    )
    return {k: round(float(v), 5) for k, v in stats.items()}


def penalty(x):
    # Rehearsal priorities, not a predictor of listener opinion. Smaller is safer.
    return (
        0.50 * abs(x["offbeat"] - 0.61)
        + 0.72 * abs(x["coverage"] - 0.47)
        + 0.19 * x["vocal_overlap"]
        + 0.025 * max(0, x["snare_mask"] + 17)
        + 0.3 * x["low_loss"]
        + 0.35 * abs(x["motion"] - 0.43)
        + 0.055 * max(0, 10 - x["crest_db"])
        + 0.15 * max(0, x["mono_loss"] - 1.1)
    )


def prior(model, stats):
    if not model:
        return 0
    if model.get("status") != "validated" or model.get("features") != list(FEATURES):
        raise ValueError("Use an independently validated feedback model")
    return float(np.tanh(np.dot([stats[k] for k in FEATURES], model["weights"])))


def write_audio(p, y):
    if not np.isfinite(y).all() or np.max(abs(y)) >= 1:
        raise ValueError("Check levels before export")
    sf.write(p, y, SR, subtype="PCM_24")


def batch(
    planfile,
    stems,
    out,
    kit=DEFAULT,
    full=1,
    print_stems=False,
    model=None,
    custom=None,
):
    plan = load(planfile)
    validate(plan, stems)
    out.mkdir(parents=True, exist_ok=True)
    entries = catalog(kit)
    choices = palettes(entries, plan["brightness"])
    hits = [samples(kit, k) for k in choices]
    save(
        out / "library.json",
        dict(
            rights=(kit / "LICENSE.md").read_text(), entries=entries, palettes=choices
        ),
    )
    learned = load(model) if model else None
    motif = replies(plan)
    shared = [e for e in notes(plan, "skip", "tie") if e["lane"] == "swell"]
    buses, meta = session(stems, plan, motif + shared)
    save(out / "answer.json", dict(instrument=meta, events=motif + shared))
    bed = sum(buses.values())
    if print_stems:
        for k, bus in buses.items():
            sf.write(out / (k + ".wav"), bus, SR, subtype="FLOAT")
    start = plan["hook"]
    width = min(8, len(plan["bars"]) - start)
    left = round(SR * plan["bars"][start]["start"])
    right = round(SR * plan["bars"][start + width - 1]["end"])
    short = bed[left:right]
    voice = buses["lead"][left:right].mean(1)
    trials = []
    signatures = set()

    def render(pocket, style, k):
        chart = notes(plan, pocket, style, start, width)
        parts = rhythm(chart, hits[k], len(short), left)
        mix = blend(short, parts)
        return mix, parts, chart

    for pocket, style, k in itertools.product(
        list(POCKETS)[:-1], BASS, range(len(choices))
    ):
        mix, parts, chart = render(pocket, style, k)
        stats = inspect(mix, parts, chart, plan, voice, left)
        signature = hashlib.sha256(
            np.round(mix / rms(mix), 4).astype("<f4").tobytes()
        ).hexdigest()
        prosody = priorities(plan, chart, stats)
        score = prosody["cost"] - 0.12 * prior(learned, stats)
        trials.append(
            dict(
                pocket=pocket,
                bass=style,
                kit=k,
                penalty=round(score, 6),
                old_penalty=round(float(penalty(stats)), 6),
                **prosody,
                **stats,
                duplicate=signature in signatures,
                signature=signature,
            )
        )
        signatures.add(signature)
    with (out / "search.csv").open("w") as f:
        w = csv.DictWriter(f, fieldnames=list(trials[0]))
        w.writeheader()
        w.writerows(trials)
    unique = sorted(
        [r for r in trials if not r["duplicate"]], key=lambda r: r["penalty"]
    )
    if not unique:
        raise ValueError("No unique renders")
    first = unique[0]
    alt = next(
        (
            r
            for r in unique
            if r["pocket"] != first["pocket"]
            and r["bass"] != first["bass"]
            and r["kit"] == first["kit"]
        ),
        None,
    )
    if not alt:
        raise ValueError(
            "No distinct bass phrasing. Review harmonic roots or mark another hook"
        )
    control = dict(pocket="straight", bass="punch", kit=first["kit"])
    previous = min(unique, key=lambda r: r["old_penalty"])
    routes = dict(edit=first, first=first, other=alt, control=control, prior=previous)
    edited, changes = arrange(plan, first, alt)
    save(out / "changes.json", changes)
    if custom:
        routes["custom"] = load(custom)
    receipt = dict(
        task=plan["task"],
        brief_sha256=digest(planfile),
        trials=len(trials),
        unique=len(unique),
        cue_s=[left / SR, right / SR],
        clock_flags=plan["clock"]["flags"],
        model_sha256=digest(model) if model else None,
        listener_status="unrated",
        routes={},
    )
    for rank, (name, cfg) in enumerate(routes.items()):
        pocket, style, k = cfg["pocket"], cfg["bass"], cfg["kit"]
        events = notes(plan, pocket, style)
        if name == "edit":
            events = edited
        elif name == "custom" and "events" in cfg:
            events = cfg["events"]
        chart = [e for e in events if start <= e["bar"] < start + width]
        parts = rhythm(chart, hits[k], len(short), left)
        short_mix = blend(short, parts)
        report = dict(
            pocket=pocket,
            bass=style,
            kit=k,
            stats=inspect(short_mix, parts, chart, plan, voice, left),
        )
        write_audio(out / (name + "-hook.wav"), short_mix)
        report["hook"] = meter(out / (name + "-hook.wav"))
        if rank < full or name == "custom":
            save(
                out / (name + "-score.json"),
                dict(pocket=pocket, bass=style, kit=k, events=events),
            )
            parts = rhythm(events, hits[k], len(bed))
            if print_stems:
                for lane, bus in zip(["kick", "sub", "drums"], parts):
                    sf.write(
                        out / (name + "-" + lane + ".wav"), bus, SR, subtype="FLOAT"
                    )
            path = out / (name + ".flac")
            mix = blend(bed, parts)
            write_audio(path, mix)
            measured = meter(path)
            if measured["true_peak_dbtp"] > -1.2:
                write_audio(
                    path, mix * 10 ** ((-1.4 - measured["true_peak_dbtp"]) / 20)
                )
                measured = meter(path)
            if (
                measured["true_peak_dbtp"] > -1.0
                or sf.info(path).frames != plan["frames"]
            ):
                raise ValueError("Delivery gate failed")
            report["master"] = dict(
                **measured, sha256=digest(path), frames=sf.info(path).frames
            )
            del parts, mix
        receipt["routes"][name] = report
    save(out / "receipt.json", receipt)
    return receipt
