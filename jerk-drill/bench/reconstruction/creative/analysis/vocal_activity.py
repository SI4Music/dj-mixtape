"""Measure phrase-space candidates in the audio returned by a stereo vocal separator."""
import argparse
import csv
import json
import subprocess
from pathlib import Path

import numpy as np
from scipy import ndimage, signal
from scipy.io import wavfile

RATE = 44100
HOP = 1102
WINDOW = 2 * HOP


def band_rms(audio):
    filt = signal.butter(3, [220, 5500], fs=RATE, btype="bandpass", output="sos").astype(np.float32)
    band = signal.sosfilt(filt, audio, axis=0)
    power = np.mean(band * band, axis=1, dtype=np.float32)
    sums = np.r_[0, np.cumsum(power, dtype=np.float64)]
    start = np.arange(0, max(1, len(audio)-WINDOW+1), HOP)
    stop = np.minimum(start + WINDOW, len(audio))
    return (start + (stop-start)/2) / RATE, 10*np.log10(np.maximum((sums[stop]-sums[start])/(stop-start), 1e-12))


def segments(active):
    pad = np.r_[False, active, False].astype(int)
    return np.flatnonzero(np.diff(pad)==1), np.flatnonzero(np.diff(pad)==-1)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--mixture", type=Path, required=True)
    p.add_argument("--vocal", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--label", required=True)
    a = p.parse_args()
    rate, vocal = wavfile.read(a.vocal, mmap=True)
    if rate != RATE or vocal.dtype != np.float32 or vocal.ndim != 2:
        raise ValueError("Expected a stereo 44.1 kHz float32 MDX prediction")
    data = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(a.mixture), "-ar", str(RATE), "-ac", "2",
                                    "-f", "f32le", "pipe:1"])
    mix = np.frombuffer(data, np.float32).reshape(-1, 2)
    if mix.shape != vocal.shape:
        raise ValueError("Misaligned estimate and mixture")
    times, vd = band_rms(vocal)
    _, bd = band_rms(mix - vocal)
    anchor = np.percentile(vd, 90)
    relative = vd-anchor
    ratio = vd-bd
    clear = (ndimage.median_filter(relative, size=3) <= -15) & (ndimage.median_filter(ratio, size=3) <= -8)
    starts, stops = segments(clear)
    a.out.mkdir(parents=True, exist_ok=True)
    with (a.out/(a.label+"-activity.csv")).open("w") as out:
        writer = csv.writer(out)
        writer.writerow(["time_s","vocal_dbfs_220_5500","residual_dbfs_220_5500","vocal_rel90_db","vocal_over_residual_db","quiet_candidate"])
        writer.writerows([(f"{t:.4f}",f"{v:.2f}",f"{b:.2f}",f"{r:.2f}",f"{vb:.2f}",int(c))
                         for t,v,b,r,vb,c in zip(times,vd,bd,relative,ratio,clear)])
    gaps=[]
    for left,right in zip(starts,stops):
        start = times[left] - HOP / (2 * RATE)
        stop = times[right-1] + HOP / (2 * RATE)
        if stop-start < .25:
            continue
        before=relative[max(left-20,0):left]
        after=relative[right:min(right+20,len(relative))]
        gaps.append({"start_s":round(float(start),3),"end_s":round(float(stop),3),
                     "usable_after_s":round(float(start+.05),3),"usable_before_s":round(float(stop-.05),3),
                     "min_vocal_rel90_db":round(float(relative[left:right].min()),2),
                     "preceded_by_voice":bool(len(before) and np.max(before)>-11),
                     "followed_by_voice":bool(len(after) and np.max(after)>-11)})
    report={"case_id":"db-731eb26433","label":a.label,"seconds":round(len(mix)/RATE,5),
            "frame_s":HOP/RATE,"window_s":WINDOW/RATE,"anchor_p90_dbfs":round(float(anchor),3),
            "candidate_count":len(gaps),"gaps":gaps}
    (a.out/(a.label+"-gaps.json")).write_text(json.dumps(report,indent=2)+"\n")
    print(a.label, len(gaps),"candidate gaps",flush=True)


if __name__=="__main__":
    main()
