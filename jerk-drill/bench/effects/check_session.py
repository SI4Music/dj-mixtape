"""Verify the delivered mix and the single-instrument mute against exported stems."""

import argparse
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.fx import routing
from producer.fx_score import read_bank
from producer.fx_sound import arrange_returns
from producer.sound import master
from producer.source import SR, db, digest, load, read, save


def relative(delta, ref):
    return round(float(db(np.linalg.norm(delta) / np.linalg.norm(ref))), 4)


def verify(work, out):
    box = work / "authored"
    stem = box / "stems"
    base = read(stem / "before-bus.wav")
    delta = read(stem / "backing-delta.wav")
    wet = read(stem / "returns.wav")
    summed = np.zeros_like(wet)
    parts = ["throw", "chime", "rake", "air", "phrase"]
    for k in parts:
        summed += read(stem / (k + ".wav"))
    result = {"return_sum_db": relative(wet - summed, wet)}
    del summed
    performance = work / "shaped/authored"
    shaped = read(performance / "mix.flac")
    coeff = load(performance / "print.json")["delivery"]["mix"]["gain_db"]
    combined = (delta + wet) + read(performance / "stems/performance-delta.wav")
    candidate = master(base + combined) * 10 ** (coeff / 20)
    result["performance_residual_db"] = relative(candidate - shaped, shaped)
    del shaped, combined, candidate
    for group in ["authored", "isolated"]:
        print_data = load(work / group / "print.json")
        receipt = print_data["delivery"]["mix"]
        y = read(work / group / "mix.flac")
        if digest(work / group / "mix.flac") != receipt["sha256"]:
            raise ValueError("Changed print")
        if group == "isolated":
            if not print_data["keep_rides"] or print_data["mute"] != ["phrase"]:
                raise ValueError("Check ablation")
            wet -= read(stem / "phrase.wav")
            lead = read(work / "baselines/db-6bbc63b179/lead.wav")
            roles, data, _ = read_bank(work / "generated")
            returned, _, ride, send, *_ = arrange_returns(
                lead, load(box / "score.json"), roles, data, ["phrase"], True
            )
            pre, actual_delta = routing(
                lead, work / "baselines/db-6bbc63b179", "edit", returned, ride, send
            )
            result["isolated_pre_difference_db"] = relative(
                (base + (delta + wet)) - (pre + actual_delta), pre + actual_delta
            )
            # Replicate the renderer's floating-point operation order before its high-pass filter.
            base, delta, wet = pre, actual_delta, 0
            del lead, returned
        rebuilt = master(base + (delta + wet)) * 10 ** (receipt["gain_db"] / 20)
        result[group + "_residual_db"] = relative(rebuilt - y, y)
        del y, rebuilt
    if max(result.values()) > -90:
        raise ValueError(str(result))
    version = load(work / "synthetic/score.json")
    score = load(box / "score.json")
    count = 0
    if len(version["events"]) != len(score["events"]):
        raise ValueError("Changed event count")
    for a, b in zip(version["events"], score["events"]):
        if a.pop("asset", None) != b.pop("asset", None) and not a.get("bypass"):
            count += 1
        if a != b:
            raise ValueError("Timing or another cue setting changed")
    result["changed_sounds"] = count
    result["contrasts"] = []
    for left, right, intervals in [
        (
            "isolated",
            "authored",
            [
                (205.18, 0.42),
                (216.57, 0.68),
                (251.47, 0.42),
                (260.88, 0.45),
                (271.24, 2.67),
                (274.12, 2.39),
            ],
        ),
        ("synthetic", "authored", [(53.97, 0.4), (158.78, 0.55)]),
        ("first", "prints/db-6bbc63b179", [(158.7, 1.2)]),
    ]:
        x, y = [read(work / d / "mix.flac") for d in [left, right]]
        for at, d in intervals:
            idx = slice(round(SR * at), round(SR * (at + d)))
            result["contrasts"].append(
                {
                    "alternative": left,
                    "start": at,
                    "duration": d,
                    "relative_change_db": relative(y[idx] - x[idx], x[idx]),
                }
            )
    print(result)
    save(out, result)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    verify(a.work, a.out)
