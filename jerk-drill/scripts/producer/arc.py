"""Reopen full masters. Separate musical intent, onset verification and evidence about preference."""

import shutil

import numpy as np
from scipy import signal

from . import audition, expectation, perception, performance, taste, trajectory, turns
from .bank import DEFAULT, samples
from .ears import PINS, Ears
from .fx_score import STOCK
from .search import meter
from .source import SR, digest, filt, load, read, save


def centre(doc, j):
    b = doc["bars"][j]
    return (b["start"] + b["end"]) / 2


def measure_kick(x, template, t, d, *, isolate=True):
    """Compare the printed transient with the same template displaced by one sixteenth."""
    # Search within a little more than one slot. Reject a shifted print even with a strong match.
    if isolate:
        template = filt(filt(template, 24, "highpass"), 180, "highpass")
    n = min(len(template), int((0.060 if isolate else 0.100) * SR))
    ref = template[:n].astype("float64")
    ref -= ref.mean()
    offset = round((t - d * 1.3) * SR)
    if offset < 0:
        return None
    y = x[offset : round((t + d * 1.3) * SR) + n].astype("float64")
    if len(y) < n:
        return None
    if isolate:
        y = filt(y, 180, "highpass").astype("float64")
    raw = signal.correlate(y, ref, mode="valid", method="fft")
    integral = np.r_[0.0, np.cumsum(y * y)]
    normal = np.sqrt(np.maximum(integral[n:] - integral[:-n], 1e-12)) * np.linalg.norm(
        ref
    )
    corr = raw / np.maximum(normal, 1e-10)
    diff = (np.arange(len(corr)) + offset) / SR - t
    # The template's sample phase is available for offline renders.
    at = int(np.argmax(corr))
    return {
        "match": round(float(corr[at]), 5),
        "error_ms": round(float(diff[at] * 1000), 3),
        "detected": bool(corr[at] >= 0.30 and abs(diff[at]) <= 0.020),
    }


def trace(doc, x, chart, points, features, template):
    bars = doc["bars"]
    activation = trajectory.predict(features)
    t = np.arange(len(features)) * 0.5 + 0.25
    grid = expectation.matrix(chart["events"], len(bars))
    # A change of timbre need not coincide with an increase of level.
    color = trajectory.standard(
        np.column_stack([features[:, 1:8] - features[:, [0]], features[:, 8:]])
    )

    def between(a, z):
        return (t >= bars[a]["start"]) & (t < bars[z - 1]["end"])

    def contrast(b):
        l, r = between(b - 2, b), between(b, b + 2)
        return float(np.sqrt(np.mean((color[l].mean(0) - color[r].mean(0)) ** 2)))

    rows = []
    for b in points:
        start = bars[b]["start"]
        left, right = between(b - 4, b), between(b, b + 4)
        base = float(np.mean(activation[left]))
        top = float(np.mean(activation[right]))
        novelty = [(contrast(i), i) for i in range(b - 2, b + 3)]
        strongest = max(novelty)
        first = next(
            (
                e
                for e in chart["events"]
                if e["lane"] == "kick" and b <= e["bar"] < b + 2
            ),
            None,
        )
        d = (bars[b]["end"] - start) / 16
        hit = measure_kick(x, template, first["time"], d) if first else None
        rows.append(
            {
                "bar": b,
                "start": start,
                "before": round(base, 4),
                "after": round(top, 4),
                "lift": round(top - base, 4),
                "level_change_db": round(
                    float(features[right, 0].mean() - features[left, 0].mean()), 4
                ),
                "timbre": round(novelty[2][0], 4),
                "strongest_offset_bars": strongest[1] - b,
                "entry_ms": round((first["time"] - start) * 1000, 2) if first else None,
                "kick": hit,
                "expectation": expectation.response(grid, b),
            }
        )
    return {
        "activation": activation.round(4).tolist(),
        "peak_time": round(float(t[np.argmax(activation)]), 3),
        "returns": rows,
        "development": round(rows[-1]["lift"] - rows[0]["lift"], 4),
    }


def assemble(doc, x, lead, chart, points, scan, features, neural, levels, kit=DEFAULT):
    if len(points) != len(neural) or len(points) != 3:
        raise ValueError("Require the same three returns")
    if len(features) != int(len(x) * 2 / SR):
        raise ValueError("Feature clock mismatch")
    mono = x.mean(1)
    template = samples(kit, chart["kit"]["names"])["kick"]
    movement = trace(doc, mono, chart, points, features, template)
    _, times, ratios = perception.vocal(mono, lead)
    sim, low, pulse = perception.pulses(doc, mono)
    windows = []
    for i, row in zip(points, neural):
        at = centre(doc, i)
        if abs(row["centre"] - at) > 1e-6:
            raise ValueError("Return time mismatch")
        start = doc["bars"][i - 4]["start"]
        end = doc["bars"][i + 3]["end"]
        r = ratios[(times >= start) & (times < end)]
        windows.append(
            {
                "centre": at,
                "voice_db": round(float(np.median(r)), 3) if len(r) >= 6 else None,
                "pulse": round(float(np.median(pulse[i - 4 : i + 4])), 4),
                "repeat": round(float(np.median(sim[i - 4 : i + 4])), 4),
                "low_db": round(float(np.median(low[i - 4 : i + 4])), 4),
            }
        )
    result = audition.combine(dict(scan, windows=windows), neural, levels)
    result.update(curve=movement, sha256=levels["sha256"])
    return result


