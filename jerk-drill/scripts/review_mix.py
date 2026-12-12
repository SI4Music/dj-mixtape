#!/usr/bin/env python3
"""Measure comparable mix passages and prepare level-matched listening files."""

import argparse
import math
from pathlib import Path
import re
import tempfile

import numpy as np
from scipy.signal import butter, find_peaks, sosfiltfilt, welch
import soundfile as sf

from render import RATE, db_gain, fit_frames, measure, number, read_audio, read_object, relative_media, write_json


BANDS = (
    (25, 60),
    (60, 120),
    (120, 350),
    (350, 2000),
    (2000, 5000),
    (5000, 16_000),
)
ROLES = {"kick", "bass", "lead", "bed"}


def db(power, reference=1):
    if power <= 0 or reference <= 0:
        return None
    return round(10 * math.log10(power / reference), 3)


def read_window(path, start, duration):
    audio = read_audio(path, duration, start)
    frames = round(duration * RATE)
    if len(audio) < frames - round(0.012 * RATE):
        raise ValueError(f"Window {start:.3f}s + {duration:.3f}s extends beyond {path}")
    return fit_frames(audio, frames)


def bandpass(mono, low, high):
    filter_sos = butter(3, (low, high), btype="bandpass", fs=RATE, output="sos")
    return sosfiltfilt(filter_sos, mono)


def spectrum(audio):
    mids = audio.mean(axis=1)
    frequencies, powers = welch(
        np.column_stack((audio, mids)), RATE, axis=0, nperseg=min(12_000, len(audio))
    )
    stereo = powers[:, :2].mean(axis=1)
    mid = powers[:, 2]
    total = float(stereo[(frequencies >= BANDS[0][0]) & (frequencies < BANDS[-1][1])].sum())
    result = {}
    for low, high in BANDS:
        selected = (frequencies >= low) & (frequencies < high)
        energy = float(stereo[selected].sum())
        result[f"{low}-{high}"] = {
            "energy_pct": round(100 * energy / total, 3) if total else None,
            "mono_fold_db": db(float(mid[selected].sum()), energy),
        }
    speaker = (frequencies >= 160) & (frequencies < 5000)
    result["mono_160_5000_vs_full_stereo_db"] = db(float(mid[speaker].sum()), total)
    return result


def block_powers(mono, width, hop):
    windows = np.lib.stride_tricks.sliding_window_view(mono, width)[::hop]
    return np.einsum("ij,ij->i", windows, windows) / width


def kick_bass_overlap(kick, bass, start):
    hop = round(0.005 * RATE)
    kick_mono = kick.mean(axis=1)
    power = block_powers(kick_mono, hop, hop)
    if not power.max():
        return []
    locations, _ = find_peaks(
        np.r_[0, power, 0], distance=round(0.095 * RATE / hop), height=power.max() * 0.025
    )
    kick_low = bandpass(kick_mono, 25, 120)
    bass_low = bandpass(bass.mean(axis=1), 25, 120)
    events = []
    for position in locations - 1:
        center = position * hop + hop // 2
        section = slice(max(0, center - round(0.012 * RATE)), center + round(0.038 * RATE))
        kick_hit, bass_hit = kick_low[section], bass_low[section]
        kick_power = float(np.mean(kick_hit ** 2))
        bass_power = float(np.mean(bass_hit ** 2))
        if min(kick_power, bass_power) < max(1e-10, max(kick_power, bass_power) / 100):
            continue
        total = kick_power + bass_power
        events.append({
            "at_s": round(start + center / RATE, 4),
            "bass_vs_kick_db": db(bass_power, kick_power),
            "sum_vs_independent_db": db(float(np.mean((kick_hit + bass_hit) ** 2)), total),
            "inverted_bass_sum_vs_independent_db": db(float(np.mean((kick_hit - bass_hit) ** 2)), total),
        })
    return events


def lead_bed_overlap(lead, bed, start):
    width = round(0.12 * RATE)
    hop = round(0.06 * RATE)
    lead_power = block_powers(bandpass(lead.mean(axis=1), 1000, 4000), width, hop)
    bed_power = block_powers(bandpass(bed.mean(axis=1), 1000, 4000), width, hop)
    audible = lead_power[lead_power > 1e-9]
    if not len(audible):
        return None
    floor = np.percentile(audible, 90) * 10 ** (-15 / 10)
    frames = np.flatnonzero((lead_power >= floor) & (bed_power > 1e-9))
    if not len(frames):
        return None
    margins = 10 * np.log10(lead_power[frames] / bed_power[frames])
    worst = np.argsort(margins, kind="stable")[:5]
    return {
        "active_overlap_frames": len(frames),
        "p10_db": round(float(np.percentile(margins, 10)), 3),
        "median_db": round(float(np.median(margins)), 3),
        "lowest_margin_frames": [
            {"at_s": round(start + int(frames[i]) * hop / RATE, 4), "lead_vs_bed_db": round(float(margins[i]), 3)}
            for i in worst
        ],
    }


def read_roles(roles, base, start, duration):
    if not isinstance(roles, dict) or not roles.keys() <= ROLES:
        raise ValueError("roles accepts kick, bass, lead, and bed")
    result = {}
    for role, sources in roles.items():
        paths = [sources] if isinstance(sources, str) else sources
        if not isinstance(paths, list) or not paths:
            raise ValueError(f"{role} must name a stem or a nonempty array of stems")
        group = np.zeros((round(duration * RATE), 2), dtype=np.float32)
        for path in paths:
            group += read_window(Path(relative_media(path, base)), start, duration)
        if not np.isfinite(group).all():
            raise ValueError(f"{role} contains non-finite samples after summing")
        result[role] = group
    return result


