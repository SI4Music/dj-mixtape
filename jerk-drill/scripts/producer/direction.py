"""Original-only phrase planning. Compare complete paths through different orchestrations."""

from collections import Counter
from itertools import groupby, pairwise

import numpy as np

from . import articulation, performance, songwriting, source
from .bank import DEFAULT
from .source import SR, db, digest, energies, load, read, save


def acoustic(doc, stems):
    """Measure both rhythm stems separately so a single sustained bass cannot imply a break."""
    source.validate(doc, stems)
    bars = doc["bars"]
    edges = np.rint([v["start"] * SR for v in bars] + [bars[-1]["end"] * SR]).astype(
        int
    )
    result = []
    for lane in ("drums", "bass"):
        values = db(energies(read(stems / (lane + ".wav"), True), edges))
        ref = np.percentile(values, 75)
        result.append((values - ref).round(2) if ref > -65 else np.zeros(len(bars)))
    return np.stack(result, axis=1)


def register(lead, answers, fx):
    """Index vocal activity and reserve replies already audible on the fixed backing."""
    hop = 441
    edges = np.r_[np.arange(0, len(lead), hop), len(lead)]
    raw = energies(lead, edges)
    v = np.minimum(1, raw / max(np.percentile(raw, 85), 0.006))
    protected = np.zeros(len(v), bool)
    for e in answers:
        if e["lane"] not in ("keys", "vowel"):
            continue
        protected[
            max(0, int((e["time"] - 0.08) * 100)) : int(
                (e["time"] + e["duration"] + 0.10) * 100
            )
        ] = True
    if fx:
        for e in fx["events"]:
            if not e.get("bypass") and e["kind"] in (
                "phrase",
                "throw",
                "reverse",
                "chime",
                "rake",
            ):
                protected[
                    max(0, int((e["at"] - 0.08) * 100)) : int(
                        (e["at"] + e["seconds"] + 0.10) * 100
                    )
                ] = True
    return v, protected


def landscape(doc, theme, evidence):
    b = doc["bars"]
    n = len(b)
    calls = (
        [v for v in theme["instances"] if v["similarity"] >= 0.67]
        if theme["status"] == "repeated"
        else []
    )
    if len(calls) < 2:
        calls = []
    quiet = (evidence[:, 0] < -12) & (evidence[:, 1] < -10)
    # Ignore single missing beats. Keep long breaks on their measured boundaries.
    for state, indices in groupby(range(n), key=lambda i: quiet[i]):
        run = list(indices)
        if state and len(run) < 2:
            quiet[run] = False
    boundaries = {0, n, *np.flatnonzero(quiet[1:] != quiet[:-1]) + 1}
    for h in calls:
        boundaries.update([h["bar"], min(n, h["bar"] + 8)])
    for j in doc["returns"]:
        if all(abs(j - h["bar"]) > 7 for h in calls):
            boundaries.add(j)
    energy = np.array([x["energy"] for x in b])
    low, high = np.percentile(energy, [15, 85])
    segments = []
    for left, right in pairwise(sorted(map(int, boundaries))):
        for a in range(left, right, 4):
            z = min(a + 4, right)
            hit = next(
                (
                    i
                    for i in reversed(range(len(calls)))
                    if 0 <= a - calls[i]["bar"] < 8
                ),
                None,
            )
            h = calls[hit] if hit is not None else None
            first = bool(h and h["bar"] == a)
            last = bool(h and hit == len(calls) - 1)
            hook = bool(h or any(0 <= a - j < 8 for j in doc["returns"]))
            voice = np.array([x["voice"] for x in b[a:z]])
            entering = z < n and (
                any(z == x["bar"] for x in calls) or (quiet[a] and not quiet[z])
            )
            value = float(
                np.clip((np.mean(energy[a:z]) - low) / max(0.10, high - low), 0, 1)
            )
            segments.append(
                {
                    "start": a,
                    "stop": z,
                    "quiet": bool(quiet[a]),
                    "edge": bool(a < 4 or z == n),
                    "energy": round(value, 3),
                    "voice": round(float(voice.mean()), 3),
                    "drums_db": round(float(evidence[a:z, 0].mean()), 2),
                    "bass_db": round(float(evidence[a:z, 1].mean()), 2),
                    "entering": bool(entering),
                    "hook": hook,
                    "call": hit,
                    "first": first,
                    "final": last,
                    "shift": h["shift"] if h else 0,
                }
            )
    return segments, calls


