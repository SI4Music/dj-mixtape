# Reconstructing layers in a released drill mix

Use the released drill edit as the reference and the original performance as the audio source. Record the exact edition, the target time, the source phrase and the mix event you expect to hear. A plausible beat in the right genre can still put a crash, an 808 pickup or a vocal throw in the wrong place.

## Map the arrangement before adding effects

1. Mark the dry lead pickup, stressed syllable, answer, breath and phrase ending. Listen to the stereo release, a mono fold and the source phrase. Mark downbeats and half-time snares separately from high percussion. Keep a discrepancy in source edit, pitch or tempo as an arrangement issue.
2. Transcribe roles at the phrase boundary. Listen for a closed hit opening into a longer metallic tail, a reverse build, an impact, a short pitched answer, a held layer, a vocal double or an echo in the gap. Mark onset, length, pitch or noise character, left/right position and what drops out around it. Compare the preceding bar and the return of the hook. Distinguish an audible gesture from an inference about a sample or plug-in.
3. Design the smallest audition that can settle the discrepancy. Compare the earlier render, a spatial-only change, added sounds only and both together. If the revised version still has too many hits, mute or shorten the printed percussion for a separate audition. Use the original-derived vocal for any proposed send. A stereo master and separated estimates cannot establish a producer's actual track count.
4. Reopen the exported versions. Match integrated loudness with constant gain, check decoded true peak and keep one timeline when switching. For a blind comparison use the release as a named reference. Ask which revision recreates the pickup, accent and decay. Record the passage, playback system and listener judgment. Evaluate vocal diction and groove under the lead by listening.

## What this implementation transcribes

The earlier renderer has four buses, three synthesized drum voices, a fixed tonal articulation and one width control per bus. Its legacy mel analysis uses a mono fold with a 7.8 kHz ceiling. The legacy passage report also includes one broadband side-to-mid measurement.

The new score contains these independently auditionable elements.

| Element | Recorded controls | Render |
| --- | --- | --- |
| Space | Per-band residual side gain, signed centre-to-side projection and diffuse send at 2.4-second intervals | Three active bands above 220 Hz, complementary linear-phase crossovers and short decorrelated taps. The spatial change preserves the mono sum. |
| Metallic percussion | Sparse attack, duration, estimated upper-band colour, level and left/right balance | Deterministic noise in two high bands with a short inharmonic ring. An open-tail or short-hit label describes its envelope. |
| Rising texture | Sustained high-frequency rise and missing energy in both the accompaniment estimate and the master | A shaped stereo noise buildup at the measured time. |
| Pitched answer | A sustained narrow peak in the estimated accompaniment that the earlier accompaniment underrepresents | Sparse plucked or held notes with attack, release and pitch. Dense chords and source-specific sample identity remain unresolved. |
| Optional upper-drum cut | Start, end and attenuation where the earlier drums and master both exceed the release | Short reduction above 4.2 kHz in the original-derived drum bus. The lead bus stays out of this operation. |

The score contains rounded low-rate controls and musical events. The renderer uses the checksummed earlier master produced from the original recording. The optional cut also needs its original-derived drum bus. Each variant has a target-free replay check. The public audio is loudness matched after rendering.

## Meters and their interpretation

| Measure | Definition and decision it supports |
| --- | --- |
| Upper-accent F1 | Detect upward changes in 5.8–16 kHz on a 10 ms grid. Match events one to one within 40 ms. Inspect missed and extra events independently. A high-band event can be a vocal consonant. |
| Tail-depth error | At each released high-band accent, measure the level in the following 90–290 ms relative to its first 70 ms. Report mean absolute discrepancy in dB. Another overlapping hit contributes to this measurement. |
| Air-band error | Time-aligned level discrepancy in 9–16 kHz after whole-track RMS normalization. At known injected controls, also measure the expected event and empty windows separately. |
| Stereo width and pan | In six bands from 170 Hz to 16 kHz, inspect 370 ms blocks where the release band is active. Compare side-to-mid and signed left/right power ratios. Width alone treats a mirrored soundstage as identical. |
| Section change | Select the four strongest release-only changes at least seven seconds apart. Compare pre/post changes in seven bands. These acoustic landmarks can be an intro, drop, fill or ending. A human can mark a separate structural or lyrical cue. |
| Pitched texture | Compare normalized 12-class energy in 220–2250 Hz on the full masters every 100 ms. Distance is one minus cosine similarity. It can miss octave, voicing and articulation errors. |
| Vocal tails | Match the end of a periodic lead within 100 ms on both estimated vocal buses and require 450 ms without detected voicing after each matched end. Compare mono 300–4500 Hz energy at 70–210 and 230–430 ms relative to the prior vowel. Late unvoiced consonants, breaths and separator bleed can all contribute. |