def decide(items, anchor, aim="balanced"):
    # No preference points for rarity, larger peaks, stronger contrast or a late entry.
    result = audition.assess(items, anchor, aim)
    reference = items[anchor]["curve"]
    concerns = {}
    for k, entry in items.items():
        curve = entry["curve"]
        flags = []
        for old, new, u, v in zip(
            reference["returns"],
            curve["returns"],
            items[anchor]["windows"],
            entry["windows"],
        ):
            if (
                old["kick"]
                and old["kick"]["detected"]
                and not (new["kick"] and new["kick"]["detected"])
            ):
                flags.append(
                    {
                        "second": new["start"],
                        "reason": "Cannot verify the intended kick in the master",
                    }
                )
            if (
                u["voice_db"] is not None
                and v["voice_db"] is not None
                and v["voice_db"] < u["voice_db"] - 1.5
            ):
                flags.append(
                    {
                        "second": new["start"],
                        "reason": "Estimated local vocal exposure falls by over 1.5 dB",
                    }
                )
        concerns[k] = {
            "holds": flags,
            "development_change": round(
                curve["development"] - reference["development"], 4
            ),
        }
    result["arc_checks"] = concerns
    if concerns[result["selection"]]["holds"]:
        result["reasons"].append("A local return needs review")
        result.update(status="hold", selection=anchor)
    return result


def listen(doc, lead, folder, points, judge, kit=DEFAULT):
    p = folder / "mix.flac"
    x = read(p)
    feat = trajectory.features(x, SR)
    scan = perception.scan(doc, x, lead)
    scores = []
    for j in points:
        at = centre(doc, j)
        start = round((at - 15) * SR)
        scores.append(dict(centre=at, **judge.hear(x[start : start + 30 * SR], SR)))
    return assemble(
        doc,
        x,
        lead,
        load(folder / "composition.json"),
        points,
        scan,
        feat,
        scores,
        dict(meter(p), sha256=digest(p)),
        kit,
    )


def intention(data, judgment, names):
    """Screen the two authored goals independently of the hidden listening decision."""
    by_name = {name: k for k, name in names.items()}
    baseline = data[judgment["anchor"]]["curve"]
    checks = {}
    for kind in turns.KINDS:
        k = by_name[kind]
        rows = data[k]["curve"]["returns"]
        clear = not judgment["vetoes"][k] and not judgment["arc_checks"][k]["holds"]
        if kind == "lift":
            delta = judgment["arc_checks"][k]["development_change"]
            final = round(rows[-1]["lift"] - baseline["returns"][-1]["lift"], 4)
            ok = bool(delta > 0 and final > 0 and rows[-1]["lift"] > 0)
            reason = f"Change in last versus first contrast {delta:+.3f}. Change at the final entry alone {final:+.3f}."
            if rows[-1]["lift"] <= 0:
                reason += " The final passage still settles below its lead-in. Keep the release if the singer needs it, or revise the pickup before claiming a climax."
            elif not ok:
                reason += " The arrangement can exaggerate the contrast by weakening the first entrance. Revisit the last four bars of preparation."
        else:
            ok = all(
                v["entry_ms"] is not None and v["kick"] and v["kick"]["detected"]
                for v in rows
            )
            ok = bool(
                ok and rows[0]["entry_ms"] < rows[1]["entry_ms"] < rows[2]["entry_ms"]
            )
            reason = (
                "The delayed attacks grow farther from the downbeat."
                if ok
                else "Verify the delayed kick placements in the printed master."
            )
            if ok:
                reason += (
                    " Check whether the line has enough momentum when the drums return."
                )
            old = baseline["returns"][-1]["expectation"]
            new = rows[-1]["expectation"]
            if old and new:
                gain = new["excess"] - old["excess"]
                reason += f" The change in excess information at the final entrance is {gain:+.3f} bits per cell."
                if gain <= 0:
                    reason += " The pause does not increase this measure of surprise."
            else:
                reason += " Too little preceding rhythm for a surprise estimate."
        checks[kind] = {
            "directional_check": ok,
            "eligible_for_audition": bool(clear and ok),
            "note": reason,
        }
    return checks


