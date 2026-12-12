# Reproduce the layer checks

Run from the installed skill root using the [producer environment](../../references/producer.md), Python 3.11 or newer, NumPy, SciPy, SoundFile and FFmpeg. The skill archive contains the code, parameter scores, hashes and measurements. Licensed recordings and working stems stay outside it. The separate DAW download and the delivered FLAC are sufficient for the float summing test.

## Offline controls and delivery

```sh
python bench/layers/test_layers.py
python bench/layers/verify.py thanh-do-layers-tracks.zip thanh-do-layers.flac
```

The synthetic controls exercise seven deterministic wet paths, muted and quiet inputs, invalid cues, answer reservation, zero-sum side correction, protected versus standard planning, a full session print, matching and tamper rejection. The delivery verifier reads the float WAV files, checks their clock and channel count, sums the exact bus groups, reapplies the same master and delivery gain, and compares with the decoded FLAC. The recorded residual is in [checkpack.json](results/checkpack.json). Using a different filter implementation in a DAW may produce a different master.

## Commercial survey

```sh
python bench/layers/survey.py /path/to/editions /path/to/prints survey.json
```

Place each catalogued MP3 under its edition ID and each available Lift print under `CASE_ID/lift/mix.flac`. [The manifest](../multimix/results/editions.csv) supplies edition IDs and source digests. This is a descriptive survey. An alternate recording, a different number of paired songs or changed Lift hashes invalidates exact comparison. [survey.json](results/survey.json) records the original inputs and summaries.

Use 50 ms nonoverlapping Hann windows at the file sample rate. Add left and right for mid and subtract them for side. Sum squared magnitudes in each band before taking log ratios. For each 1, 2 or 4 s block, discard incomplete blocks and reject total 20 Hz–11 kHz energy more than 18 dB below that recording's 90th percentile. Compute consecutive changes only for adjacent blocks passing the gate. Each array contains median balance, median absolute change and 90th percentile absolute change in dB. Aggregate releases by song before comparing to the same song's Lift draft. A full-track median can shift because the arranger shortened the introduction.

## Nine performance trials

Use a JSON object keyed by song ID, with this shape for each local project. Remove the optional `fx_score`, `previous` and `bank` fields for a composition built without those inputs. Use an optional `kit` for external drums.

```json
{
  "example": {
    "brief": "session/brief.json",
    "session": "session/mix",
    "printed": "session/lift",
    "fx_score": "session/effects/score.json",
    "previous": "session/effects/mix.flac",
    "bank": "session/generated"
  }
}
```

```sh
python bench/layers/replay.py manifest.json new-results --jobs 1
```

Verify every parent first. The [nine paired results](results/planning.json) include the parent reconstruction errors, cue counts, abstentions, silent returns and measurements. In both drafts, keep all events, seeds and trims. For the second pass change only maximum ducking depths in dB for room (2 to 6.4), brush (4 to 6), bloom (8 to 8.1) and echo (10 to 11.5). This is the `layer-plan --protect-vocal` option. The session used for the manual revision is separate from the Lift print of that work.

## Full song experiment

Use the [producer guide](../../references/layers.md) with the original Memory composition and the [authored score](score.json). [first-plan.json](first-plan.json) preserves the pre-reservation idea. [reserved.json](results/reserved.json) keeps the same plan with the obstructing throw withheld. [pilot.json](pilot.json) and [score.json](score.json) are hand-edited alternatives. They are bound to the Memory composition and cannot be used with unrelated stems. The singer and clock do not change. Events carry absolute start and end seconds. The curated print leaves accents after the changed motif and only raises the upper backing in selected passages. The earlier automated trial and the two authored passes differ in multiple ways.

Use `layer-print --controls --pack-stems` in a fresh folder per pass. The receipt uses the existing EBU meter rounded to tenths. [compare.json](results/compare.json) uses FFmpeg loudnorm input measurements and [survey.py](survey.py) on each decoded full print. For an independent check run `ffmpeg -i mix.flac -af loudnorm=print_format=json -f null -` and read the input fields. The [excerpt manifest](results/audition.json) gives cut locations and final MP3 measurements. Isolated returns are boosted separately. They cannot be pasted back into the mix at the audition level.

The [audit](../../scripts/producer/layer_audit.py) filters each known pre-master signal to 1.5–4.5 kHz and calculates joint stereo RMS in 40 ms blocks. Active direct voice exceeds the larger of 0.003 and one quarter of its own 90th percentile. Active new returns exceed 0.00316228 broadband. The intersection defines a common mask for the four conditions. Subtract the dry lead from each pre-master to obtain its competing signal, including any lead copies. Return a flag if the band-limited wet signal exceeds half the lead RMS in that intersection. Mono fold measures downmixed RMS relative to stereo RMS. The numerical −140 dB floor denotes silence for the protected passage. Window gates, ducking depths and the reservation margins are local engineering choices. They are neither hearing thresholds nor a human rating scale.