Fit uses separate source estimates for event selection and coarse controls for space. Test features are measured on reopened full masters with a different grid and frequency partition. The target is available during transcription by design. The catalogue holdout measures transfer of the same rules across recordings. It does not measure blind source-to-style prediction. No combined percentage represents arrangement fidelity.

The optional drum-cut experiment keeps its revision eligible for listening when high-accent F1 increases and tail-depth error falls against the combined mix. Low-attack F1 may fall by at most 0.01. Width and transition error may rise by at most 0.30 dB each. This gate was fixed before measuring the cuts. Eligibility is a screening decision for a particular rendering.

## Reproduce the study

Use the prepared full-pair directory from the parent reconstruction procedure and its already rendered baseline. Python dependencies are NumPy, SciPy, SoundFile, SoXR and praat-parselmouth. FFmpeg provides MP3 encoding and loudness metering. Run from this directory. `WORK` points to the pair manifest and per-song folders, `STUDY` to a writable work directory and `ROOM` to the new layers subdirectory inside the mounted listening room.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python controls.py --work "$WORK" --out "$STUDY/controls.csv"
python study.py --work "$WORK" --out "$STUDY" --jobs 2
python drum_edits.py --work "$WORK" --out "$STUDY" --jobs 2
python vocal_depth.py --work "$WORK" --study "$STUDY" --out "$STUDY"
python vocal_send.py --work "$WORK" --study "$STUDY" --out "$ROOM"
python audio_pack.py --work "$WORK" --study "$STUDY" --out "$ROOM" --catalogue ../results/full-recordings.csv
python publish_data.py --work "$WORK" --study "$STUDY" --out "$ROOM" --results ../results/layers
```

For a target-offline replay of the combined mix, run `python layer_render.py --baseline earlier.wav --score layers.json --out replay`. For a cut audition, place the earlier master, drum bus and edited score in a new directory as `baseline.wav`, `drums.wav` and `score.json`. Run `python drum_edits.py --replay DIRECTORY`. The output is `edited.wav`. The parent procedure verifies the earlier master itself from the original vocal and accompaniment.

Use the control table to check whether a proposed meter detects a known change on the same background. The removable-tail controls deliberately place three generated tails on top of an actual release passage. The in-place control, gain change, left/right swap, shortened tail, misplaced and extra tails, swapped phrases and wrong pitched notes test different failure modes.

The vocal-send trial uses two filtered repetitions of the preceding source vowel at 300 and 440 ms. Choose eligible endings and set send gain using only the 70–210 ms window. Reserve the 230–430 ms window for testing. An unlabelled comparison against the released mix tests whether the modelled repetition sounds appropriate. [Measured vocal send trials](../results/layers/vocal-send.csv)

## Sources

- Differentiable Mixing Style Transfer measures spatial width and imbalance alongside spectral and dynamic mixing attributes. It motivates distinct width and signed-position measurements. [Vanka et al., Diff-MST](https://sai-soum.github.io/projects/diffmst.html)
- Fitzgerald describes time–frequency evidence for separating harmonic and percussive material. Horizontal or vertical structure is evidence for a sound class, with ambiguity in mixtures. [DAFx, Harmonic/Percussive Separation Using Median Filtering](https://www.dafx.de/paper-archive/details/DsmIVcydPX66AuaqEmKyTQ)
- Programme loudness and true peak provide the playback matching measurements. Controlled subjective comparisons require a reference, defined listening conditions and actual listeners. The browser trial is an informal comparison. [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770/en) · [ITU-R BS.1116](https://www.itu.int/rec/R-REC-BS.1116/en)
