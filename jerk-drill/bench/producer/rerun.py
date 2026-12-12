"""Recheck every available aligned full-length previous print, keeping failures visible."""

import argparse, csv, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.revision import revise
from producer.source import load, digest


def run(audio, output, csv_path):
    with csv_path.open("w") as f:
        rows = list(
            csv.DictReader(
                (
                    Path(__file__).resolve().parent.parent
                    / "reconstruction/results/coverage.csv"
                ).open()
            )
        )
        writer = None
        for case in rows:
            if case["status"] != "paired audio":
                continue
            key = case["case_id"]
            base = audio / key / "full"
            dest = output / key
            src, ref = base / "reconstruction.mp3", base / "target.mp3"
            g = load(dest / "grade.json") if (dest / "grade.json").exists() else {}
            if (
                g.get("source") != digest(src)
                or g.get("reference") != digest(ref)
                or not (dest / "revision.wav").exists()
                or digest(dest / "revision.wav") != g["export_sha256"]
            ):
                g = revise(src, ref, dest)
            row = dict(
                case_id=key,
                genre=case["source_genre"],
                archive_split=case["split"],
                strength=g["selected"],
            )
            for k in ("before", "after"):
                row.update({k + "_" + j: v for j, v in g[k].items()})
            for k in ("source", "reference", "export_sha256"):
                row[k] = g[k]
            if writer is None:
                writer = csv.DictWriter(f, fieldnames=list(row))
                writer.writeheader()
            writer.writerow(row)
            f.flush()
            print(
                key,
                g["selected"],
                g["before"]["spectrum_db"],
                g["after"]["spectrum_db"],
                flush=True,
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for key in ("audio", "output", "results"):
        p.add_argument("--" + key, type=Path, required=True)
    a = p.parse_args()
    run(a.audio, a.output, a.results)
