# Section-by-section mix review

Use this procedure to investigate a complaint about balance, punch, vocal space, or playback translation. Make a level-matched comparison before drawing conclusions from the rendered file.

1. Pick the same passage in both versions of the mix. For different songs, match arrangement role and density. Use a second passage to catch changes that only work on one hook or bass note.
2. For each suspected problem, identify a time span, the audible symptom if reviewed, and the roles that might cause it. Give the reviewer unnormalized, aligned track exports from the same timeline when available.
3. Record what the next pass should change and what it should preserve. Try one causal change first so a later pass can keep, undo, or adjust it.
4. Compare the new and previous audio at matched playback levels. Check the second passage in stereo and mono, and on small speakers or a band-limited proxy if low-end translation is in question. Mark the decision as pending listening when only measurements are available.

## Review helper

`scripts/review_mix.py` uses the same Python and FFmpeg environment as the [renderer](render.md). It accepts local audio and optional aligned stems. Review windows must last at least 0.5 seconds. Prefer windows long enough to include a complete phrase.

Paths can be absolute or relative to the manifest. Omit `roles` for a stereo reference. When source and destination versions have different leading silence, choose corresponding passages independently. Files in each role use the same time origin and bounds as that window's mix. A role can name a single file or an array of tracks summed at their current gain.

```json
{
  "windows": [
    {
      "label": "first-hook",
      "file": "v1/premaster.wav",
      "start_s": 9.474,
      "duration_s": 6.316,
      "roles": {
        "kick": "v1/stems/kick.wav",
        "bass": "v1/stems/bass.wav",
        "lead": "v1/stems/vocal.wav",
        "bed": ["v1/stems/music.wav", "v1/stems/snare.wav"]
      }
    },
    {
      "label": "revised-hook",
      "file": "v2/premaster.wav",
      "start_s": 9.474,
      "duration_s": 6.316
    }
  ],
  "audition": ["first-hook", "revised-hook"]
}
```

```sh
python "${CODEX_HOME:-$HOME/.codex}/skills/jerk-drill/scripts/review_mix.py" \
  --manifest /path/to/project/review-in.json \
  --out /path/to/project/review-v2
```

The report is `review.json`. The optional `audition` list writes 48 kHz stereo PCM WAVs for two or more selected windows. It remeasures the exported files and corrects the constant gains when the loudness gate shifts. Exports must finish within a 0.2 LU pairwise spread and a −1.2 dBTP ceiling. Omit the list when you only need measurements.

## Interpret the measures

For an agent-generated change, log the affected syllable or hit, the local before/after measurement and the whole-passage result against a corresponding release. Inspect both ends of a rendered timeline after shifting a stem. In the 24 known-stem controls, the median absolute error of the separated presence-band vocal margin was 1.88 dB. A small change in that reading needs a matched audition. [Measured agent outcomes](../bench/agent_eval/assessment.md)

- `peak_to_loudness_db` is the true peak minus integrated LUFS for that window. It can help locate headroom problems. `sample_peak_at_s` points to the highest decoded sample. True peaks can occur between samples, so use the timestamp to inspect the neighborhood. A stem sample at the mix peak is comparable with the mix when the stems share its alignment and gain stage.
- `energy_pct` is the share of 25–16,000 Hz stereo spectral energy in each band, estimated with Welch averaging on the window. `mono_fold_db` measures how much of that band's power survives the average of left and right. `mono_160_5000_vs_full_stereo_db` is the mono energy that survives a 160–5,000 Hz analysis band relative to full measured stereo energy. It is a bandwidth proxy for translation.
- `kick_bass_hits` uses detected kick peaks and short 25–120 Hz windows where both stems have measurable energy. The sum in dB is relative to the two independent powers. Positive values show reinforcement and negative values show partial cancellation. The polarity-inverted alternative helps identify whether a flip would repair several hits or move the problem elsewhere. Use this analysis with separate kick and bass files.
- Power-based ratios are null if a band is empty or the sum cancels exactly. Inspect the individual stem levels to distinguish those cases.
- `lead_bed_1k_4k` compares lead and bed energy during overlapping, active lead frames. Low margins flag phrases to audition. The result can reflect missing tracks, consonants, effects, or musical material in the same range. Use it to pick a time to listen and an element to mute, then decide whether the vocal needs a change.
- Interpret stereo reference statistics as properties of that passage and master. Use published stems or a verified engineer's account when attributing a change to a particular track or process.

The [reference case study](mixing-case-study.md) shows how to use these measures to test a revision without treating reference values as mix targets.

Use [Drill Bench](../bench/README.md) for a same-composition comparison with a published drill arrangement and a hidden-label listening session.
