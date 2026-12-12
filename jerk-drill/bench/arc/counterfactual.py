"""Intervene on one melodic reply only, then reopen the complete prints at shifted crop boundaries."""

import argparse
import sys
from copy import deepcopy
from pathlib import Path

import soundfile as sf

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import performance
from producer.bank import DEFAULT
from producer.ears import Ears
from producer.fx_score import STOCK
from producer.source import SR, digest, load, save


def controls(chart):
    plans = chart["revision"]["returns"]
    rows = [p["reply"] for p in plans if p["reply"] and len(p["reply"]["order"]) >= 3]
    if not rows:
        raise ValueError("No extended answer was safe")
    row = rows[-1]
    index = next(
        i
        for i, s in enumerate(chart["statements"])
        if s["bar"] == row["bar"]
        and s["slots"] == row["slots"]
        and s["lane"] == "pluck"
    )
    order = deepcopy(chart)
    notes = [e for e in order["events"] if e.get("statement") == index]
    if notes[0]["key"] == notes[1]["key"]:
        raise ValueError("Choose a distinct motif")
    a, b = notes[:2]
    for key in ["key", "source_index"]:
        a[key], b[key] = b[key], a[key]
    line = order["statements"][index]["order"]
    line[:2] = line[1::-1]
    order["revision"]["control"] = (
        "Exchange the first two pitches. Preserve the resolution, duration, rhythm, dynamics, and pitch inventory."
    )
    mute = deepcopy(chart)
    mute["statements"].pop(index)
    mute["events"] = [e for e in mute["events"] if e.get("statement") != index]
    for e in mute["events"]:
        if e.get("statement", -1) > index:
            e["statement"] -= 1
    mute["revision"]["control"] = "Remove only this melodic answer."
    return (notes[0]["time"] + notes[-1]["time"] + notes[-1]["duration"]) / 2, {
        "swapped": order,
        "absent": mute,
    }


def test(
    brief,
    session,
    parent,
    models,
    out,
    kit=DEFAULT,
    fx_score=None,
    bank=STOCK,
    previous=None,
):
    original = load(parent / "composition.json")
    centre, scenarios = controls(original)
    folders = {"written": parent}
    out.mkdir(exist_ok=True, parents=True)
    for name, chart in scenarios.items():
        performance.validate(chart, load(brief))
        path = out / (name + ".json")
        save(path, chart)
        folder = out / name
        performance.render(brief, session, path, folder, fx_score, bank, previous, kit)
        folders[name] = folder
    from producer.audition import validate_takes

    validate_takes(brief, session, list(folders.items()), kit)
    net = Ears(models)
    report = {"centre": centre, "tests": {}}
    for name, folder in folders.items():
        path = folder / "mix.flac"
        rows = []
        for offset in (0, -1.5, 1.5):
            x, sr = sf.read(
                path,
                start=round((centre + offset - 15) * SR),
                frames=SR * 30,
                dtype="float32",
            )
            if len(x) != 30 * SR:
                raise ValueError("Incomplete passage")
            rows.append(dict(offset=offset, **net.hear(x, sr)))
        report["tests"][name] = {"sha256": digest(path), "observations": rows}
        print(name, [row["Musicality"] for row in rows], flush=True)
    save(out / "result.json", report)
    return report


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    for k in ("brief", "session", "parent", "models", "out"):
        a.add_argument(k, type=Path)
    p = a.parse_args()
    test(p.brief, p.session, p.parent, p.models, p.out)
