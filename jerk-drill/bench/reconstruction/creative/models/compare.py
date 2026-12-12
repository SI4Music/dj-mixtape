"""Compare timed label coverage and simultaneous pitch/chord estimates in two SheetSage2 decodes."""

import argparse
import itertools
import json
from pathlib import Path
from statistics import median


def read_lab(folder, name, start):
    rows = []
    for line in (folder / name).read_text().splitlines():
        if line.strip():
            a, b, value = line.split(maxsplit=2)
            rows.append((start + float(a), start + float(b), value))
    return rows


def chord_span(value):
    if ":" not in value:
        return None
    root, quality = value.split(":", 1)
    pitch_classes = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
    pitch = (pitch_classes[root[0]] + root.count("#") - root.count("b")) % 12
    if quality.startswith("min"):
        return pitch, "minor"
    if quality.startswith("maj"):
        return pitch, "major"
    return pitch, quality


def overlap(a, b, start, end):
    return max(0.0, min(a[1], b[1], end) - max(a[0], b[0], start))


def support(rows, start, end):
    intervals = sorted(
        (max(a, start), min(b, end)) for a, b, _ in rows if b > start and a < end
    )
    covered = 0.0
    cursor = start
    for a, b in intervals:
        covered += max(0.0, b - max(a, cursor))
        cursor = max(cursor, b)
    return covered


def pitch_class(value):
    return int(value) % 12


def register(rows, start, end):
    pitches = [int(p) for a, _, p in rows if start <= a < end]
    if not pitches:
        return None
    return {"min": min(pitches), "median": median(pitches), "max": max(pitches)}


def note_matches(first, second, start, end, tolerance=0.05):
    """Maximum one-to-one matches by pitch class within a fixed onset window."""
    bins = []
    counts = []
    for labels in (first, second):
        per_pitch = [[] for _ in range(12)]
        for attack, _, pitch in labels:
            if start <= attack < end:
                per_pitch[pitch_class(pitch)].append(attack)
        bins.append(per_pitch)
        counts.append(sum(map(len, per_pitch)))
    matches = 0
    for earlier, later in zip(*bins):
        i = j = 0
        while i < len(earlier) and j < len(later):
            delta = later[j] - earlier[i]
            if abs(delta) <= tolerance + 1e-9:
                matches += 1
                i += 1
                j += 1
            elif delta < 0:
                j += 1
            else:
                i += 1
    return {
        "reference_onsets": counts[0],
        "comparison_onsets": counts[1],
        "matched_onsets": matches,
        "f1": round(2 * matches / sum(counts), 4) if sum(counts) else None,
    }


def compare(first, second, start, end):
    covers = []
    annotations = []
    for folder in (first, second):
        receipt = json.loads((folder / "inference.json").read_text())
        t = receipt["absolute_start_s"]
        if not t <= start < end <= receipt["end_exclusive_s"]:
            raise ValueError("Both receipts must cover the complete requested interval")
        vocal = read_lab(folder, "melody_vocal.lab", t)
        instrumental = read_lab(folder, "melody_instrumental.lab", t)
        chords = [
            (a, b, v)
            for a, b, v in read_lab(folder, "chord.lab", t)
            if chord_span(v) is not None
        ]
        # The two decoded tracks used here have monophonic note/chord labels.
        # Stop if a supplied export would double-count overlaps in these comparisons.
        for labels in (vocal, chords, instrumental):
            if any(
                left[1] > right[0] + 1e-6 for left, right in itertools.pairwise(labels)
            ):
                raise ValueError("Expected one label at each instant on a part")
        covers.append(
            {
                "evidence": folder.name,
                "vocal_seconds": round(support(vocal, start, end), 3),
                "vocal_note_onsets": sum(start <= a < end for a, _, _ in vocal),
                "instrumental_melody_seconds": round(
                    support(instrumental, start, end), 3
                ),
                "instrumental_note_onsets": sum(
                    start <= a < end for a, _, _ in instrumental
                ),
                "instrumental_onset_midi": register(instrumental, start, end),
                "recognized_chord_seconds": round(support(chords, start, end), 3),
            }
        )
        annotations.append((vocal, chords, instrumental))
    t1, t2 = annotations
    scores = {}
    measures = (
        ("vocal_pitch_class", pitch_class),
        ("chord_root_quality", chord_span),
        ("instrumental_pitch_class", pitch_class),
    )
    for i, (name, normalize) in enumerate(measures):
        both = correct = 0.0
        for a in t1[i]:
            for b in t2[i]:
                duration = overlap(a, b, start, end)
                both += duration
                if normalize(a[2]) == normalize(b[2]):
                    correct += duration
        scores[name] = {
            "both_annotated_seconds": round(both, 3),
            "matching_seconds": round(correct, 3),
            "agreement_on_both": round(correct / both, 4) if both else None,
        }
    for name, part in (("vocal_pitch_class", 0), ("instrumental_pitch_class", 2)):
        scores[name]["same_octave_and_pitch_seconds"] = round(
            sum(
                overlap(a, b, start, end)
                for a in t1[part]
                for b in t2[part]
                if a[2] == b[2]
            ),
            3,
        )
    return {
        "start_s": start,
        "end_exclusive_s": end,
        "duration_s": end - start,
        "coverage": covers,
        "simultaneous_estimates": scores,
        "pitch_class_onsets_50ms": {
            "vocal": note_matches(t1[0], t2[0], start, end),
            "instrumental": note_matches(t1[2], t2[2], start, end),
        },
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("first", type=Path)
    p.add_argument("second", type=Path)
    p.add_argument("--start", required=True, type=float)
    p.add_argument("--end", required=True, type=float)
    args = p.parse_args()
    print(json.dumps(compare(args.first, args.second, args.start, args.end), indent=2))
