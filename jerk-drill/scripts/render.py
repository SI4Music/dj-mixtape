#!/usr/bin/env python3
"""Render an arranged jerk drill draft from a reviewed 4/4 plan."""

import argparse
import json
import math
from pathlib import Path
import re
import subprocess
import tempfile

import numpy as np
from scipy.signal import butter, sosfilt
import soundfile as sf


RATE = 48_000
DRUMS = ("kick", "snare", "hats")
BEAT_PARTS = (*DRUMS, "bass")
DEFAULT_GAINS = {"kick": -9, "snare": -12, "hats": -22, "bass": -12}
GROOVES = Path(__file__).resolve().parents[1] / "assets" / "grooves.json"


def read_object(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} must contain a JSON object")
    return data


def number(value, label, low=None, high=None):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"{label} must be a finite number")
    if (low is not None and value < low) or (high is not None and value > high):
        raise ValueError(f"{label} is outside the supported range ({low}, {high}): {value}")
    return value


def note_number(note):
    match = re.fullmatch(r"([A-G])([#b]?)(-?\d)", str(note))
    if not match:
        raise ValueError(f"Expected a note such as F1 or Bb1, got {note!r}")
    letter, accidental, octave = match.groups()
    semitone = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}[letter]
    return 12 * (int(octave) + 1) + semitone + {"": 0, "#": 1, "b": -1}[accidental]


def ffmpeg(*args, payload=None, level="error"):
    command = ["ffmpeg", "-hide_banner", "-nostdin", "-loglevel", level, *args]
    run = subprocess.run(command, input=payload, capture_output=True)
    if run.returncode:
        detail = run.stderr.decode(errors="replace").strip()
        raise ValueError(f"FFmpeg failed ({run.returncode}): {detail}")
    return run


def pcm(data):
    return np.frombuffer(data, dtype="<f4").reshape(-1, 2).copy()


def read_audio(path, duration, start=0):
    # Seek after decoding so short FLAC files without a seek table work too.
    run = ffmpeg("-i", str(path), "-ss", f"{start:.9f}", "-t", f"{duration:.9f}",
                 "-map", "0:a:0", "-ar", str(RATE), "-ac", "2", "-f", "f32le", "pipe:1")
    data = pcm(run.stdout)
    if not len(data) or not np.isfinite(data).all():
        raise ValueError(f"Invalid or empty audio from {path} at {start:.3f}s")
    return data


def db_gain(db):
    return 10 ** (db / 20)


def fit_frames(data, frames):
    if len(data) >= frames:
        return data[:frames]
    return np.pad(data, ((0, frames - len(data)), (0, 0)))


def atempo_chain(rate):
    filters = []
    while rate > 2:
        filters.append("atempo=2")
        rate /= 2
    while rate < 0.5:
        filters.append("atempo=0.5")
        rate *= 2
    return [*filters, f"atempo={rate:.9f}"]