def phrase_choices(bars, motif, seg, vocal, blocked):
    """Develop the rhythm of the call and look for a safe landing in the current chord."""
    a, z = seg["start"], seg["stop"]
    if not motif or z - a < 2:
        return {}
    keys = [p["key"] + seg["shift"] for p in motif]
    n = len(keys)
    head = list(range(min(3, n)))
    tail = list(range(n - 1, n - 4, -1))
    gestures = [
        ("echo", head, 1.0),
        ("mirror", tail, 1.0),
        ("echo", head, 1.75),
        ("mirror", tail, 1.75),
        ("turn", [0, n - 1, n - 2, n - 1], 1.0),
        ("theme", list(range(n)), 1.5),
        ("bass", head, 1.5),
        ("bass", tail, 1.5),
    ]
    options = {}
    for action, order, stretch in gestures:
        low = action == "bass"
        if low and seg["quiet"]:
            continue
        if action == "theme" and n == 3:
            continue
        pos = [0.0]
        for x, y in pairwise(order):
            pos.append(
                pos[-1]
                + min(5.5, abs(motif[x]["eighth"] - motif[y]["eighth"]) * stretch)
            )
        # Re-establish the final tone on a chord member. Keep statements in a single local harmony.
        if pos[-1] > 13:
            pos = [round(x * 12 / pos[-1] * 2) / 2 for x in pos]
        pitches = [keys[q] % 12 for q in order]
        for i in range(a, z):
            b = bars[i]
            if b["root"] is None or b["energy"] < 0.07:
                continue
            if i == a and seg["first"]:
                continue
            chord = {b["root"], (b["root"] + 7) % 12, (b["root"] + b["third"]) % 12}
            if pitches[-1] not in chord or (low and pitches[0] not in chord):
                continue
            clash = sum(
                p not in chord and ((p - 1) % 12 in chord or (p + 1) % 12 in chord)
                for p in pitches
            )
            if clash > 1 or (
                action == "turn"
                and (keys[0] == keys[-1] or abs(keys[0] - keys[-1]) > 7)
            ):
                continue
            u = (b["end"] - b["start"]) / 16
            for k in [0, 3, 5, 7, 9] if low else [0, 1.5, 3, 4, 5.5, 7, 8, 9.5, 11]:
                if k + pos[-1] + 1.5 > 16:
                    continue
                end = min(3.25, 16 - k - pos[-1] - 0.05)
                slots = [k + s for s in pos]
                t = round((b["start"] + k * u) * 100)
                r = round((b["start"] + (slots[-1] + end) * u) * 100)
                if r <= t or t < 0 or r > len(vocal) or blocked[t:r].any():
                    continue
                busy = vocal[t:r]
                if not low:
                    # A held vowel can cross a decaying tail. Protect every new attack.
                    strikes = [round((b["start"] + u * q) * 100) for q in slots]
                    if (
                        busy.mean() > 0.42
                        or max(vocal[r0 : r0 + 5].mean() for r0 in strikes) > 0.56
                    ):
                        continue
                if low and busy.mean() > 0.83:
                    continue
                release = vocal[max(0, t - 50) : t]
                contour = min(1, float(release.mean()) * 2) if len(release) else 0
                fit = (
                    0.35 * (i == z - 1)
                    + 0.18 * (pitches[0] in chord)
                    - 0.4 * clash
                    + 0.29 * contour
                )
                fit -= float(busy.mean()) * (0.38 if low else 0.97)
                if low:
                    fit += 0.10 * (k >= 5)
                if stretch > 1 and not low:
                    fit += 0.16
                if action in options and options[action][0] >= fit:
                    continue
                gain = 0.86 if low else (0.66 if seg["quiet"] else 0.83)
                line = {
                    "lane": "sub" if low else "pluck",
                    "bar": i,
                    "slots": slots,
                    "order": order,
                    "shift": seg["shift"],
                    "octave": -2 if low else 1,
                    "gain": gain,
                    "end": end,
                    "reason": WHY[action],
                }
                options[action] = (round(fit, 4), line)
    return options


