"""Frozen interval predictions on cued pitches from Omigie et al. 2012, experiment 2."""

import io
import sys
import zipfile
from collections import defaultdict

import mido
import numpy as np
from scipy.stats import spearmanr

# isort: split
from common import verify, write

# isort: split
from producer import memory


def run(folder):
    with zipfile.ZipFile(verify(folder, "expect.zip")) as z:
        root = z.namelist()[0] + "data/OmigieEtAl2012/"
        data = z.read(root + "expt2_explicit.dat").decode().splitlines()
        files = {
            s.split("/")[-1][:-4]: s
            for s in z.namelist()
            if "expt2_explicit/" in s and s.endswith(".mid")
        }
        melodies = {
            k: [
                e.note
                for e in mido.MidiFile(file=io.BytesIO(z.read(f)))
                if e.type == "note_on" and e.velocity > 0
            ]
            for k, f in files.items()
        }
        responses = defaultdict(list)
        scores = {}
        ids = defaultdict(set)
        for line in data[1:]:
            r = line.split()
            # Each data row begins with a row number omitted from the source header.
            assert len(r) == 27 and r[24] == "1"
            key = r[2], int(r[3]) - 1
            notes = melodies[key[0]]
            i = key[1]
            assert notes[i] == int(r[7])
            for group in ["all", r[-1]]:
                ids[group].add(r[-2])
                responses[group, key].append(int(r[9]))
            p = memory.prior(notes[:i])
            vals = [
                abs(notes[i] - notes[i - 1]),
                -np.log2(p[int(np.clip(notes[i] - notes[i - 1], -12, 12)) + 12]),
                float(r[22]),
            ]
            if key in scores:
                assert np.allclose(vals, scores[key])
            scores[key] = vals
    groups = sorted({k[0] for k in scores})
    report = {
        "items": len(scores),
        "melodies": len(groups),
        "responses": len(data) - 1,
        "groups": {},
    }
    samples = list(scores.keys())
    gen = np.random.default_rng(571)
    indices = [np.flatnonzero([m == k for m, _ in samples]) for k in groups]
    resampled = [
        np.concatenate([indices[i] for i in bag])
        for bag in gen.integers(0, len(groups), (2000, len(groups)))
    ]
    for group in ids:
        y = np.array([np.mean(responses[group, k]) for k in samples])
        x = np.array([scores[k] for k in samples])
        a = np.column_stack([x, y])
        corr = lambda m: spearmanr(m).statistic[:-1, -1]
        base = corr(a)
        boot = np.stack([corr(a[t]) for t in resampled])

        def ci(obs, b):
            return np.round([obs, *np.quantile(b, [0.025, 0.975])], 5).tolist()

        report["groups"][group] = {
            "listeners": len(ids[group]),
            **{
                k: ci(base[i], boot[:, i])
                for i, k in enumerate(
                    ["distance", "pop_prior", "published_probability_bits"]
                )
            },
            "pop_minus_distance": ci(base[1] - base[0], boot[:, 1] - boot[:, 0]),
        }
    return report


if __name__ == "__main__":
    write(sys.argv[2], run(sys.argv[1]))
