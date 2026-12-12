"""Use the frozen release grader, including its independent 50 ms attack detector."""

import sys, csv, argparse
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "reconstruction"))
from grade import features, read, compare


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("audio", "revised", "results", "skip", "reprise"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    with a.results.open("w") as f:
        w = None
        for path in sorted(a.audio.glob("*/full/target.mp3")):
            key = path.parent.parent.name
            ref = features(read(path))
            items = {
                "original_print": path.with_name("reconstruction.mp3"),
                "revision": a.revised / key / "revision.wav",
            }
            if key == "db-731eb26433":
                items.update(skip=a.skip, reprise=a.reprise)
            for name, source in items.items():
                grade = compare(features(read(source)), ref)
                if w is None:
                    w = csv.DictWriter(f, fieldnames=["case_id", "take", *grade])
                    w.writeheader()
                w.writerow(dict(case_id=key, take=name, **grade))
                f.flush()
                print(key, name, *grade.values(), flush=True)


if __name__ == "__main__":
    main()