WHY = {
    "sustain": "Hold the chord root through a gap in the original drums",
    "pulse": "Bring in the low pulse under the opening vocal before the drums return",
    "rest": "Leave the recorded lead and bed exposed",
    "thin": "Keep time with fewer hits while the line opens up",
    "hold": "Carry the pulse through this line without an extra reply",
    "push": "Move the kicks forward into the stronger section",
    "lift": "Make a pickup and leave space for the next downbeat",
    "echo": "Answer with the start of the sung cell and its spacing",
    "turn": "Skip to the final note and circle back to it",
    "mirror": "Turn the final intervals of the sung cell backwards",
    "theme": "Bring the full cell back at a broader pace",
    "bass": "Let the 808 carry the cell in place of its stock notes",
    "support": "Link the chords with two sustained voices under the call",
}
LEADS = {"echo", "theme", "mirror", "turn", "bass"}
WRITING = LEADS | {"support"}


def palette(s, lines, bars, intent):
    """Subjective priors kept separate from evidence. No popularity or target mix scores."""
    q, h, e, v = s["quiet"], s["hook"], s["energy"], s["voice"]
    space = intent == "intimate"
    a, z = s["start"], s["stop"]
    values = {
        "rest": 1.51 * q + 1.18 * s["edge"] + 0.35 * (1 - e) + 0.28 * space,
        "thin": 0.93 + 0.54 * (1 - e) + 0.20 * q + 0.09 * space,
        "hold": 1.18 + 0.42 * e + 0.22 * v + 0.13 * h - 0.93 * q,
        "push": 0.60 + 1.05 * e + 0.42 * h - 0.30 * v - 1.5 * q - 0.17 * space,
    }
    if q and s["entering"] and not s["edge"] and not space and v > 0.16:
        values["thin"] += 0.34
    if s["entering"] and not s["edge"]:
        values["lift"] = 1.36 + 0.24 * e - 0.35 * q - 0.12 * space + 0.25 * (not h)
    if (
        s["call"] is not None
        and z - a >= 3
        and not q
        and all(b["root"] is not None for b in bars[a:z])
    ):
        values["support"] = (
            1.27
            + 0.54 * s["first"]
            + 0.43 * s["final"]
            + 0.13 * e
            - 0.18 * v
            + 0.22 * (s["call"] % 3 == 0)
        )
    for name, (fit, _) in lines.items():
        reward = 0.5 if h and not s["first"] else 0.18 * h
        reward += 0.35 * (name == "theme" and (s["final"] or v < 0.12))
        reward += 0.11 * (name == "mirror" and (s["call"] or 0) % 2)
        reward -= 0.25 * (name == "bass" and (not h or space))
        if name != "bass":
            reward += 0.50 + 0.50 * q - 0.24 * (z == len(bars))
        values[name] = 1.04 + fit + reward - 0.21 * q - 0.18 * space - 0.33 * s["edge"]
    return {k: round(v, 4) for k, v in values.items()}


def link(x, y):
    if x in WRITING and y in WRITING:
        if x == y:
            return -1.45
        if x == "support" or y == "support":
            return -0.21
        return -0.83
    if x == "lift":
        return 0.19 if y in ("push", "hold", "support") else -0.15
    if x == "rest":
        return 0.18 if y in ("thin", "push", "lift") else 0
    if x == y == "push":
        return -0.27
    if x == y == "hold":
        return -0.13
    if x == y == "thin":
        return -0.15
    return 0