def review(data, judgment, labels):
    text = audition.review(judgment, labels)
    notes = [
        "",
        "## Whole-song movement",
        "",
        "Activation is a relative estimate of expressed intensity. A rise can be an intentional contrast. A quiet return can serve the singer.",
        "",
        "| Take | Entry | Before | After | Change | Kick offset | Match | Surprise |",
        "|---|---:|---:|---:|---:|---:|---|---:|",
    ]
    for key, take in data.items():
        curve = take["curve"]
        for r in curve["returns"]:
            onset = "Unknown" if r["entry_ms"] is None else f"{r['entry_ms']:.0f} ms"
            ok = "Verified" if r["kick"] and r["kick"]["detected"] else "Check"
            info = (
                "Unknown"
                if r["expectation"] is None
                else f"{r['expectation']['excess']:+.3f}"
            )
            notes.append(
                f"| {labels[key]} | {r['start']:.2f} s | {r['before']:.2f} | {r['after']:.2f} | {r['lift']:+.2f} | {onset} | {ok} | {info} |"
            )
    notes += [
        "",
        "Before and after cover four bars each. Surprise is the landing cost in bits per grid cell above the expected uncertainty of the preceding pattern. Listen for a payoff after the break.",
    ]
    for key, r in judgment["arc_checks"].items():
        if key == judgment["anchor"]:
            continue
        notes.extend(
            [
                "",
                f"**{labels[key]}** · Change in last versus first entrance contrast relative to the incumbent {r['development_change']:+.3f}.",
            ]
        )
        for f in r["holds"]:
            notes.append(f"- {f['second']:.2f} s · {f['reason']}.")
    notes.extend(["", "## Did each idea deliver its intended change?", ""])
    for name, item in intention(data, judgment, labels).items():
        status = "Audition" if item["eligible_for_audition"] else "Review first"
        notes.append(f"- {name.title()} · {status}. {item['note']}")
    notes.extend(
        [
            "",
            "These directional checks select examples for comparison. Only the listening decision above can replace the current print.",
        ]
    )
    return text + "\n".join(notes) + "\n"


def run(
    brief,
    session,
    parent,
    models,
    out,
    aim="balanced",
    kit=DEFAULT,
    fx_score=None,
    bank=STOCK,
    previous=None,
    threads=1,
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Use a fresh listening directory")
    doc, parents = audition.validate_takes(
        brief, session, [("current", parent)], kit, single=True
    )
    receipt = load(parent / "receipt.json")
    if (digest(fx_score) if fx_score else None) != receipt["effects"] or digest(
        previous or session / "edit.flac"
    ) != receipt["previous"]:
        raise ValueError("Restore the backing and FX plan from this print")
    out.mkdir(exist_ok=True, parents=True)
    chosen = parent
    summary = {"status": "hold", "selected": "current", "listener_votes": 0}
    if not turns.sites(doc, load(parent / "composition.json")):
        summary["reason"] = "Fewer than three separated, editable returns"
    else:
        judge = Ears(models, threads=threads)
        plan = turns.compose(brief, session, parent, out / "scores", kit, fx_score)
        folders = {"current": parent}
        for k in turns.KINDS:
            folders[k] = out / k
            performance.render(
                brief,
                session,
                out / "scores" / (k + ".json"),
                folders[k],
                fx_score,
                bank,
                previous,
                kit,
            )
        _, checked = audition.validate_takes(brief, session, list(folders.items()), kit)
        keys = {sha: name for name, (sha, folder) in checked.items()}
        anchor = parents["current"][0]
        keys[anchor] = "current"
        if len(keys) != 3:
            raise ValueError("The new ideas need distinct audio")
        lead = read(session / "lead.wav", True)
        data = {
            sha: listen(doc, lead, folders[keys[sha]], plan["returns"], judge, kit)
            for sha in sorted(keys)
        }
        if any(data[k]["sha256"] != k for k in data):
            raise ValueError("A print changed during comparison")
        result = decide(data, anchor, aim)
        summary["ideas"] = intention(data, result, keys)
        save(out / "evidence.json", data)
        save(out / "decision.json", result)
        save(
            out / "identity.json",
            {
                "labels": keys,
                "activation_model": digest(trajectory.MODEL),
                "listener_weights": digest(PINS),
            },
        )
        (out / "review.md").write_text(review(data, result, keys), encoding="utf-8")
        taste.attach(
            out,
            data,
            result,
            {sha: folders[k] / "mix.flac" for sha, k in keys.items()},
            keys,
        )
        summary.update(
            status=result["status"],
            selected=keys[result["selection"]],
            returns=plan["returns"],
        )
        chosen = folders[summary["selected"]]
    for f in ("composition.json", "mix.flac", "receipt.json"):
        shutil.copyfile(chosen / f, out / f)
    if (
        digest(out / "mix.flac")
        != load(out / "receipt.json")["levels"]["mix"]["sha256"]
    ):
        raise ValueError("Unexpected print")
    save(out / "summary.json", summary)
    return summary
