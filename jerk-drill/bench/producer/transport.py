"""A clock and harmony stress test. This does not evaluate isolated vocals or full songs."""

from pathlib import Path
import csv, sys, argparse, subprocess, hashlib
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.source import SR, F, harmony, filt, load
from producer.sound import rhythm, blend
from producer.score import notes
from producer.bank import catalog, DEFAULT, palettes, samples


def test(row, original, kit):
    bpm = float(row["source_bpm_estimate"])
    offset = float(row["source_start_s"])
    edge = np.rint(np.arange(9) * SR * 240 / bpm).astype(int)
    x = None
    result = dict(
        case_id=row["case_id"],
        split=row["split"],
        bpm=bpm,
        audio="clock only",
        cue_s=offset,
        sha256="",
        duration_s=round(edge[-1] / SR, 5),
        root_estimates="",
        residual_ratio="",
        gain_null_residual="",
        changed="",
        print_sha256="",
    )
    if original:
        raw = subprocess.check_output(
            [
                "ffmpeg",
                "-v",
                "error",
                "-ss",
                str(offset),
                "-i",
                str(original),
                "-t",
                str(edge[-1] / SR + 0.01),
                "-ar",
                str(SR),
                "-ac",
                "1",
                "-f",
                "f32le",
                "pipe:1",
            ]
        )
        if len(raw) // 4 >= edge[-1]:
            x = np.frombuffer(raw, F)[: edge[-1]]
            result.update(
                audio="stereo source folded to mono",
                sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
            )
    bars = []
    for i, (l, r) in enumerate(zip(edge, edge[1:])):
        if x is not None:
            root, third, _ = harmony(x[l:r], filt(x[l:r], 140))
        else:
            root, third = None, None
        bars.append(
            dict(
                root=root,
                third=third,
                start=l / SR,
                end=r / SR,
                voice=[0] * 16,
                section="hook",
                energy=0.64,
                phrase=i,
                visit=1,
            )
        )
    if x is not None:
        result["root_estimates"] = sum(b["root"] is not None for b in bars)

    # Render the isolated rhythm bus. No raw mixture is passed off as a separated vocal.
    def take(groove, style):
        events = notes(dict(bars=bars), groove, style)
        parts = rhythm(events, kit, edge[-1])
        w = blend(np.zeros((edge[-1], 2), F), parts)
        if not np.isfinite(w).all() or np.max(abs(w)) >= 1:
            raise ValueError("Non-finite or clipped trial")
        return w

    def residual(a, b):
        gain = (a * b).sum(dtype=float) / (a * a).sum(dtype=float)
        return np.linalg.norm(b - a * gain) / max(0.0001, np.linalg.norm(b))

    a = take("swing", "punch")
    b = take("cut", "late")
    r = float(residual(a, b))
    same = float(residual(a, a * 0.5))
    result.update(
        residual_ratio=round(r, 6),
        gain_null_residual=round(same, 7),
        changed=r > 0.1 and same < 1e-6,
        print_sha256=hashlib.sha256(a.tobytes() + b.tobytes()).hexdigest(),
    )
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest",
        type=Path,
        help="JSON object of case IDs to optional local source files",
    )
    p.add_argument("--results", required=True, type=Path)
    a = p.parse_args()
    paths = load(a.manifest) if a.manifest else {}
    base = Path(__file__).resolve().parent.parent / "results" / "runs.csv"
    kit = samples(DEFAULT, palettes(catalog(DEFAULT), 0.17)[0])
    with a.results.open("w") as f:
        w = None
        for row in csv.DictReader(base.open()):
            if row["render_status"] != "rendered":
                continue
            key = row["case_id"]
            d = test(row, Path(paths[key]) if paths.get(key) else None, kit)
            if w is None:
                w = csv.DictWriter(f, fieldnames=list(d))
                w.writeheader()
            w.writerow(d)
            f.flush()


if __name__ == "__main__":
    main()