def transition(history, action):
    recent = history[-1]
    score = link(recent, action) if recent else 0
    if action in WRITING and history[0] in WRITING:
        score -= 0.69 if history[0] == action else 0.17
    if recent == "thin" and action == "thin":
        score -= 0.22
    return score


def decide(choices):
    """Second-order dynamic program. Re-optimize both sides of every rejected choice."""
    start = (None, None)
    prev = {start: 0.0}
    layers = []
    for row in choices:
        best = {}
        for hist, cost in prev.items():
            for k, val in row.items():
                state = hist[-1], k
                trial = cost + val + transition(hist, k)
                if state not in best or trial > best[state][0]:
                    best[state] = (trial, hist)
        layers.append(best)
        prev = {k: v for k, (v, _) in best.items()}
    state = max(prev, key=prev.get)
    total = prev[state]
    route = []
    regrets = []
    suffix = dict.fromkeys(prev, 0)
    for i in reversed(range(len(choices))):
        route.append(state[-1])
        best = layers[i]
        scores = {
            k: max(v + suffix[h] for h, (v, _) in best.items() if h[-1] == k)
            for k in choices[i]
        }
        regrets.append({k: round(max(0, total - v), 4) for k, v in scores.items()})
        state = best[state][1]
        if i:
            suffix = {
                h: max(
                    transition(h, k) + v + suffix[h[-1], k]
                    for k, v in choices[i].items()
                )
                for h in layers[i - 1]
            }
    return route[::-1], regrets[::-1]


def plan(doc, theme, evidence, voice, blocked, intent="kinetic"):
    if intent not in ("kinetic", "intimate", "build", "flow"):
        raise ValueError("Unknown direction")
    bars = doc["bars"]
    segments, calls = landscape(doc, theme, evidence)
    first = next((s["start"] for s in segments if not s["quiet"]), None)
    options = []
    choices = []
    for s in segments:
        motif = theme["motif"]["notes"] if calls else None
        lines = phrase_choices(bars, motif, s, voice, blocked)
        options.append(lines)
        values = palette(s, lines, bars, intent)
        if (
            intent == "build"
            and first is not None
            and first >= 16
            and 8 <= s["start"] < first
        ):
            left = first - s["start"]
            # Challenge prolonged silence once there is a vocal to support.
            if s["voice"] >= 0.10 and left <= 28:
                if left > 20:
                    values["thin"] += 0.59
                elif left > 4:
                    values["pulse"] = round(1.81 + 0.63 * s["voice"], 4)
                elif left >= 2:
                    values["lift"] = 2.13
                else:
                    values["rest"] += 0.35
        if intent == "flow":
            # A quiet original can carry a sparse new low line. Keep the very start and tail exposed.
            if s["quiet"] and s["start"] >= 8 and s["stop"] <= len(bars) - 3:
                values["sustain"] = round(
                    1.70 + 0.45 * s["voice"] + 0.10 * s["energy"], 4
                )
                values["thin"] -= 0.20
                values["rest"] -= 0.29
            if "lift" in values:
                values["lift"] -= 0.16
        choices.append(values)
    route, losses = decide(choices)
    sections = []
    strings = []
    cuts = []
    statements = []
    for s, action, row, loss, lines in zip(segments, route, choices, losses, options):
        a, z = s["start"], s["stop"]
        role = "verse"
        if s["hook"]:
            role = (
                "crest"
                if s["final"]
                else ("answer" if (s["call"] or 0) % 2 else "call")
            )
        if s["quiet"]:
            role = "rest"
        if action == "push":
            role = "crest" if s["hook"] else "drive"
        if action == "hold" and s["hook"] and not s["first"]:
            role = "drive"
        if action == "pulse":
            role = "space" if s["voice"] < 0.37 else "verse"
        if action == "thin":
            role = "air" if s["quiet"] else "space"
        if action == "rest":
            role = "rest"
        if (
            intent == "flow"
            and "sustain" in row
            and (action == "sustain" or action in LEADS)
        ):
            role = "sustain"
        if action == "support":
            strings.append([a, z, 0.72 if s["final"] else 0.53])
        if action in LEADS:
            statements.append(lines[action][1])
        if action == "lift":
            if z - a >= 3 and (not sections or sections[-1][1] != role):
                sections.append([a, role])
            a = max(a, z - 2)
            role = "rise"
            cuts.append([z - 1, 11.75])
        elif s["entering"] and role != "rest":
            cuts.append([z - 1, 12 if s["voice"] > 0.30 else 13.75])
        if not sections or sections[-1][1] != role:
            sections.append([a, role])
        alt = min((k for k in loss if k != action), key=loss.get)
        s.update(
            choice=action,
            reason=WHY[action],
            runner_up=alt,
            margin=loss[alt],
            local=row,
            path_loss=loss,
        )
    return {
        "sections": sections,
        "cuts": cuts,
        "statements": statements,
        "strings": strings,
    }, segments


