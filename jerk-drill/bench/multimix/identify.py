"""Audio-only closed-set composition retrieval with wrong-song and time-shuffle controls."""

import argparse
import json
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

import librosa
import numpy as np

from compare import DATA, ROOT, read, save

SR = 22050
HOP = 2048
RATES = (0.75, 0.85, 0.925, 1.0, 1.075, 1.15, 1.25, 1.4, 1.55)


def chroma(path):
    # File names, ratings, channel and song labels do not enter the ranker.
    signal, _ = librosa.load(path, sr=SR, mono=True)
    x = librosa.feature.chroma_cens(
        y=signal,
        sr=SR,
        hop_length=HOP,
        fmin=librosa.note_to_hz("C2"),
        n_octaves=6,
        win_len_smooth=9,
    ).T
    x = x - x.mean(axis=1, keepdims=True)
    return x / np.maximum(np.linalg.norm(x, axis=1, keepdims=True), 1e-7)


def vectors(x, starts, speed=1.0):
    times = starts[:, None] + np.arange(24)[None, :] * 0.5 * speed
    idx = np.minimum(len(x) - 1, np.rint(times * SR / HOP).astype(int))
    return x[idx]


def reference(x):
    starts = np.arange(0, len(x) * HOP / SR - 12, 0.5)
    return vectors(x, starts).reshape(len(starts), -1).T.copy()


def scorers(query):
    starts = np.arange(0, len(query) * HOP / SR - 12 * max(RATES), 6.0)
    q = np.array([vectors(query, starts, rate) for rate in RATES])
    return np.array([np.roll(q, s, axis=3) for s in range(-6, 6)], np.float32), starts


def alignment(q, starts, ref):
    # A single speed and transposition must explain the entire query.
    sim = (q.reshape(-1, 288) @ ref / 24).reshape(*q.shape[:3], -1)
    best = sim.max(axis=3)
    table = np.median(best, axis=2)
    i, j = np.unravel_index(np.argmax(table), table.shape)
    k = int(np.argmax(best[i, j]))
    return {
        "score": round(float(table[i, j]), 6),
        "query_start_s": float(starts[k]),
        "reference_start_s": 0.5 * int(np.argmax(sim[i, j, k])),
        "query_to_reference_semitones": int(i) - 6,
        "query_seconds_per_reference_second": RATES[j],
    }


def run(originals, editions, out):
    out.mkdir(exist_ok=True, parents=True)
    rng = np.random.default_rng(1249)
    gallery = {}
    hashes = {}
    for r in read(DATA / "originals.csv"):
        if r["available"] != "1":
            continue
        path = originals / (r["id"] + ".mp3")
        print("Gallery", r["id"], flush=True)
        hashes[r["case_id"]] = sha256(path.read_bytes()).hexdigest()
        x = chroma(path)
        gallery[r["case_id"]] = (reference(x), reference(rng.permutation(x, axis=0)))
    scores = []
    ranks = []
    for e in read(DATA / "editions.csv"):
        work = e["case_id"]
        if e["status"] != "ready" or work not in gallery:
            continue
        path = editions / (e["edition"] + ".mp3")
        digest = sha256(path.read_bytes()).hexdigest()
        assert digest not in hashes.values()
        q, starts = scorers(chroma(path))
        matches = []
        for sid, (ref, shuffled) in gallery.items():
            a = alignment(q, starts, ref)
            b = alignment(q, starts, shuffled)
            matches.append(
                dict(query=e["edition"], candidate=sid, **a, shuffled=b["score"])
            )
        scores.extend(matches)
        rank = sorted(matches, key=lambda z: (-z["score"], z["candidate"]))
        perm = sorted(matches, key=lambda z: (-z["shuffled"], z["candidate"]))
        pos = next(i for i, v in enumerate(rank, 1) if v["candidate"] == work)
        rows = [v for v in rank if v["candidate"] != work]
        row = {
            "edition": e["edition"],
            "case_id": work,
            "rank": pos,
            "top_work": rank[0]["candidate"],
            "score": rank[pos - 1]["score"],
            "best_wrong": rows[0]["score"],
            "shuffled_top": perm[0]["candidate"],
            "sha256": digest,
        }
        ranks.append(row)
        print(row["edition"], pos, row["score"], row["best_wrong"], flush=True)
    save(out / "retrieval-scores.csv", scores)
    save(out / "retrieval.csv", ranks)
    groups = defaultdict(list)
    for r in ranks:
        groups[r["case_id"]].append(r)

    def macro(fn):
        return round(
            float(
                np.mean([np.mean([fn(v) for v in rows]) for rows in groups.values()])
            ),
            5,
        )

    receipt = {
        "gallery_sha256": hashes,
        "closed_set_queries": len(ranks),
        "works": len(groups),
        "top1": sum(v["rank"] == 1 for v in ranks),
        "macro_top1": macro(lambda r: r["rank"] == 1),
        "macro_mrr": macro(lambda r: 1 / r["rank"]),
        "macro_shuffled_top1": macro(lambda r: r["shuffled_top"] == r["case_id"]),
        "chance": 1 / len(gallery),
    }
    (out / "retrieval.json").write_text(json.dumps(receipt, indent=2) + "\n")
    print(receipt)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("originals", type=Path)
    ap.add_argument("editions", type=Path)
    ap.add_argument("--out", type=Path, default=ROOT / "results")
    args = ap.parse_args()
    run(args.originals, args.editions, args.out)
