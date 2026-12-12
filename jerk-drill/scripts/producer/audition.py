"""Reopen complete, matched prints. Choose anonymously or retain a named incumbent."""

import shutil
from pathlib import Path

import numpy as np
import soundfile as sf

from . import perception, performance, rethink, taste, verdict
from .bank import DEFAULT
from .ears import PINS, Ears
from .fx_score import STOCK
from .search import meter
from .source import SR, digest, load, read, save


def validate_takes(brief, session, takes, kit=DEFAULT, *, single=False):
    if len(takes) < (1 if single else 2) or len({k for k, p in takes}) != len(takes):
        raise ValueError("Use at least two named takes with unique labels")
    candidates = {}
    common = None
    for label, folder in takes:
        folder = Path(folder)
        receipt = load(folder / "receipt.json")
        score = load(folder / "composition.json")
        doc = performance.verify(brief, session, score, kit)
        audio = folder / "mix.flac"
        sha = digest(audio)
        if not (
            receipt["schema"] == "composition-print-1"
            and receipt["score"] == digest(folder / "composition.json")
            and receipt["lead"] == score["lead"]
            and receipt["levels"]["mix"]["sha256"] == sha
        ):
            raise ValueError("Composition print or audio changed since rendering")
        signature = (
            receipt["previous"],
            receipt["effects"],
            score["kit"],
            score["pitch_map"],
        )
        if common is None:
            common = signature
        if signature != common:
            raise ValueError("Keep the source, FX, kit and pitch map fixed")
        info = sf.info(audio)
        if info.frames != doc["frames"] or info.samplerate != SR or info.channels != 2:
            raise ValueError("Different clock or channel layout")
        candidates[label] = (sha, folder)
    return doc, candidates


def combine(scan, neural, levels, site=None):
    if len(neural) != 3 or len(scan["windows"]) != 3:
        raise ValueError("Missing model passes")
    rows = []
    for model, signal in zip(neural, scan["windows"]):
        if site is not None:
            regions = [
                r for r in scan["regions"] if site["bar"] <= r["bar"] < site["bar"] + 8
            ]
            voiced = [r["voice_db"] for r in regions if r["voice_db"] is not None]
            signal = {
                "voice_db": min(voiced) if voiced else None,
                "pulse": float(np.mean([r["pulse"] for r in regions])),
                "repeat": float(np.mean([r["repeat"] for r in regions])),
            }
        elif abs(signal["centre"] - model["centre"]) > 1e-5:
            raise ValueError("Different timebase")
        row = {**signal, **model}
        if not all(v is None or np.isfinite(v) for v in row.values()):
            raise ValueError("Invalid perceptual measurement")
        rows.append(row)
    return {
        **scan,
        "windows": rows,
        "lufs": levels["lufs_i"],
        "peak": levels["true_peak_dbtp"],
    }


def explain(item, reference):
    notes = []
    if item["repeat_risks"]:
        r = item["repeat_risks"][0]
        notes.append(
            {
                "second": r["second"],
                "evidence": r["similarity"],
                "reason": "Recurring low and upper contour across twelve bars. Test a rhythmic change without doubling the melody.",
            }
        )
    paired = [
        (x, y)
        for x, y in zip(item["regions"], reference["regions"])
        if x["voice_db"] is not None and y["voice_db"] is not None
    ]
    if paired:
        x, y = min(paired, key=lambda pair: pair[0]["voice_db"] - pair[1]["voice_db"])
        loss = x["voice_db"] - y["voice_db"]
        if loss < -0.8:
            notes.append(
                {
                    "second": x["time"],
                    "evidence": round(loss, 2),
                    "reason": "Estimated voice contrast fell in dB. Check syllables against backing attacks.",
                }
            )
    x = min(item["windows"], key=lambda r: r["Musicality"])
    notes.append(
        {
            "second": round(max(0, x["centre"] - 15), 2),
            "evidence": x["Musicality"],
            "reason": "Lowest sampled musicality estimate. Compare the continuation and cadence over the full 30 seconds.",
        }
    )
    return notes


