"""Independently reopen exports. Locate review questions without predicting taste."""

import numpy as np
import soundfile as sf
from .source import SR, load, save, digest, read, db, rms


def inspect_session(brief, session, dest):
    plan = load(brief)
    r = load(session / "receipt.json")
    if r["brief_sha256"] != digest(brief):
        raise ValueError("Brief changed after the render")
    before = read(session / "prior-hook.wav")
    after = read(session / "edit-hook.wav")
    gain = float((before * after).sum(dtype=float) / (before * before).sum(dtype=float))
    residual = float(np.linalg.norm(after - gain * before) / np.linalg.norm(after))
    notes = []
    issues = []
    warnings = list(r["clock_flags"])
    if residual < 0.05:
        issues.append(
            "The edit is too close to the fixed-priority control after fitting gain"
        )
    for name, cfg in r["routes"].items():
        if "master" not in cfg:
            continue
        path = session / (name + ".flac")
        if (
            digest(path) != cfg["master"]["sha256"]
            or sf.info(path).frames != plan["frames"]
        ):
            raise ValueError("Changed export or truncated timeline")
        if cfg["master"]["true_peak_dbtp"] > -1:
            issues.append(name + " exceeds the delivery ceiling")

    def ask(row, reason):
        notes.append(dict(second=row["start"], section=row["section"], review=reason))

    unresolved = [b for b in plan["bars"] if b["root"] is None]
    for row in unresolved:
        if row["section"] == "hook":
            ask(row, "No reliable chord root. Verify the bass rest or supply the note")
    delta = (
        r["routes"]["edit"]["stats"]["snare_mask"]
        - r["routes"]["prior"]["stats"]["snare_mask"]
    )
    if delta > 0.25:
        ask(
            plan["bars"][plan["hook"]],
            "Upper drum energy increased under the vocal. Check syllable clarity",
        )
    if not any(e["lane"] != "swell" for e in load(session / "answer.json")["events"]):
        warnings.append(
            "No reply fits the detected gaps. Review the arrangement by hand"
        )
    sections = []
    if "master" in r["routes"]["edit"]:
        x = read(session / "edit.flac")
        for i, row in enumerate(plan["bars"]):
            a = round(row["start"] * SR)
            b = round(row["end"] * SR)
            y = x[a:b]
            mono = db(rms(y) / rms(y.mean(1)))
            if mono > 3:
                ask(row, "Check side cancellation on a mono speaker")
            if row["section"] == "hook" and row["phrase"] == 0 and i >= 2:
                prev = round(plan["bars"][i - 2]["start"] * SR)
                end = round(plan["bars"][min(i + 1, len(plan["bars"]) - 1)]["end"] * SR)
                difference = float(db(rms(x[a:end]) / rms(x[prev:a])))
                sections.append(
                    dict(
                        second=row["start"], two_bar_rms_change_db=round(difference, 3)
                    )
                )
                if difference <= 0:
                    ask(row, "Check whether the return should have more impact")
    report = dict(
        technical_issues=issues,
        clock_and_arrangement_flags=warnings,
        hook_residual=round(residual, 6),
        vocal_weighted_upper_drums_delta_db=round(delta, 4),
        unresolved_roots=len(unresolved),
        returns=sections,
        listen=notes,
        status="repair"
        if issues
        else "review cues"
        if warnings or notes
        else "ready for A/B",
        listener_preference="unmeasured",
    )
    save(dest, report)
    return report