def analyze(window, base, scratch):
    start = number(window.get("start_s", 0), "start_s", 0)
    duration = number(window["duration_s"], "duration_s", 0.5)
    path = Path(relative_media(window["file"], base))
    audio = read_window(path, start, duration)
    meter_file = scratch / "meter.wav"
    sf.write(meter_file, audio, RATE, subtype="FLOAT")
    meter = measure(meter_file)
    true_peak, loudness = meter["true_peak_dbtp"], meter["lufs_i"]
    peak_index, channel = np.unravel_index(np.abs(audio).argmax(), audio.shape)
    roles = read_roles(window.get("roles", {}), base, start, duration)
    result = {
        "label": window["label"],
        "file": str(path),
        "start_s": start,
        "duration_s": len(audio) / RATE,
        **meter,
        "peak_to_loudness_db": round(true_peak - loudness, 3) if true_peak is not None and loudness is not None else None,
        "sample_peak_dbfs": db(float(audio[peak_index, channel]) ** 2),
        "sample_peak_at_s": round(start + int(peak_index) / RATE, 5),
        "sample_peak_channel": "left" if channel == 0 else "right",
        "spectrum": spectrum(audio),
    }
    if roles:
        result["aligned_stems"] = {
            name: {"spectrum": spectrum(stem), "sample_at_mix_peak": round(float(stem[peak_index, channel]), 6)}
            for name, stem in roles.items()
        }
    if {"kick", "bass"} <= roles.keys():
        result["kick_bass_hits"] = kick_bass_overlap(roles["kick"], roles["bass"], start)
    if {"lead", "bed"} <= roles.keys():
        result["lead_bed_1k_4k"] = lead_bed_overlap(roles["lead"], roles["bed"], start)
    return result, audio


def export_matched(previews, output):
    if len(previews) < 2:
        raise ValueError("Select at least two windows in audition")
    if any(item["lufs_i"] is None or item["true_peak_dbtp"] is None for item, _ in previews):
        raise ValueError("Every audition window needs measurable loudness and true peak")
    target = min(min(item["lufs_i"], item["lufs_i"] - item["true_peak_dbtp"] - 1.35)
                 for item, _ in previews)
    gains = [target - item["lufs_i"] for item, _ in previews]
    for _ in range(6):
        exports = []
        for (item, audio), gain in zip(previews, gains):
            path = output / f"{item['label']}.wav"
            sf.write(path, audio * db_gain(gain), RATE, subtype="PCM_24")
            stats = measure(path)
            if stats["lufs_i"] is None or stats["true_peak_dbtp"] is None:
                raise ValueError(f"Could not measure the audition export {path.name}")
            exports.append({"file": path.name, "gain_db": round(gain, 3), **stats})
        readings = [item["lufs_i"] for item in exports]
        if (max(readings) - min(readings) <= 0.200001
                and all(abs(level - target) <= 0.2 for level in readings)
                and max(item["true_peak_dbtp"] for item in exports) <= -1.2):
            return exports
        # Gating can move as a quiet passage is attenuated. Correct the measured exports
        # against the common target and preserve the unprocessed input for each pass.
        target = min(target, *(item["lufs_i"] - item["true_peak_dbtp"] - 1.35 for item in exports))
        gains = [min(0.0, gain + target - level) for gain, level in zip(gains, readings)]
    raise ValueError("The audition files could not be matched within 0.2 LU using constant gain")


def review(manifest, destination):
    layout = read_object(manifest)
    windows = layout["windows"]
    if not isinstance(windows, list) or not windows:
        raise ValueError("Provide a nonempty windows array")
    labels = [window["label"] for window in windows]
    if any(not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]{0,59}", label) for label in labels):
        raise ValueError("Use letters, digits, underscores, or hyphens in window labels")
    if len(set(labels)) != len(labels):
        raise ValueError("Window labels must be unique")
    audition = layout.get("audition")
    if audition is not None and (not isinstance(audition, list) or len(set(audition)) != len(audition)
                                or len(audition) < 2 or not set(audition) <= set(labels)):
        raise ValueError("audition must select at least two distinct window labels")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".mix-review-", dir=destination.parent) as temp:
        scratch = Path(temp)
        candidate = scratch / "output"
        candidate.mkdir()
        report = {"windows": []}
        previews = {}
        for window in windows:
            item, audio = analyze(window, manifest.parent, scratch)
            report["windows"].append(item)
            if audition and item["label"] in audition:
                previews[item["label"]] = (item, audio)
        if audition:
            report["matched_wav"] = export_matched([previews[label] for label in audition], candidate)
        write_json(candidate / "review.json", report)
        destination.mkdir()
        try:
            candidate.replace(destination)
        except OSError:
            destination.rmdir()
            raise


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True, help="New directory for the report and optional WAVs")
    args = parser.parse_args()
    target = args.out.expanduser().absolute()
    try:
        if target.exists() or target.is_symlink():
            raise ValueError(f"Output directory already exists: {target}")
        review(args.manifest.expanduser().resolve(strict=True), target)
    except (ValueError, KeyError, TypeError, OSError, OverflowError, sf.LibsndfileError) as error:
        parser.exit(1, f"review-mix: {error}\n")
    print(target / "review.json")


if __name__ == "__main__":
    main()