def assess(items, anchor, aim="balanced", local=False):
    vote = verdict.decide(items, anchor, aim, local)
    vote["observations"] = {k: explain(v, items[anchor]) for k, v in items.items()}
    vote["anchor"] = anchor
    # Show the strongest case on either side, even when no change was accepted.
    vote["sensitivity"] = {}
    for name in verdict.WEIGHTS:
        check = verdict.decide(items, anchor, name, local)
        vote["sensitivity"][name] = {
            k: check[k] for k in ("status", "selection", "front_runner")
        }
    vote["challenges"] = []
    for row in vote["comparisons"]:
        if anchor not in (row["left"], row["right"]):
            continue
        sign = 1 if row["right"] == anchor else -1
        alternative = row["left"] if sign == 1 else row["right"]
        order = sorted(row["passages"], key=lambda r: sign * r["net"])

        def describe(passage, alternative=alternative, sign=sign):
            t = passage["time"]

            def sample(k):
                return next(w for w in items[k]["windows"] if w["centre"] == t)

            x, y = sample(alternative), sample(anchor)
            return {
                "centre": round(t, 3),
                "start": round(t - 15, 3),
                "margin": sign * passage["net"],
                "change": {
                    k: None if x[k] is None or y[k] is None else round(x[k] - y[k], 4)
                    for k in (
                        "CE",
                        "PQ",
                        "Musicality",
                        "Naturalness",
                        "Coherence",
                        "Memorability",
                        "voice_db",
                        "repeat",
                        "pulse",
                    )
                },
            }

        excerpts = [describe(p) for p in order]
        strongest, weakest = excerpts[-1], excerpts[0]
        # Identify what is sacrificed by following the most favorable evidence.
        watch = []
        for metric, limit, message in [
            ("voice_db", -0.8, "Listen for words obscured by a new hit"),
            ("CE", -0.06, "Check whether the phrase invites another listen"),
            (
                "Naturalness",
                -0.08,
                "Check the vocal pickup and the timing of the backing",
            ),
            ("Coherence", -0.08, "Check whether the transition sounds connected"),
            ("Memorability", -0.08, "Check whether the hook remains recognizable"),
            ("Musicality", -0.08, "Check the cadence and rhythmic answer"),
            ("PQ", -0.08, "Inspect the sound for roughness and artifacts"),
        ]:
            worst = min(
                (p for p in excerpts if p["change"][metric] is not None),
                key=lambda w: w["change"][metric],
                default=None,
            )
            if worst and worst["change"][metric] < limit:
                watch.append(
                    {
                        "start": worst["start"],
                        "metric": metric,
                        "change": worst["change"][metric],
                        "check": message,
                    }
                )
        vote["challenges"].append(
            {
                "alternative": alternative,
                "margin": sign * row["margin"],
                "best": strongest,
                "weakest": weakest,
                "watch": watch,
                "reservations": row["reservations"],
            }
        )
    return vote


def times(doc, site=None):
    if site is None:
        return perception.centres(doc)
    a = site["bar"]
    mid = (doc["bars"][a]["start"] + doc["bars"][a + 7]["end"]) / 2
    duration = doc["frames"] / SR
    if duration < 33:
        raise ValueError("Three shifted windows need at least 33 seconds")
    mid = float(np.clip(mid, 16.5, duration - 16.5))
    return [mid, mid - 1.5, mid + 1.5]


def review(result, by_hash):
    """Make the tradeoffs readable after all judgements are frozen."""
    lines = [
        "# Automated listening notes",
        "",
        f"Decision **{result['status']}** · Current selection **{by_hash[result['selection']]}**",
        "",
        "Audio model estimates and signal checks. Human responses collected here — 0.",
        "",
    ]
    if not result["comparisons"] and result["status"] == "identical":
        return "\n".join(lines + ["All prints have the same audio file digest.", ""])
    if result["reasons"]:
        lines += [". ".join(result["reasons"]) + ".", ""]
    for sha, flags in result["vetoes"].items():
        if flags:
            lines.extend([f"Excluded {by_hash[sha]} — " + ". ".join(flags) + ".", ""])
    for c in result["challenges"]:
        name = by_hash[c["alternative"]]
        lines.extend(
            [
                f"## {name} against {by_hash[result['anchor']]}",
                "",
                "Positive values favor the alternative. Margins are unitless.",
                "",
                f"Average margin {c['margin']:+.3f}. Strongest relative passage at {c['best']['start']:.2f} s ({c['best']['margin']:+.3f}). Weakest at {c['weakest']['start']:.2f} s ({c['weakest']['margin']:+.3f}).",
                "",
            ]
        )
        if c["reservations"]:
            lines.extend([". ".join(c["reservations"]) + ".", ""])
        lines.extend(
            f"- {w['start']:.2f} s · {w['check']}. Estimated {w['metric']} change {w['change']:+.3f}."
            for w in c["watch"]
        )
        lines.append("")
    lines += ["## Priority check", ""]
    for aim, s in result["sensitivity"].items():
        lines.append(f"- {aim.title()} · {s['status']} · {by_hash[s['selection']]}")
    lines.extend(["", "## Points to review in the selection", ""])
    for item in result["observations"][result["selection"]]:
        lines.append(f"- {item['second']:.2f} s · {item['reason']}")
    return "\n".join(lines) + "\n"


