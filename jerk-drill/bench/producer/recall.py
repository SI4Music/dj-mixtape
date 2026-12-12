"""Repair the low-end regression on Reprise using the original-derived Skip bass and drums."""

import sys, argparse
from pathlib import Path
import numpy as np
from scipy.signal import butter, sosfiltfilt

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
from producer.source import read, save, SR, digest
from producer.search import write_audio, meter
from producer.revision import revise

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "production_review"))
from print_mix import master

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "reconstruction"))
from grade import features, compare


def repair(session, previous, release, dest):
    dest.mkdir(exist_ok=True, parents=True)
    old = read(session / "skip-drums.wav") + read(session / "skip-bass.wav")
    new = read(previous / "drums.wav") + read(previous / "sub.wav")
    # Subtract a zero-phase low pass from the difference. The old performance
    # supplies the low band, with no timing shift or full-band layer doubling.
    delta = new - old
    hp = delta - sosfiltfilt(butter(4, 245, fs=SR, output="sos"), delta, axis=0).astype(
        "float32"
    )
    music = read(previous / "accompaniment.wav") + read(previous / "returns.wav")
    vocal = read(previous / "lead.wav")
    assert np.array_equal(vocal, read(session / "lead.wav"))
    trial = master(old + 0.86 * hp + music + vocal)
    write_audio(dest / "recall.flac", trial)
    revise(dest / "recall.flac", release, dest)
    corrected = read(dest / "revision.wav")
    corrected *= min(1.0, 0.75 / np.max(abs(corrected)))
    write_audio(dest / "balance.flac", corrected)
    ref = features(read(release))
    results = {}
    for name, path in [
        ("skip", session / "skip.wav"),
        ("reprise", previous / "reprise.flac"),
        ("recall", dest / "recall.flac"),
        ("balance", dest / "balance.flac"),
    ]:
        scores = compare(features(read(path)), ref)
        results[name] = dict(**scores, **meter(path), sha256=digest(path))
        print(name, scores, flush=True)
    save(dest / "review.json", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for k in ("session", "previous", "release", "dest"):
        p.add_argument("--" + k, type=Path, required=True)
    a = p.parse_args()
    repair(a.session, a.previous, a.release, a.dest)
