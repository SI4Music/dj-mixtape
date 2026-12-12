"""Locate low drum attacks and measure how the separated bass moves around them."""
import argparse
import csv
from pathlib import Path

import numpy as np
import soundfile as sf
from scipy.ndimage import gaussian_filter1d
from scipy.signal import butter, find_peaks, sosfilt


def envelope(audio, rate, band, hop):
    filtered = sosfilt(butter(3, band, fs=rate, btype="bandpass", output="sos"), audio, axis=0)
    blocks = filtered[:len(filtered) // hop * hop].reshape(-1, hop, audio.shape[1])
    return gaussian_filter1d(np.mean(blocks ** 2, axis=(1, 2)), 1)


def attacks(folder):
    mix, rate = sf.read(folder / "source.wav", always_2d=True)
    drums = mix.copy()
    for role in ("vocals", "other", "bass"):
        stem, sr = sf.read(folder / "separated" / (role + ".wav"), always_2d=True)
        if stem.shape != mix.shape or sr != rate:
            raise ValueError(f"Misaligned {role} stem in {folder}")
        drums -= stem
        if role == "bass":
            bass = stem
    hop = round(.01 * rate)
    frame = hop / rate
    power = envelope(drums, rate, (45, 170), hop)
    bass_power = envelope(bass, rate, (35, 130), hop)
    # Square-root power reduces the influence of a single exceptionally loud kick.
    level = np.sqrt(power)
    scale = np.percentile(level, 95) - np.percentile(level, 10)
    output = {"duration_s": round(len(mix) / rate, 3)}
    if scale < 1e-6:
        return {**output, "event_count": 0, "strict_event_count": 0}
    for fraction, key in ((.30, "event_count"), (.45, "strict_event_count")):
        peaks, _ = find_peaks(level, distance=round(.1 / frame), prominence=fraction * scale)
        peaks = peaks[(peaks >= 8) & (peaks < len(level)-6)]
        output[key] = len(peaks)
        if key == "event_count" and len(peaks) >= 3:
            spaces = np.diff(peaks) * frame
            steps = []
            for peak in peaks:
                before = np.mean(bass_power[peak-7:peak-2])
                after = np.mean(bass_power[peak+1:peak+6])
                if max(before, after) > 1e-10:
                    steps.append(10*np.log10((after+1e-10)/(before+1e-10)))
            output.update(median_interval_s=round(float(np.median(spaces)), 3),
                          longest_interval_s=round(float(spaces.max()), 3),
                          low_drum_peaks_s=" | ".join(f"{p*frame:.2f}" for p in peaks))
            if steps:
                output["median_bass_change_db"] = round(float(np.median(steps)), 3)
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("vocal_run", type=Path, help="Completed vocal_review.py work directory")
    p.add_argument("out", type=Path)
    args = p.parse_args()
    with (args.vocal_run / "vocal.csv").open() as f:
        songs = list(csv.DictReader(f))
    rows = []
    for song in songs:
        for role in ("candidate", "reference"):
            folder = args.vocal_run / (song["case_id"] + "-" + role)
            rows.append({"case_id": song["case_id"], "song": song["song"], "role": role, **attacks(folder)})
    fields = list(dict.fromkeys(k for row in rows for k in row))
    if fields:
        with args.out.open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)


if __name__ == "__main__":
    main()