def decide_files(
    brief, session, takes, retain, out, judge, aim="balanced", kit=DEFAULT, site=None
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use an empty listening directory")
    doc, files = validate_takes(brief, session, takes, kit)
    if retain not in files:
        raise ValueError("Name the current take")
    lead = read(session / "lead.wav", True)
    by_hash = {v: k for k, (v, p) in sorted(files.items())}
    by_hash[files[retain][0]] = retain
    anchor = files[retain][0]
    if len(by_hash) == 1:
        result = {
            "status": "identical",
            "selection": anchor,
            "front_runner": anchor,
            "comparisons": [],
            "listener_votes": 0,
        }
        items = {}
    else:
        items = {}
        for sha in sorted(by_hash):
            path = files[by_hash[sha]][1] / "mix.flac"
            x = read(path)
            scan = perception.scan(doc, x, lead)
            neural = []
            for t in times(doc, site):
                j = round((t - 15) * SR)
                neural.append(dict(centre=t, **judge.hear(x[j : j + 30 * SR], SR)))
            items[sha] = combine(dict(sha256=sha, **scan), neural, meter(path), site)
        result = assess(items, anchor, aim, site is not None)
    out.mkdir(parents=True, exist_ok=True)
    save(out / "evidence.json", items)
    save(out / "decision.json", result)
    (out / "review.md").write_text(review(result, by_hash), encoding="utf-8")
    if items:
        taste.attach(
            out,
            items,
            result,
            {sha: files[k][1] / "mix.flac" for sha, k in by_hash.items()},
            by_hash,
        )
    labels = {name: key for name, (key, p) in files.items()}
    save(
        out / "identity.json",
        {
            "weights": digest(PINS),
            "labels": labels,
            "retained": retain,
            "selected": by_hash[result["selection"]],
        },
    )
    return {
        "status": result["status"],
        "selected": by_hash[result["selection"]],
        "candidate": by_hash[result["front_runner"]],
        "listener_votes": 0,
    }


def run(
    brief,
    session,
    takes,
    retain,
    models,
    out,
    aim="balanced",
    kit=DEFAULT,
    revise=False,
    fx_score=None,
    bank=STOCK,
    previous=None,
    threads=1,
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use an empty run directory")
    doc, files = validate_takes(brief, session, takes, kit)
    judge = Ears(models, threads=threads)
    first = decide_files(brief, session, takes, retain, out / "first", judge, aim, kit)
    name = first["selected"]
    sha, parent = files[name]
    report = {"first": first, "revision": None, "selected": name}
    if revise and first["status"] != "identical":
        evidence = load(out / "first/evidence.json")[sha]
        receipt = load(parent / "receipt.json")
        if (digest(fx_score) if fx_score else None) != receipt["effects"] or digest(
            previous or session / "edit.flac"
        ) != receipt["previous"]:
            raise ValueError(
                "Restore exactly the FX plan and input print used in the comparison"
            )
        site = rethink.propose(
            doc, load(parent / "composition.json"), evidence, out / "drafts"
        )
        if site is not None:
            local = [("unchanged", parent)]
            for action in ("push", "withdraw"):
                path = out / "drafts" / action
                performance.render(
                    brief,
                    session,
                    path.with_suffix(".json"),
                    path,
                    fx_score,
                    bank,
                    previous,
                    kit,
                )
                local.append((action, path))
            final = decide_files(
                brief,
                session,
                local,
                "unchanged",
                out / "second",
                judge,
                aim,
                kit,
                site,
            )
            report.update(revision=final, focus=site)
            if final["selected"] != "unchanged":
                parent = dict(local)[final["selected"]]
                report["selected"] = name + " / " + final["selected"]
        else:
            report["revision"] = "No eligible repeating eight-bar phrase"
    for f in ("composition.json", "receipt.json", "mix.flac"):
        shutil.copyfile(parent / f, out / f)
    if (
        digest(out / "mix.flac")
        != load(out / "receipt.json")["levels"]["mix"]["sha256"]
    ):
        raise ValueError("Final audio verification failed")
    save(out / "summary.json", report)
    return report
