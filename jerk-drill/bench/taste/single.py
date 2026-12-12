"""Restore exactly one reference kick at a downbeat and listen to the changed passage."""

import sys
from copy import deepcopy
from pathlib import Path

import soundfile as sf

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer import arc, audition, performance
from producer.bank import DEFAULT, samples
from producer.ears import Ears
from producer.source import SR, digest, load, save


def patch(reference, candidate, bar):
    hits = [
        e
        for e in reference["events"]
        if e["bar"] == bar and e["lane"] == "kick" and e["slot"] == 0
    ]
    if len(hits) != 1:
        raise ValueError("Choose a reference with a downbeat kick")
    target = hits[0]
    if any(
        e["lane"] in ("kick", "snare", "clap")
        and abs(e["time"] - target["time"]) < 0.06
        for e in candidate["events"]
    ):
        raise ValueError("A drum already occupies this position")
    score = deepcopy(candidate)
    score["events"].append(deepcopy(target))
    score["events"].sort(key=lambda e: e["time"])
    score.setdefault("revision", {})["control"] = {
        "event": target,
        "instruction": "Restore one downbeat kick. Keep the late kick and sub entry.",
    }
    return score, target


def run(brief, session, reference, candidate, bar, models, out, fx, bank, previous):
    bar = int(bar)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(out)
    out.mkdir(exist_ok=True, parents=True)
    doc, _ = audition.validate_takes(
        brief, session, [("original", reference), ("late", candidate)]
    )
    if bar < 4 or bar + 4 > len(doc["bars"]):
        raise ValueError("Need four bars on either side")
    before = load(candidate / "composition.json")
    score, target = patch(load(reference / "composition.json"), before, bar)
    performance.validate(score, doc)
    save(out / "proposal.json", score)
    modified = out / "restored"
    performance.render(
        brief, session, out / "proposal.json", modified, fx, bank, previous
    )
    judge = Ears(models, threads=2)
    pair = [("late", candidate), ("restored", modified)]
    result = audition.decide_files(
        brief, session, pair, "late", out / "audit", judge, site={"bar": bar - 4}
    )
    template = samples(DEFAULT, score["kit"]["names"])["kick"]
    t = target["time"]
    d = (doc["bars"][bar]["end"] - doc["bars"][bar]["start"]) / 16
    arrivals = {}
    for k, path in pair:
        x, sr = sf.read(
            path / "mix.flac", start=round((t - 1) * SR), frames=2 * SR, dtype="float32"
        )
        if sr != SR:
            raise ValueError("Clock mismatch")
        arrivals[k] = arc.measure_kick(x.mean(1), template, 1, d)
    save(
        out / "result.json",
        {
            "status": result,
            "event": target,
            "arrivals": arrivals,
            "unchanged": len(before["events"]),
            "added": len(score["events"]) - len(before["events"]),
            "source": digest(candidate / "composition.json"),
            "proposal": digest(out / "proposal.json"),
        },
    )
    print(result, arrivals)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), sys.argv[5], *map(Path, sys.argv[6:]))
