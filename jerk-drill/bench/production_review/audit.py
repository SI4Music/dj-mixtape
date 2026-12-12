"""Audit the actual benchmark drum extractor, its control and the previous audio delta."""
from pathlib import Path
import argparse
import csv
import json
import sys
import mido
import numpy as np
from scipy.io import wavfile
from scipy.signal import find_peaks

HERE = Path(__file__).resolve().parent
RECON = HERE.parent / "reconstruction"
sys.path.insert(0, str(RECON))
sys.path.insert(0, str(RECON / "research"))
from transcribe import extract_drums
from audio_common import table, match, decode

MIDI = {
    "kick": {35, 36},
    "snare": {37, 38, 40},
    "hat": {22, 26, 42, 44, 46},
}


def actual_notes(path):
    t = 0
    rows = {name: [] for name in MIDI}
    for msg in mido.MidiFile(path):
        t += msg.time
        if msg.type == "note_on" and msg.velocity:
            for name, accepted in MIDI.items():
                if msg.note in accepted:
                    rows[name].append(t)
    return {k: np.array(v) for k, v in rows.items()}


def paired(query, candidates, tol=.02):
    candidates = np.array(candidates)
    if not len(candidates):
        return np.zeros(len(query), dtype=bool)
    ix = np.searchsorted(candidates, query)
    return np.minimum(abs(query - candidates[np.maximum(0, ix-1)]),
                      abs(query - candidates[np.minimum(ix, len(candidates)-1)])) <= tol


def times(hits):
    return {k: np.array([t for t,v in vals]) for k,vals in hits.items()}


def test_gmd(corpus, out):
    data = json.loads((corpus / "manifest.json").read_text())
    rows = []
    for row in data["episodes"]:
        if row["role"] != "test":
            continue
        folder = corpus / row["local_id"]
        pcm = decode(folder / "kit.wav")
        gold = actual_notes(folder / "events.mid")
        before = times(extract_drums(pcm)[0])
        for role in gold:
            sel = lambda x: x[(x>=.10) & (x<len(pcm)/44100-.10)]
            expected, observed = sel(gold[role]), sel(before[role])
            for ms in [20, 50]:
                m = match(expected, observed, ms / 1000)
                rows.append(dict(id=row["id"], drum=role, ms=ms, truth=len(expected),
                                 estimated=len(observed), closest_other_hits=int(sum(~paired(observed, expected, ms/1000) &
                                 paired(observed, np.sort(np.concatenate([v for k,v in gold.items() if k != role])), ms/1000))), **m))
    table(out / "midi-check.csv", rows)


def analyse_scores(scores, out):
    names = {r["case_id"]:r["song"] for r in csv.DictReader((RECON/"results/full-recordings.csv").open())}
    rows = []
    for f in sorted(scores.glob("*/arrangement.json")):
        score = json.loads(f.read_text())
        d = times(score["drums"])
        k, s, h = d["kick"],d["snare"],d["hat"]
        rows.append(dict(case_id=score["case_id"], song=names[score["case_id"]],
                         kicks=len(k), snares=len(s), hats=len(h),
                         kick_with_snare_20ms=int(sum(paired(k,s))),
                         kick_with_all_three_20ms=int(sum(paired(k,s)&paired(k,h))),
                         simultaneous_share=round(float(np.mean(paired(k,s)&paired(k,h))),4) if len(k) else None,
                         bass_notes=len(score["bass_notes"]), tones=len(score["harmony_notes"])))
    table(out / "archived-scores.csv",rows)


def edits(old, new, out):
    base, revised = decode(old), decode(new)
    assert base.shape == revised.shape
    rows = []
    for start, end in [(0,len(base)/44100),(19.636,37.09),(54.545,72),(98.18,109.09),(109.09,126.545),(144,161.455),(176.727,194.18)]:
        x,y = [a[round(start*44100):round(end*44100)] for a in (base, revised)]
        changed = np.any(x!=y, axis=1)
        energy = np.sum((x-y).astype(float)**2)/np.sum(x.astype(float)**2)
        rows.append(dict(start=round(start,4), end=round(end,4), frames=len(x), identical=int(sum(~changed)),
                         identical_seconds=round(float(sum(~changed)/44100),3), fraction_unchanged=round(float((~changed).mean()),4),
                         change_to_previous_db=round(10*np.log10(max(energy,1e-15)),2)))
    table(out / "printed-delta.csv",rows)


if __name__ == "__main__":
    p=argparse.ArgumentParser(description=__doc__)
    for key in ("corpus","scores","previous","glass","out"):
        p.add_argument("--"+key, required=True, type=Path)
    a=p.parse_args()
    a.out.mkdir(exist_ok=True,parents=True)
    analyse_scores(a.scores,a.out)
    edits(a.previous,a.glass,a.out)
    test_gmd(a.corpus,a.out)
