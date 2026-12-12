"""Test whether the frozen creative verifier distinguishes two legal kick placements."""
import argparse
import json
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

from creative import average, band_power, execute, power_db
from render import GROOVES, RATE
from support import audio, rows, write_json, write_rows


def choose_pair(project, grooves):
    plan = json.loads((project / "baseline-input.json").read_text())
    section = plan["sections"][0]
    voice = band_power(audio(project / "baseline/stems/vocal.wav"))
    active_floor = float(power_db(voice.mean())) - 8
    seconds_per_beat = 60 / plan["bpm"]
    for bar in range(section["bars"]):
        order = section["patterns"]
        pattern = grooves[order[bar % len(order)]]
        kicks = pattern["kick"]
        bass = {note[0] for note in pattern["bass"]}
        occupied = bass | {snare[0] for snare in pattern["snare"]}
        for index, (beat, velocity, *_) in enumerate(kicks):
            if beat == 0 or beat not in bass or velocity > .90:
                continue
            slots = (beat - .25, beat + .25)
            other_hits = [hit[0] for i, hit in enumerate(kicks) if i != index]
            if any(not .25 <= s <= 3.75 or s in occupied or
                   any(abs(s - other) < .45 for other in other_hits) for s in slots):
                continue
            times = [(bar * 4 + s) * seconds_per_beat for s in (beat, *slots)]
            levels = [float(power_db(average(voice, t - .02, t + .06))) for t in times]
            if levels[0] >= active_floor and abs(levels[1] - levels[2]) >= 3:
                return bar + 1, beat, slots, times[1:], levels[1:]
    return None


def decoded_slot(path, times):
    kick = audio(path)
    powers = []
    for t in times:
        start = round(t * RATE)
        powers.append(np.mean(kick[start:start + round(.035 * RATE)] ** 2))
    levels = power_db(np.asarray(powers))
    if abs(levels[0] - levels[1]) < 6:
        return None
    return int(np.argmax(levels))


def run_case(item, grooves):
    project = Path(item["project"])
    row = {"case_id": item["case_id"], "card": item["card"]}
    pair = choose_pair(project, grooves)
    if pair is None:
        return [{**row, "placement": "no qualifying pair"}]
    bar, beat, slots, times, levels = pair
    target = int(np.argmin(levels))
    with tempfile.TemporaryDirectory(prefix="drill-kick-choice-") as temp:
        work = Path(temp)
        registry, cards, decisions = [], [], []
        for index, position in enumerate(slots):
            name = ("early", "late")[index]
            registry.append({**item, "card": name})
            cards.append({"card": name, "kick": [{"bar": bar, "original_beat_in_bar": beat,
                          "revision_beat_in_bar": position}]})
            decisions.append({"card": name, "action": "kick", "reason": "Render the assigned placement."})
        write_json(work / "cards.json", cards)
        write_json(work / "registry.json", registry)
        write_json(work / "decisions.json", decisions)
        execute(work, work / "decisions.json", work / "results")
        outcomes = {r["card"]: r for r in rows(work / "results/creative-actions.csv")}
        results = []
        for index, name in enumerate(("early", "late")):
            outcome = outcomes[name]
            detected = decoded_slot(work / name / "proposal/stems/kick.wav", times)
            results.append({**row, "placement": name, "bar": bar, "source_beat": beat,
                            "placement_beat": slots[index], "time_s": round(times[index], 4),
                            "vocal_1_4khz_db": round(levels[index], 3),
                            "pair_vocal_difference_db": round(abs(levels[0] - levels[1]), 3),
                            "specified_quieter_slot": int(index == target),
                            "decoded_slot": "ambiguous" if detected is None else ("early", "late")[detected],
                            "meets_timing_brief": "" if detected is None else int(detected == target),
                            "frozen_technical_decision": outcome["stop"],
                            "true_peak_dbtp": outcome["proposal_true_peak_dbtp"]})
        return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--creative", type=Path, required=True, help="Existing creative run with registry.json")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    manifest = json.loads((args.creative / "registry.json").read_text())
    patterns = json.loads(GROOVES.read_text())
    with ThreadPoolExecutor(max_workers=2) as pool:
        cases = pool.map(lambda item: run_case(item, patterns), manifest)
        write_rows(args.out, [row for case in cases for row in case])


if __name__ == "__main__":
    main()
