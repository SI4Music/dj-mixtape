"""Challenge whole-mix FX proxies against directional tags in the recovered MED archive."""

import argparse
import hashlib
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.signal import butter, find_peaks, sosfilt

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "multimix"))
from acoustic import dump, read_med
from compare import keyed, read


def features(path, base):
    if hashlib.sha256(path.read_bytes()).hexdigest() != base["sha256"]:
        raise ValueError("Recording differs from the pinned MED features")
    x, s = sf.read(path, always_2d=True, dtype="float32")
    z = sosfilt(butter(3, [800, 6200], fs=s, btype="bandpass", output="sos"), x, axis=0)
    step = round(0.01 * s)
    energy = (z[: len(z) // step * step].reshape(-1, step, 2) ** 2).mean(axis=(1, 2))
    db = 10 * np.log10(energy + 1.0e-13)
    peaks = find_peaks(db, distance=30, prominence=6, height=np.percentile(db, 70))[0]
    # A larger value indicates more sustained energy. This includes all notes and drums.
    tail = [np.median(db[t + 9 : t + 21]) - db[t] for t in peaks if t + 21 <= len(db)]
    if len(tail) < 3:
        raise ValueError("Insufficient level peaks")
    return {
        "recording": base["recording"],
        "peaks": len(tail),
        "persistence_db": round(float(np.median(tail)), 6),
        "side_pct": round(100 - float(base["mid_pct"]), 6),
        "presence_db": base["presence_db"],
        "mid_pct": base["mid_pct"],
    }


def benchmark(archive, table, out):
    summaries = {}
    items = []
    for attr, metrics in [
        ("vocal/reverb", ["persistence_db", "side_pct"]),
        ("general/reverb", ["persistence_db", "side_pct"]),
        ("vocal/level", ["presence_db", "mid_pct"]),
    ]:
        artist = {}
        scores = defaultdict(list)
        label_count = 0
        for song in archive["songs"]:
            s = song["song_id"]
            artist[s] = song["artist"] or "unknown"
            readings = defaultdict(lambda: defaultdict(set))
            for mix in song["mixes"]:
                for e in mix["evaluations"]:
                    panel = e["participant_id"]
                    if (
                        re.sub("_(?:[0-9]{4}|unknown)$", "", panel).lower()
                        == mix["mix_code"].lower()
                    ):
                        continue
                    tags = set((e["tags"] or "").split(", "))
                    for label in ("high", "low"):
                        if attr + "=" + label in tags:
                            readings[panel][mix["mix_id"]].add(label)
            for observations in readings.values():
                high = [k for k, v in observations.items() if v == {"high"}]
                low = [k for k, v in observations.items() if v == {"low"}]
                label_count += len(high) + len(low)
                if not high or not low:
                    continue
                for metric in metrics:
                    diff = [
                        float(table[h][metric]) - float(table[l][metric])
                        for h in high
                        for l in low
                    ]
                    scores[s, metric].append(
                        (float((0.5 + 0.5 * np.sign(diff)).mean()), len(diff))
                    )
        for metric in metrics:
            rows = []
            for (sid, m), group in scores.items():
                if m != metric:
                    continue
                rows.append(
                    {
                        "tag": attr,
                        "metric": m,
                        "song_id": sid,
                        "artist": artist[sid],
                        "panels": len(group),
                        "pairs": sum(n for a, n in group),
                        "directional_agreement": round(
                            float(np.mean([a for a, n in group])), 7
                        ),
                    }
                )
            vals = np.array([r["directional_agreement"] for r in rows])
            labels = sorted({r["artist"] for r in rows})
            g = np.array([[r["artist"] == a for r in rows] for a in labels], float)
            idx = np.random.default_rng(1209).integers(len(g), size=(5000, len(g)))
            boot = (g @ vals)[idx].sum(1) / g.sum(1)[idx].sum(1)
            summaries[attr + " " + metric] = {
                "eligible_directional_tags": label_count,
                "works": len(rows),
                "artists": len(g),
                "pairs": sum(r["pairs"] for r in rows),
                "song_mean": round(float(vals.mean()), 5),
                "artist_95": [
                    round(float(v), 5) for v in np.percentile(boot, [2.5, 97.5])
                ],
            }
            items.extend(rows)
    dump(out / "med-tags-by-work.csv", items)
    (out / "med-tags.json").write_text(json.dumps(summaries, indent=2) + "\n")
    print(json.dumps(summaries))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ratings", type=Path)
    p.add_argument("--audio", type=Path)
    p.add_argument("--out", type=Path, default=ROOT / "results")
    args = p.parse_args()
    args.out.mkdir(exist_ok=True, parents=True)
    d = read_med(args.ratings)
    if args.audio:
        refs = keyed(read(ROOT.parent / "multimix/data/med-features.csv"), "recording")
        data = [
            features(
                args.audio / song["song_id"] / Path(m["audio_path"]).name,
                refs[m["mix_id"]],
            )
            for song in d["songs"]
            for m in song["mixes"]
        ]
        dump(args.out / "med-effects.csv", data)
    else:
        data = read(ROOT / "results/med-effects.csv")
    benchmark(d, keyed(data, "recording"), args.out)
