"""Translate phrase-level evidence into competing groove hypotheses and an editable pass."""

import numpy as np
from .score import notes


def phrasing(bars):
    v = np.array([b["voice"] for b in bars])
    stress = np.maximum(0, v - np.pad(v.ravel(), (1, 0))[:-1].reshape(v.shape))
    accents = np.maximum(0, stress - 0.09)
    flow = float(np.mean(np.abs(np.diff(v.ravel()))))
    return v, accents, flow


def priorities(plan, events, stats):
    h = plan["hook"]
    v, accents, flow = phrasing(plan["bars"][h : h + 8])

    def energy(lane, values, shift=0):
        samples = [
            np.interp(e["slot"] + shift, np.arange(16), values[e["bar"] - h])
            for e in events
            if e["lane"] == lane
        ]
        return np.mean(samples) if samples else 0.0

    # Put low attacks just ahead of stressed syllables. Keep hard claps away from them.
    support = energy("kick", accents) + 0.58 * energy("kick", accents, 0.75)
    consonant = energy("snare", accents) + 0.55 * energy("snare", accents, -0.65)
    # Try a sustained sub under a legato line, short answers under a choppy one.
    desired = np.clip(0.90 - 2.15 * flow, 0.29, 0.69)
    # Dense lines need softer metal. Sub spacing follows articulation, not global tempo.
    target = 0.27 + 1.03 * flow
    cost = (
        1.18 * abs(stats["coverage"] - desired)
        + 0.31 * abs(stats["motion"] - target)
        + 0.135 * abs(stats["offbeat"] - 0.65)
        + 0.29 * stats["vocal_overlap"]
        + 0.021 * max(0, stats["snare_mask"] + 17)
        + 0.45 * stats["low_loss"]
        + 0.055 * max(0, 10 - stats["crest_db"])
        + 0.15 * max(0, stats["mono_loss"] - 1.1)
        + 1.18 * consonant
        - 1.23 * support
    )
    return dict(
        flow=round(flow, 5),
        bass_target=round(float(desired), 5),
        support=round(float(support), 5),
        consonant=round(float(consonant), 5),
        cost=round(float(cost), 6),
    )


def arrange(plan, first, other):
    """Evolve the chosen pocket, keep common vocal and motif, make a traceable change log."""

    def chart(cfg):
        return notes(plan, cfg["pocket"], cfg["bass"])

    primary, answer = chart(first), chart(other)
    timeline = []
    log = []
    _, stress, _ = phrasing(plan["bars"])
    for i, b in enumerate(plan["bars"]):
        role = b["section"]
        pos = b["phrase"]
        is_answer = (
            (role == "hook" and (pos in (3, 7) or (b["visit"] > 1 and pos in (5, 6))))
            or (role == "break" and pos % 4 >= 2)
            or (role == "verse" and pos in (2, 6))
        )
        if is_answer:
            log.append([i, "second pocket answers the first"])
        take = [x.copy() for x in (answer if is_answer else primary) if x["bar"] == i]
        threshold = 0.28
        for e in take:
            tick = min(15, round(e["slot"]))
            lane = e["lane"]
            if lane in ("clap", "snare", "hat") and stress[i, tick] > threshold:
                if lane == "clap":
                    log.append([i, "omit double under consonant"])
                    continue
                e["gain"] = round(e["gain"] * (0.58 if lane == "hat" else 0.76), 4)
                log.append([i, "reduce " + lane + " under onset"])
            if (
                role == "verse"
                and pos == 7
                and tick >= 12
                and lane in ("hat", "clap", "snare", "kick", "sub")
            ):
                continue
            if (
                lane == "sub"
                and role == "hook"
                and pos in (3, 7)
                and tick >= 9
                and e["duration"] > 0.135
            ):
                next_root = plan["bars"][min(i + 1, len(plan["bars"]) - 1)]["root"]
                if next_root is not None:
                    dest = 26 + (next_root - 2) % 12
                    e["glide"] = dest if dest != e["key"] else dest + 7
                    log.append([i, "slide into following bass response"])
            if lane == "sub" and role == "hook":
                e["gain"] *= 1.22
            timeline.append(e)
    return timeline, log
