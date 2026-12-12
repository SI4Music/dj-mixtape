"""Fit a lightweight trajectory model and assess it with artist-disjoint predictions."""

import argparse
import csv
import hashlib
import io
import sys
import zipfile
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy import ndimage

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parents[1] / "scripts"))
from producer import trajectory as tr
from producer.source import digest, save

PINS = {
    "DEAM_Annotations.zip": "809b0feb4ba6196c1eda9b2b7b33b892b11fa71457cfceb0d47e832ed1a5f15f",
    "DEAM_audio.zip": "e2814325f573ade8caebc697f0efcfdf7207142b737d72558a416117ca591353",
    "metadata.zip": "3d1d5ab42e852803a770f2cfbd685c6b464e1ebe76f26b0e10954597902b90f8",
}


def collect(folder, cache):
    cache.mkdir(exist_ok=True, parents=True)
    for name, sha in PINS.items():
        if digest(folder / name) != sha:
            raise ValueError("Unexpected DEAM archive " + name)
    with zipfile.ZipFile(folder / "metadata.zip") as z:
        artist = {
            int(r["id"]): r["artist"].strip().casefold()
            for r in csv.DictReader(
                io.TextIOWrapper(
                    z.open("metadata/metadata_2015.csv"), encoding="latin1"
                )
            )
        }
    with zipfile.ZipFile(folder / "DEAM_Annotations.zip") as z:
        ann = []
        for axis in ("arousal", "valence"):
            f = next(
                n
                for n in z.namelist()
                if "averaged" in n and n.endswith("/" + axis + ".csv")
            )
            rows = csv.reader(io.TextIOWrapper(z.open(f)))
            assert next(rows)[1:3] == ["sample_15000ms", "sample_15500ms"]
            ann.append(
                {int(r[0]): np.array(r[1:], float) for r in rows if int(r[0]) in artist}
            )
    data = []
    with zipfile.ZipFile(folder / "DEAM_audio.zip") as z:
        for i, group in artist.items():
            raw = z.read(f"MEMD_audio/{i}.mp3")
            key = hashlib.sha256(raw + digest(Path(tr.__file__)).encode()).hexdigest()
            f = cache / (key + ".npy")
            if not f.exists():
                y, sr = sf.read(io.BytesIO(raw), dtype="float32")
                np.save(f, tr.features(y, sr))
            x = np.load(f, allow_pickle=False)
            n = min(len(x) - 25, *[len(a[i]) for a in ann])
            # 15 s first annotation and fixed 2.5 s response lag.
            obs = np.stack([a[i][:n] for a in ann], 1)
            mask = np.isfinite(obs).all(1)
            v = obs[mask]
            v = (v - v.mean(0)) / np.maximum(1e-6, v.std(0))
            data.append(
                (
                    i,
                    group,
                    tr.design(x)[25 : 25 + n][mask],
                    v,
                    ndimage.gaussian_filter1d(x[:, 0], 3)[25 : 25 + n][mask],
                )
            )
    assert len(data) == 58
    return data


def corr(a, b):
    if min(np.std(a), np.std(b)) < 1e-9:
        return 0.0
    a, b = a - np.mean(a), b - np.mean(b)
    return float(a @ b / (np.linalg.norm(a) * np.linalg.norm(b)))


def test(data, out):
    # Equal track weight and a fixed ridge penalty. No search over shift, features or alpha.
    def fit(held):
        songs = [(x, y) for _, g, x, y, _ in data if g != held]
        return np.linalg.solve(
            sum(x.T @ x / len(y) for x, y in songs)
            + len(songs) * 0.12 * np.eye(songs[0][0].shape[1]),
            sum(x.T @ y / len(y) for x, y in songs),
        )

    rows = []
    for i, g, x, y, level in data:
        pred = x @ fit(g)
        r = {
            "song": i,
            "artist": hashlib.sha256(g.encode()).hexdigest()[:12],
            "frames": len(y),
        }
        for j, axis in enumerate(("arousal", "valence")):
            z = y[:, j]
            p = pred[:, j]

            def diff(a):
                return a[12:] - a[:-12]

            indices = np.round(np.array([0.17, 0.50, 0.80]) * (len(z) - 1)).astype(int)
            sparse = np.interp(np.arange(len(z)), indices, p[indices])
            for key, v in {
                "model": p,
                "level": level,
                "shift": np.roll(p, len(z) // 2),
                "sparse": sparse,
            }.items():
                r[axis + "_" + key] = round(corr(z, v), 6)
                r[axis + "_change_" + key] = round(corr(diff(z), diff(v)), 6)
            # Select from matched-level pairs 10 s or more apart with a detectable annotation contrast.
            a, b = np.triu_indices(len(z), 20)
            keep = (np.abs(level[a] - level[b]) <= 1) & (np.abs(z[a] - z[b]) >= 0.5)
            a, b = a[keep], b[keep]
            r[axis + "_pairs"] = len(a)
            for key, v in {"model": p, "level": level}.items():
                r[axis + "_matched_" + key] = (
                    round(
                        float(
                            np.mean(0.5 + 0.5 * np.sign((z[a] - z[b]) * (v[a] - v[b])))
                        ),
                        6,
                    )
                    if len(a)
                    else None
                )
        rows.append(r)
    out.mkdir(exist_ok=True, parents=True)
    with (out / "deam.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    result = {
        "songs": len(rows),
        "artists": len({r["artist"] for r in rows}),
        "frames": sum(r["frames"] for r in rows),
    }
    for k in list(rows[0])[3:]:
        if k.endswith("pairs"):
            continue
        sample = [r for r in rows if r[k] is not None]
        groups = np.array([r["artist"] for r in sample])
        a = np.array([r[k] for r in sample])
        m = np.array([groups == j for j in sorted(set(groups))], float)
        draw = np.random.default_rng(1124).integers(len(m), size=(5000, len(m)))
        b = (m @ a)[draw].sum(1) / m.sum(1)[draw].sum(1)
        result[k] = {
            "n": len(a),
            "mean": round(float(a.mean()), 5),
            "median": round(float(np.median(a)), 5),
            "interval": np.percentile(b, [2.5, 97.5]).round(5).tolist(),
        }
    save(out / "deam.json", result)
    save(
        out / "activation.json",
        {
            "schema": "drill-trajectory-1",
            "features": tr.NAMES,
            "arousal": fit(None)[:, 0].round(9).tolist(),
            "source": "Soleymani, Aljanaki and Yang, DEAM 2015 full songs, CC BY-NC. Noncommercial research only.",
            "lag_seconds": 2.5,
        },
    )
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    for name in ("data", "cache", "output"):
        ap.add_argument(name, type=Path)
    a = ap.parse_args()
    print(test(collect(a.data, a.cache), a.output))