def direct(
    brief,
    session,
    mapfile,
    stems,
    out,
    fx_score=None,
    intent="kinetic",
    direction="lift",
    strength=1.0,
    kit=DEFAULT,
    bass_anchor=0.0,
):
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Choose a new output folder")
    doc = load(brief)
    theme = load(mapfile)
    lead = session / "lead.wav"
    if not (
        digest(brief)
        == theme["brief"]
        == load(session / "receipt.json")["brief_sha256"]
        and digest(lead) == theme["lead"]
    ):
        raise ValueError("Different clock or lead")
    fx = load(fx_score) if fx_score else None
    if fx is not None and not (
        fx["version"] == "edit"
        and fx["inputs"]["brief"] == digest(brief)
        and fx["inputs"]["master"] == digest(session / "edit.flac")
    ):
        raise ValueError("Use the FX score from this edit")
    evidence = acoustic(doc, stems)
    v, blocked = register(read(lead, True), load(session / "answer.json")["events"], fx)
    design, segments = plan(doc, theme, evidence, v, blocked, intent)
    design.update(brief=digest(brief))
    out.mkdir(exist_ok=True, parents=True)
    save(out / "design.json", design)
    result = songwriting.write(
        brief,
        session,
        mapfile,
        out / "written.json",
        out / "design.json",
        direction,
        kit,
    )
    chart = load(out / "written.json")
    performance.validate(chart, doc)
    played = articulation.play(chart, doc["bars"], strength)
    played = articulation.anchor(played, doc["bars"], bass_anchor)
    performance.validate(played, doc)
    save(out / "played.json", played)
    entry = next((e["time"] for e in played["events"] if e["lane"] == "kick"), None)
    review = []
    if (entry is None or entry > 32) and intent != "build":
        review.append(
            "Late kick entry. Compare a build pass against the exposed first verse."
        )
    for s in segments:
        if s["margin"] < 0.05:
            review.append(
                f"Close decision at bar {s['start']}. Compare {s['choice']} with {s['runner_up']}."
            )
    save(
        out / "decisions.json",
        {
            "first_kick_s": entry,
            "review": review,
            "schema": "phrase-path-1",
            "intent": intent,
            "brief": digest(brief),
            "vocal_map": digest(mapfile),
            "effects": digest(fx_score) if fx_score else None,
            "answers": digest(session / "answer.json"),
            "written": digest(out / "written.json"),
            "played": digest(out / "played.json"),
            "status": theme["status"],
            "clock_flags": theme["clock_flags"],
            "segments": segments,
        },
    )
    return dict(
        result,
        first_kick_s=entry,
        review=review,
        choices=dict(Counter(s["choice"] for s in segments)),
        strength=strength,
    )