def render_clip(clip, frames, rubberband):
    source_duration = clip["end_s"] - clip["start_s"]
    data = read_audio(Path(clip["file"]), source_duration, clip["start_s"])
    source_frames = round(source_duration * RATE)
    if len(data) < source_frames - round(0.012 * RATE):
        raise ValueError(f"Source ends before {clip['end_s']}s in {clip['file']}")
    data = fit_frames(data, source_frames)
    rate = source_frames / frames
    transpose = clip["pitch_st"]
    filters = []
    method = "none"
    if abs(source_frames - frames) > 1 or transpose:
        filters.append("apad=pad_dur=0.25")
        if rubberband:
            pitch = 2 ** (transpose / 12)
            filters.append(f"rubberband=tempo={rate:.9f}:pitch={pitch:.9f}:"
                           "channels=together:formant=preserved:pitchq=quality:transients=smooth")
            method = "rubberband"
        elif transpose:
            raise ValueError("pitch_st requires FFmpeg with rubberband or a pre-transposed clip")
        else:
            filters.extend(atempo_chain(rate))
            method = "atempo"
    if clip["highpass_hz"]:
        filters.append(f"highpass=f={clip['highpass_hz']}")
    if filters:
        run = ffmpeg("-f", "f32le", "-ar", str(RATE), "-ac", "2", "-i", "pipe:0",
                     "-af", ",".join(filters), "-f", "f32le", "pipe:1",
                     payload=data.astype("<f4", copy=False).tobytes())
        data = pcm(run.stdout)
        if len(data) < frames - round(0.04 * RATE):
            raise ValueError(f"Stretch was short for {clip['file']}; use a longer cut or pre-warp it")
    data = fit_frames(data, frames)
    edge = min(round(clip["fade_ms"] * RATE / 1000), frames // 2)
    if edge:
        fade = np.linspace(0, 1, edge, dtype=np.float32)[:, None]
        data[:edge] *= fade
        data[-edge:] *= fade[::-1]
    return data * db_gain(clip["gain_db"]), method, rate


def drum_kit(seed, samples):
    rng = np.random.default_rng(seed)

    def noise(size, low, high):
        band = butter(2, (low, high), btype="bandpass", fs=RATE, output="sos")
        return sosfilt(band, rng.standard_normal(size))

    time = np.arange(round(0.21 * RATE)) / RATE
    pitch = 47 + 124 * np.exp(-time / 0.015)
    kick = (np.sin(2 * np.pi * np.cumsum(pitch) / RATE) * np.exp(-time / 0.046)
            + 0.11 * noise(len(time), 1600, 5200) * np.exp(-time / 0.005))

    time = np.arange(round(0.15 * RATE)) / RATE
    body = 0.45 * np.sin(2 * np.pi * 187 * time) * np.exp(-time / 0.018)
    snare = body + noise(len(time), 780, 8600) * np.exp(-time / 0.023)
    flam = round(0.011 * RATE)
    snare[flam:] += 0.24 * snare[:-flam].copy()

    time = np.arange(round(0.084 * RATE)) / RATE
    hats = noise(len(time), 5400, 13_000) * np.exp(-time / 0.014)

    kit = {}
    for part, sound in zip(DRUMS, (kick, snare, hats)):
        if part in samples:
            sound = read_audio(Path(samples[part]), 2.01)
            if len(sound) > RATE * 2:
                raise ValueError(f"{part} sample is longer than 2s; trim the one-shot first")
        else:
            sound *= np.minimum(np.arange(len(sound)) / (RATE * 0.001), 1)
            sound = np.repeat(sound[:, None], 2, axis=1)
        peak = float(np.abs(sound).max())
        if peak == 0:
            raise ValueError(f"{part} sample is silent")
        kit[part] = (sound / peak).astype(np.float32)
    return kit


def make_bass(frames, note, slide, velocity, seconds_per_beat):
    time = np.arange(frames) / RATE
    glide = min(0.38 * seconds_per_beat, frames / (3 * RATE))
    arrival = time[-1] - min(0.075, time[-1] / 4)
    progress = np.clip(1 + (time - arrival) / glide, 0, 1)
    pitch = 440 * 2 ** ((note + slide * progress - 69) / 12)
    cycle = 2 * np.pi * np.cumsum(pitch) / RATE
    attack = np.minimum(time / 0.004, 1)
    release = np.minimum((time[-1] - time) / 0.022, 1)
    envelope = attack * release * np.exp(-time / 1.25)
    signal = np.tanh(1.5 * (np.sin(cycle) + 0.13 * np.sin(2 * cycle))) * envelope
    return (velocity * signal).astype(np.float32)[:, None]


def add_bass_harmonics(bass, fader, harmonics_db):
    # Drive the parallel path before the fader so level changes keep the tone.
    source = bass[:, 0].astype(np.float64) / fader
    saturated = np.tanh(2.6 * source + 0.34) - math.tanh(0.34)
    upper_band = butter(3, (150, 2600), btype="bandpass", fs=RATE, output="sos")
    upper = sosfilt(upper_band, saturated)
    bass += (upper * fader * db_gain(harmonics_db))[:, None]


def add_audio(track, first, audio):
    last = min(first + len(audio), len(track))
    track[first:last] += audio[:last - first]


def event_frame(beat, seconds_per_beat, offset_ms=0):
    return round((beat * seconds_per_beat + offset_ms / 1000) * RATE)


def check_fixed_grid(settings, bpm):
    for field in ("time_signature", "meter"):
        if field in settings and settings[field] not in ("4/4", [4, 4]):
            raise ValueError(f"{field} must be 4/4 for this renderer. Map other meters in a DAW.")
    if settings.get("tempo_map") or settings.get("bpm", bpm) != bpm:
        raise ValueError("This renderer uses one BPM. Map tempo changes in a DAW before rendering.")


def section_layout(plan):
    sections = plan["sections"]
    if not isinstance(sections, list) or not sections:
        raise ValueError("Provide at least one section")
    total_bars = 0
    result = []
    check_fixed_grid(plan, plan["bpm"])
    for section in sections:
        name = section["name"]
        check_fixed_grid(section, plan["bpm"])
        bars = section["bars"]
        if not isinstance(name, str) or not name.strip() or type(bars) is not int or bars < 1:
            raise ValueError("Each section needs a name and a positive integer number of bars")
        patterns = section["patterns"]
        if not isinstance(patterns, list) or not patterns or any(not isinstance(p, str) for p in patterns):
            raise ValueError(f"{name}: patterns must be a non-empty array of names")
        roots = section.get("roots", [None])
        if not isinstance(roots, list) or not roots:
            raise ValueError(f"{name}: roots must be a non-empty array")
        root_notes = [None if note is None else note_number(note) for note in roots]
        mute = section.get("mute", [])
        if not isinstance(mute, list) or any(part not in BEAT_PARTS for part in mute):
            raise ValueError(f"{name}: mute must contain beat part names")
        result.append((name, total_bars, bars, patterns, root_notes, set(mute)))
        total_bars += bars
    return total_bars, result


def events_for(patterns, layout, seconds_per_beat):
    drum_events = {part: [] for part in DRUMS}
    bass_events = []
    for name, first_bar, bars, order, roots, mute in layout:
        for bar in range(bars):
            index = (first_bar + bar) * 4
            pattern = patterns[order[bar % len(order)]]
            for part in DRUMS:
                if part in mute:
                    continue
                for beat, velocity, *micro in pattern.get(part, []):
                    number(beat, f"{name} {part} beat", 0, 4)
                    number(velocity, f"{name} {part} velocity", 0, 1)
                    shift, = micro or [0]
                    number(shift, f"{name} {part} offset_ms")
                    frame = event_frame(index + beat, seconds_per_beat, shift)
                    if not event_frame(index, seconds_per_beat) <= frame < event_frame(index + 4, seconds_per_beat):
                        raise ValueError(f"{name}: {part} hit crosses a bar boundary")
                    drum_events[part].append((frame, velocity))
            root = roots[bar % len(roots)]
            if root is None or "bass" in mute:
                continue
            until = 0
            for beat, length, interval, velocity, *glide in pattern.get("bass", []):
                number(beat, f"{name} bass beat", 0, 4)
                number(length, f"{name} bass length", 0.02, 4)
                number(interval, f"{name} bass interval")
                number(velocity, f"{name} bass velocity", 0, 1)
                if beat < until or beat + length > 4:
                    raise ValueError(f"{name}: bass notes must be sorted, monophonic and within a bar")
                slide, = glide or [0]
                note = number(root + interval, f"{name} bass note", 24, 60)
                number(slide, f"{name} bass glide")
                number(note + slide, f"{name} bass glide destination", 24, 60)
                until = beat + length
                first = event_frame(index + beat, seconds_per_beat)
                last = event_frame(index + until, seconds_per_beat)
                bass_events.append((first, last, note, slide, velocity))
    return drum_events, bass_events


def relative_media(path, base):
    source = (base / Path(path).expanduser()).resolve(strict=True)
    if not source.is_file():
        raise ValueError(f"Audio must be a file: {source}")
    return str(source)


def prepare_clips(clips, base, total_beats):
    result = []
    for spec in clips:
        clip = {
            "gain_db": 0, "pitch_st": 0, "highpass_hz": 0, "fade_ms": 6,
            **spec,
        }
        track = clip["track"]
        if not re.fullmatch(r"[a-z][a-z0-9_-]{0,39}", track) or track in BEAT_PARTS:
            raise ValueError(f"Invalid or reserved source track name: {track!r}")
        start = number(clip["start_s"], f"{track} start_s", 0)
        end = number(clip["end_s"], f"{track} end_s", 0)
        if end - start < 0.02:
            raise ValueError(f"{track}: select at least 20ms of source audio")
        at = number(clip["at_beat"], f"{track} at_beat", 0, total_beats)
        length = number(clip["length_beats"], f"{track} length_beats", 0.02, total_beats)
        if at + length > total_beats + 1e-8:
            raise ValueError(f"{track}: clip ends after the arrangement")
        number(clip["gain_db"], f"{track} gain_db", -100, 24)
        number(clip["pitch_st"], f"{track} pitch_st", -24, 24)
        highpass = number(clip["highpass_hz"], f"{track} highpass_hz", 0, RATE / 2 - 1)
        if 0 < highpass < 1:
            raise ValueError(f"{track}: highpass_hz must be 0 or at least 1 Hz")
        number(clip["fade_ms"], f"{track} fade_ms", 0)
        result.append({**clip, "file": relative_media(clip["file"], base)})
    return result


def duck_bass(bass, kicks, db):
    lead = round(0.004 * RATE)
    fall = round(0.078 * RATE)
    ramp = np.linspace(0, 1, lead, endpoint=False)
    recovery = (1 + np.cos(np.linspace(0, np.pi, fall))) / 2
    mix_gain = np.ones(len(bass), dtype=np.float32)
    for frame, velocity in kicks:
        curve = db_gain(-db * velocity * np.concatenate((ramp, recovery)))
        first = max(0, frame - lead)
        last = min(len(bass), frame + fall)
        offset = first - (frame - lead)
        np.minimum(mix_gain[first:last], curve[offset:offset + last - first],
                   out=mix_gain[first:last])
    bass *= mix_gain[:, None]


def apply_gain_rides(tracks, rides):
    if not isinstance(rides, list):
        raise ValueError("gain_rides must be an array")
    for ride in rides:
        name = ride["track"]
        if name not in tracks:
            raise ValueError(f"Unknown gain ride track: {name}")
        audio = tracks[name]
        first = round(number(ride["start_s"], f"{name} ride start_s", 0) * RATE)
        last = round(number(ride["end_s"], f"{name} ride end_s", 0) * RATE)
        if not first < last <= len(audio):
            raise ValueError(f"{name}: gain ride must have a positive duration within the arrangement")
        db = number(ride["gain_db"], f"{name} ride gain_db", -60, 24)
        ramp = number(ride.get("ramp_ms", 10), f"{name} ride ramp_ms", 0)
        depth = db_gain(db)
        length = last - first
        edge = min(round(ramp * RATE / 1000), length // 2)
        envelope = np.full(length, depth, dtype=np.float32)
        if edge:
            shape = np.linspace(1, depth, edge, dtype=np.float32)
            envelope[:edge] = shape
            envelope[-edge:] = shape[::-1]
        audio[first:last] *= envelope[:, None]


def peak(audio):
    return float(np.abs(audio).max())


def measure(path):
    scan = ffmpeg("-i", str(path), "-af", "loudnorm=print_format=json", "-f", "null", "-",
                  level="info").stderr.decode(errors="replace")
    match = re.search(r'\{\s*"input_i".*?\}', scan, re.DOTALL)
    if not match:
        raise ValueError(f"Could not read loudness measurements from {path.name}")
    stats = json.loads(match.group())
    return {
        name: float(stats[key]) if math.isfinite(float(stats[key])) else None
        for name, key in (("lufs_i", "input_i"), ("true_peak_dbtp", "input_tp"), ("lra_lu", "input_lra"))
    }


def write_wav(path, data):
    sf.write(path, data, RATE, subtype="PCM_24")


def deliver_audio(directory, tracks, target, ceiling):
    mix = np.zeros_like(next(iter(tracks.values())))
    for track in tracks.values():
        mix += track
    if not np.isfinite(mix).all() or any(not np.isfinite(track).all() for track in tracks.values()):
        raise ValueError("Render contains non-finite samples")
    mix_peak = peak(mix)
    if not mix_peak:
        raise ValueError("The arrangement is silent")
    largest = max(mix_peak, *(peak(track) for track in tracks.values()))
    common_gain = min(0.0, -4 - 20 * math.log10(largest))
    scale = db_gain(common_gain)
    stems_dir = directory / "stems"
    stems_dir.mkdir()
    for name, track in tracks.items():
        write_wav(stems_dir / f"{name}.wav", track * scale)
    mix *= scale
    premaster = directory / "premaster.wav"
    write_wav(premaster, mix)
    before = measure(premaster)
    if before["true_peak_dbtp"] is None:
        raise ValueError("Premaster is silent at the exported bit depth")
    if target is not None and before["lufs_i"] is None:
        raise ValueError("Premaster is too quiet to measure LUFS-I for the requested target")
    desired = 0 if target is None else target - before["lufs_i"]
    gain = min(desired, ceiling - before["true_peak_dbtp"] - 0.15)
    master, preview = directory / "mix.wav", directory / "mix.mp3"
    for _ in range(3):
        candidate = mix * db_gain(gain)
        write_wav(master, candidate)
        ffmpeg("-y", "-i", str(master), "-c:a", "libmp3lame", "-q:a", "2", str(preview))
        wav_stats, mp3_stats = measure(master), measure(preview)
        overshoot = max(wav_stats["true_peak_dbtp"], mp3_stats["true_peak_dbtp"]) - ceiling
        if overshoot <= 0:
            break
        gain -= overshoot + 0.15
    else:
        raise ValueError("Could not meet the true-peak ceiling on both WAV and MP3")
    return {
        "sample_rate_hz": RATE,
        "duration_s": len(mix) / RATE,
        "premaster": {**before, "sample_peak_dbfs": 20 * math.log10(mix_peak * scale)},
        "wav": {**wav_stats, "sample_peak_dbfs": 20 * math.log10(peak(candidate))},
        "mp3": mp3_stats,
        "target_lufs_i": target,
        "true_peak_ceiling_dbtp": ceiling,
        "premaster_common_gain_db": common_gain,
        "master_gain_db": gain,
        "master_gain_limited_by_peak": gain < desired - 0.01,
    }


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def render(plan_path, output):
    plan = read_object(plan_path)
    bpm = number(plan["bpm"], "bpm", 30, 300)
    seconds_per_beat = 60 / bpm
    total_bars, layout = section_layout(plan)
    frames = event_frame(total_bars * 4, seconds_per_beat)
    patterns = {**read_object(GROOVES), **plan.get("patterns", {})}
    used_patterns = {key: patterns[key] for _, _, _, order, _, _ in layout for key in order}
    for key, value in used_patterns.items():
        if not isinstance(value, dict) or any(part not in BEAT_PARTS for part in value):
            raise ValueError(f"{key}: expected a pattern with kick, snare, hats or bass parts")
    gains = {**DEFAULT_GAINS, **plan.get("beat_gains_db", {})}
    for part, gain in gains.items():
        if part not in BEAT_PARTS:
            raise ValueError(f"Unknown part in beat_gains_db: {part}")
        number(gain, f"{part} gain_db", -100, 24)
    duck = number(plan.get("kick_duck_db", 0), "kick_duck_db", 0, 18)
    harmonics = plan.get("bass_harmonics_db")
    if harmonics is not None:
        number(harmonics, "bass_harmonics_db", -60, 0)
    ceiling = number(plan.get("true_peak_dbtp", -1.2), "true_peak_dbtp", -12, 0)
    target = plan.get("target_lufs")
    if target is not None:
        number(target, "target_lufs", -45, -5)
    seed = plan.get("seed", 313)
    if type(seed) is not int or seed < 0:
        raise ValueError("seed must be a non-negative integer")
    clips = prepare_clips(plan.get("clips", []), plan_path.parent, total_bars * 4)
    samples = {
        key: relative_media(path, plan_path.parent)
        for key, path in plan.get("samples", {}).items()
    }
    if any(part not in DRUMS for part in samples):
        raise ValueError("samples accepts kick, snare and hats one-shots")
    drum_events, bass_events = events_for(used_patterns, layout, seconds_per_beat)
    ffmpeg_filters = ffmpeg("-filters").stdout.decode()
    rubberband = bool(re.search(r"\brubberband\s+A->A", ffmpeg_filters))
    tracks = {}

    def track(name):
        if name not in tracks:
            tracks[name] = np.zeros((frames, 2), dtype=np.float32)
        return tracks[name]

    clip_log = []
    for clip in clips:
        first = event_frame(clip["at_beat"], seconds_per_beat)
        last = event_frame(clip["at_beat"] + clip["length_beats"], seconds_per_beat)
        audio, warp, rate = render_clip(clip, last - first, rubberband)
        add_audio(track(clip["track"]), first, audio)
        clip_log.append({"track": clip["track"], "at_s": first / RATE, "duration_s": (last - first) / RATE,
                         "stretch": warp, "tempo_ratio": rate, "pitch_st": clip["pitch_st"]})

    if any(drum_events.values()):
        kit = drum_kit(seed, samples)
        for name, events in drum_events.items():
            if events:
                layer = track(name)
                sound = kit[name] * db_gain(gains[name])
                for first, velocity in events:
                    add_audio(layer, first, sound * velocity)
    if bass_events:
        bass = track("bass")
        gain = db_gain(gains["bass"])
        for first, last, note, slide, velocity in bass_events:
            bass[first:last] += make_bass(last - first, note, slide, gain * velocity, seconds_per_beat)
        if harmonics is not None:
            add_bass_harmonics(bass, gain, harmonics)
        if duck and drum_events["kick"]:
            duck_bass(bass, drum_events["kick"], duck)
    if not tracks:
        raise ValueError("The plan contains no audio clips or enabled beat events")
    apply_gain_rides(tracks, plan.get("gain_rides", []))
    snapshot = {**plan, "clips": clips, "samples": samples, "patterns": used_patterns,
                "beat_gains_db": gains, "kick_duck_db": duck, "seed": seed,
                "target_lufs": target, "true_peak_dbtp": ceiling}
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".jerk-drill-", dir=output.parent) as scratch:
        candidate = Path(scratch) / "candidate"
        candidate.mkdir()
        audit = deliver_audio(candidate, tracks, target, ceiling)
        audit.update({
            "bpm": bpm, "bars": total_bars,
            "sections": [{"name": name, "start_bar": first + 1, "bars": bars,
                          "at_s": event_frame(first * 4, seconds_per_beat) / RATE}
                         for name, first, bars, *_ in layout],
            "clips": clip_log,
            "stems": sorted(tracks),
        })
        write_json(candidate / "plan.json", snapshot)
        write_json(candidate / "audit.json", audit)
        output.mkdir()
        try:
            candidate.replace(output)
        except OSError:
            output.rmdir()
            raise
    return audit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--plan", type=Path, required=True, help="Reviewed JSON arrangement")
    parser.add_argument("--out", type=Path, required=True, help="New directory for WAV, MP3, stems and audit")
    args = parser.parse_args()
    output = args.out.expanduser().absolute()
    try:
        if output.exists() or output.is_symlink():
            raise ValueError(f"Output directory already exists: {output}")
        audit = render(args.plan.expanduser().resolve(strict=True), output)
    except (ValueError, KeyError, TypeError, OSError, OverflowError, sf.LibsndfileError) as error:
        parser.exit(1, f"jerk-drill: {error}\n")
    print(json.dumps({"output": str(output), "duration_s": audit["duration_s"], **audit["wav"]}))


if __name__ == "__main__":
    main()
