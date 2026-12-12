"""Describe phrase entries on the release beat grid and measure their contrast."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy.signal import butter, sosfilt

FRAME_RATE = 100
SR = 22000


def decode(path, sr, channels):
    result = subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-ar", str(sr), "-ac", str(channels), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(result.stdout, "<f4").reshape(-1, channels)


def band_frames(audio):
    x = np.pad(audio, ((0, -len(audio) % (SR // FRAME_RATE)), (0, 0)))
    mid, side = .5 * (x[:, 0] + x[:, 1]), .5 * (x[:, 0] - x[:, 1])
    result = {}
    for name, source, bounds in (("low",mid,(42,170)), ("mid",mid,(200,3000)), ("air",mid,(3500,9500)), ("side",side,(900,8500))):
        filtered = sosfilt(butter(3, bounds, btype="bandpass", fs=SR, output="sos"), source)
        result[name] = np.mean(filtered.reshape(-1, SR // FRAME_RATE) ** 2, axis=1)
    return result


def dbmean(values, start, end):
    left, right = max(0, round(FRAME_RATE * start)), min(len(values), round(FRAME_RATE * end))
    return float(10 * np.log10(max(1e-10, np.mean(values[left:max(left+1, right)]))))


def contrast(power, time, beat):
    return {k: dbmean(x, time+.05*beat,time+.73*beat) - dbmean(x,time-.66*beat,time-.075*beat) for k, x in power.items()}


def chord_at(song, t):
    return next((label for a, b, label in song["chords"] if a <= t < b), "N")


def make_map(release, previous, rn, pn):
    downbeats = np.array([t for t, n in rn["beats"] if n == 1])
    beats = np.array([t for t, _ in rn["beats"]])
    seconds = len(release["low"]) / FRAME_RATE
    rows = []
    for idx, t in enumerate(downbeats):
        if t < 2 or t > seconds-2:
            continue
        near = beats[np.abs(beats-t)<2.5]
        beat = float(np.median(np.diff(near)))
        ref, old = contrast(release, t, beat), contrast(previous, t, beat)
        # Two bars on either side make this index sensitive to texture and section changes.
        texture = np.mean([min(20,abs(dbmean(signal,t,t+beat*8)-dbmean(signal,t-beat*8,t))) for signal in release.values()])
        rows.append(dict(bar=idx+1, at=round(t,3), beat=round(beat,3), change_db=round(float(texture),2),
                         low_ref=round(ref["low"],2),low_previous=round(old["low"],2),low_missing=round(ref["low"]-old["low"],2),
                         air_ref=round(ref["air"],2),air_previous=round(old["air"],2),air_missing=round(ref["air"]-old["air"],2),
                         chord_ref=chord_at(rn,t+.6*beat),chord_previous=chord_at(pn,t+.6*beat),
                         bar_activation=rn["downbeat_strength"][idx]))
    return rows


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ("release","previous","analysis","out"):
        p.add_argument("--"+name, required=True, type=Path)
    a=p.parse_args()
    rn=json.loads((a.analysis/"release-music.json").read_text())
    pn=json.loads((a.analysis/"previous-music.json").read_text())
    ref=band_frames(decode(a.release,SR,2))
    old=band_frames(decode(a.previous,SR,2))
    rows=make_map(ref,old,rn,pn)
    with a.out.open("w",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys());w.writeheader();w.writerows(rows)


if __name__=="__main__":
    main()
