# Render a local listening mix

Use the renderer for a 4/4 arrangement at one tempo with cues and chord roots already chosen. It places audio clips, generates drums and 808s, sets gain, and exports a listening mix. For tempo maps, manual form edits, or processing such as de-essing, compression, effects, and bus automation, work in a DAW or bring preprocessed audio into the plan.

## Prepare the project

- Use Python 3 with NumPy, SciPy, and SoundFile, and put FFmpeg on PATH. FFmpeg needs `loudnorm` and `libmp3lame` support. Reuse an audio environment or install the Python packages in a virtual environment with `python -m pip install numpy scipy soundfile`.
- Clips can use formats FFmpeg reads, including WAV, FLAC, MP3, and M4A. Use source-quality WAVs for stems. With the Rubber Band filter available, the renderer uses settings suited to pitched material. If consonants or drum transients lose definition, warp the clips in a DAW and add the aligned audio to the plan. When Rubber Band is unavailable, the renderer uses `atempo` to change tempo while preserving pitch. Transpose in a DAW first if needed. Compare waveforms and check attack, tails, and phase before combining independently warped stems. [FFmpeg audio filters](https://ffmpeg.org/ffmpeg-filters.html#rubberband).
- If a stereo mix needs separation and Demucs is installed locally, run `python -m demucs -n htdemucs --float32 -o separated input.wav`. Check your version's clipping mode if you need to preserve absolute stem gains. Audition the separated material and check its gain before placing clips.
- Create a project directory for the plan and media. Paths can be absolute or relative to the plan. Place clips on the timeline in quarter notes counted from zero. In 4/4, bar 3 starts at `at_beat: 8`. The tempo ratio is the source excerpt duration divided by the destination duration, which is `length_beats * 60 / bpm`.

## Eight-bar example plan

The renderer checks top-level and section-level meter declarations and a single common BPM. An explicit tempo map or a different meter needs a DAW arrangement before export.

Replace filenames, cue points, and roots to suit the song. At 152 BPM, 16 beats last about 6.316 seconds. The example warps a 7.4-second hook to that duration.

```json
{
  "bpm": 152,
  "sections": [
    {"name": "Intro", "bars": 2, "patterns": ["empty"]},
    {"name": "Verse", "bars": 2, "patterns": ["sparse"], "roots": ["A1", "F1"]},
    {"name": "Hook", "bars": 4, "patterns": ["bounce-a", "bounce-b", "bounce-a", "turnaround"], "roots": ["A1", "F1", "C2", "G1"]}
  ],
  "clips": [
    {"track": "motif", "file": "keys.wav", "start_s": 1.25, "end_s": 4.95, "at_beat": 0, "length_beats": 8, "gain_db": -8},
    {"track": "vocal", "file": "lead.wav", "start_s": 1.25, "end_s": 4.95, "at_beat": 8, "length_beats": 8, "gain_db": -3},
    {"track": "vocal", "file": "lead.wav", "start_s": 12.4, "end_s": 19.8, "at_beat": 16, "length_beats": 16, "gain_db": -2}
  ],
  "kick_duck_db": 1.5,
  "target_lufs": -14,
  "true_peak_dbtp": -1.2
}
```

### Arrangement and mix parameters

- Each section's `patterns` and `roots` cycle independently from bar to bar. Use `null` for a bar without an 808. Use a setting such as `"mute": ["kick", "bass"]` to leave the snare and hats in a section. A bar using `empty` plays only the clips placed there.
- Add or override named patterns in the top-level `patterns` object. Beat positions run from 0 up to, but excluding, 4. Drum events use `[beat, velocity, offset_ms]` with an optional offset. Bass events use `[beat, length_beats, semitone_from_root, velocity, glide_semitones]` with an optional glide relative to the sounding pitch. Order bass notes by time and place them back to back or with gaps. Velocity ranges from 0 to 1. [Bundled patterns](../assets/grooves.json).
- To replace synthesized drums with user-supplied one-shots, set `"samples": {"kick": "kick.wav", "snare": "snare.wav", "hats": "hat.wav"}`. Trim leading silence. The renderer accepts one-shots up to two seconds and peak-normalizes them before applying `beat_gains_db` and velocity.
- `track` names a source layer. Start with a lowercase ASCII letter and use lowercase letters, digits, underscores, or hyphens for the rest. The beat uses the reserved names `kick`, `snare`, `hats`, and `bass`. The renderer sums overlapping clips. Set fade lengths and timings deliberately when crossfading.
- Per-clip settings include `gain_db`, `pitch_st`, `highpass_hz`, and `fade_ms`. Defaults preserve pitch, apply 0 dB of gain, leave the high-pass filter off, and fade each edge over 6 ms. Use distinct track names to process the vocal, motif, and texture independently.
- Use `bass_harmonics_db` when the generated 808 needs more upper definition. The optional value ranges from −60 to 0 dB. It blends a saturated return filtered around 150–2,600 Hz into the bass, before any kick-triggered dip. Omit the setting to bypass the return. Compare at matched loudness and check for masking of the vocal or motif. [Mix review and A/B procedure](mix-review.md).
- Use the optional `gain_rides` array for bounded edits after rendering tracks and before summing. Each entry names the `track`, `start_s` and `end_s` on the output timeline, and `gain_db` from −60 to +24. Set `ramp_ms` to taper each edge, with a 10 ms default. Overlapping rides add in decibels. For a recurring peak, edit the layer responsible on those hits and listen to the result at matched level.
- `kick_duck_db` defaults to 0. A positive value adds a short dip to the generated 808 in sync with the kick. `target_lufs` is optional. Mastering applies linear gain up to the true-peak ceiling, which can leave the measured loudness below the target. Rebalance or master in a DAW when a specific loudness must fit a tight peak limit.

## Render and deliver

Run the command in a virtual environment with the audio dependencies. Adjust the skill path if your installation uses a different location.

```sh
python "${CODEX_HOME:-$HOME/.codex}/skills/jerk-drill/scripts/render.py" \
  --plan /path/to/project/plan.json \
  --out /path/to/project/render-v1
```

- `mix.wav` and `mix.mp3` are listening exports. `premaster.wav` and `stems/*.wav` start at zero and share a duration and stereo 48 kHz, 24-bit PCM format. The renderer applies common attenuation when needed to keep their sample peaks at or below −4 dBFS. Import the stems at the same DAW start point. Their sum matches the premaster within quantization error.
- `plan.json` records cues, patterns, media paths, and settings. The WAV files include clip warping, filtering, fades, gain, 808 processing, and gain rides. Edit the plan to change placement, patterns, or pitch, then render to a new directory.
- `audit.json` records the bar map, warp ratios, LUFS-I, LRA, WAV sample peaks, and WAV and MP3 true peaks. Review these measurements alongside the listening checks. [Mixing workflow](mixing.md).
