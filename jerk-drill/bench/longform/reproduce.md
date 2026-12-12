# Reproduce the long-form experiments

The English skill includes aggregate results, the interval and role counts, the listening template and test programs. Run from its root with Python 3.12, NumPy, SciPy, SoundFile and Mido. Use FFmpeg for decoding and audition preparation. Only the optional Same-Brief download needs DuckDB. The checks require no outside recordings.

~~~sh
L=bench/longform
python "$L/test_longform.py"
python "$L/verify.py"
python scripts/produce.py memory --help
~~~

## Replay the empirical work

Review the [pinned source URLs and hashes](common.py). The download step retrieves two GitHub archives and two CSVs from OSF. Alternatively place already downloaded files in the input directory under the names shown there. Use an empty replay folder.

~~~sh
L=bench/longform
mkdir -p replay/in
python "$L/common.py" replay/in
curl --fail --location https://codeload.github.com/urinieto/harmonixset/zip/64abeb509429e73d74559fb98e621dac866efea1 -o replay/in/harm.zip
python "$L/order.py" replay/in/harm.zip replay/order.json replay/section-history.json
python "$L/recall.py" replay/in replay/recall.json replay/intervals.json
python "$L/forecast.py" replay/in replay/forecast.json
python "$L/probes.py" replay/in replay/probes.json
python "$L/pleasure.py" replay/in replay/pleasure.json
~~~

Harmonix ZIP SHA-256 is `80125bc3d747d2bf594c137c3c4cf084ec4be8093f765c44a5e8b73de4a3af71`. Compare the new parameter files to `assets/section-history.json` and `assets/intervals.json`. The independent probe test reads the shipped interval counts. The forecast evaluation always retrains on its training fold.

Download the [Same-Brief recordings and published labels](https://huggingface.co/datasets/henry-raomusic/same-brief-text-to-music-eval/tree/c652c5b43ad13305ca4a4e293e2050a948c79a26). The decode step checks the source hash, uses the original audio files in the Parquet and refuses to replace already decoded songs.

~~~sh
base=https://huggingface.co/datasets/henry-raomusic/same-brief-text-to-music-eval/resolve/c652c5b43ad13305ca4a4e293e2050a948c79a26
curl --fail --location "$base/parquet/samples.parquet" -o replay/in/samples.parquet
curl --fail --location "$base/data/scores_raw.csv" -o replay/in/scores_raw.csv
python "$L/decode.py" replay/in/samples.parquet replay/mono
python "$L/audio_eval.py" replay/mono replay/in/scores_raw.csv replay/audio.json
for k in order recall pleasure probes forecast audio
do
  cmp "replay/$k.json" "$L/results/$k.json"
done
~~~

Expect numerical differences with a different decoder or math library. The studies are exploratory. Except for the cued-note ranks, percentile intervals use 5,000 fixed-seed resamples of the indicated artist or song means. The cued-note analysis recomputes pooled Spearman correlations on 2,000 melody-cluster resamples. Resampling saved predictions omits training-set uncertainty. Intervals do not adjust for multiple analyses.

## Design details

1. **Structure.** Use the section list from each Harmonix file. Remove silence and end tokens, numeric suffixes and capitalization. Preserve consecutive repeats. Use the [mapping and smoothed backoff](../../scripts/producer/form_memory.py). Exchange walks between three matching roles. Deduplicate alternatives within each song. The strict control preserves triple counts and the first two tokens. Score total role information over the entire path. Lower cost favors the original when it occurs on the published path. Average ties as one half. The application clock collapses adjacent bars with identical labels, so literal role statistics can differ from the benchmark.
2. **Phrase retrieval.** Use the repository's aligned melodies, meter list and both human label files. Ignore rests as attacks, retaining their elapsed time. Uppercase X is a unique distractor. Require enough attacks for the prefix plus a withheld note on every eligible phrase. Exclude questions with an eligible return closer than 16 bars. A tie receives the fraction of valid earlier matches. Absolute onset means elapsed grid units from the first note. The interval score uses exponential decay with a two-semitone scale. Combine with log inter-onset ratios at .68/.32 and then blend .75 of that score with .25 absolute pitch proximity. Positive matches are excluded from the difficult subset if any has a literal score of one. The challenge tests a supplied phrase boundary. Unmarked motif discovery remains open.
3. **Continuation.** Include every uppercase phrase with five pitched attacks, including first appearances and unique X. Learn a 25-bin distribution of pitch steps using zero, one and two preceding intervals. Discard training contexts with under 16 examples. Interpolate with 40 prior counts. The history model uses matching interval suffixes up to four notes within earlier phrases with higher weight at the same phrase position. A separate conservative model requires three matching opening notes, exact pitch steps and a ratio of largest to smallest timing scale of at most 1.25. The fallback is the prior. No target note or subsequent phrase labels condition the predictors.
4. **Probes.** [Omigie et al., experiment 2](https://doi.org/10.1016/j.neuropsychologia.2012.02.034) includes the information-content field used as an external comparison. Align the explicit response row to the MIDI stimulus by melody and one-based note number. Assert the pitch matches. Use the preceding MIDI pitches and average raw numeric responses per item. The source's A and C groups each have 12 participants. Report them separately as well as together. The probe sets and hypotheses differ from those of the chord studies.
5. **Pleasantness.** Align the [two Cheung tables](https://osf.io/5fk2q/) after excluding chord one. Use the published mean acoustic descriptors and IDyOM values. Discard the listener IDs, post-song valence and arousal from predictors. Standardize only on the training stimuli. Fit an intercept and ridge with penalty 10 separately for each target. Lagged inputs are chord descriptors, never listener responses. Pad missing histories with the first observed descriptor in that stimulus. Calculate the published-rating contrast by minimum-cost Hungarian assignment with a 51.15-unit caliper. A transition can participate once in the matching. Adjacent transitions can share a chord. The two cohorts are distinct. Song-level intervals retain this dependence.
6. **Sound.** Convert to 12 kHz mono. Within two hundred millisecond Hann windows spaced by 50 ms, measure 12 pitch classes and 16 frequency bands. Pool every half second and center log shapes within the song. Exclude windows with fewer than 75% active cells. Compare the mean diagonal similarity with the cosine of pooled features. Preserve all full four-second blocks and discard a final partial block. The study uses fixed seconds while the skill uses half bars, so the two scales are analogous. The full recording sets the spectral center. This measurement is retrospective. Only note and section predictions are causal in time.

## Rebuild a writing experiment

Follow [the plan and print commands](../../references/memory.md). Use the selected prints from the earlier [ten-song benchmark](../listener/README.md) for the audit. G, F and D denote Flow, Build and Kinetic. The [table](results/drill.csv) records hashes and the strongest 16-bar pairs. Each row counts source-prefix operations from `against_vocal`, original first-pitch-sequence repetitions 16 or more bars later, and plucks without a positive template margin. For the four-way example use the earlier [Lift](../arc/README.md) chart of db-ef80c14546 and [this plan](example.json). The first diagnostic used cue slots 10, 11.5 and 13 at bar 154. The revised version delays them by 1.25 sixteenths.

[Study measurements](results/session.json) add decoded verification to the listening builder's manifest. Use take 00 as the common file, 10 for the cue windows and 01 for the reply. Within each selected window use linear 35 ms fades in and out and replace its interior. This makes take 11 a controlled reconstruction. The actual unspliced 11 render is separately audited. Hash the first 50 and final 8 seconds of stereo float32 output in the reference decoder. Other browser decoders may differ in absolute values. In the actual player compare equal-context and equal-ending sample arrays within the same decode. The common audio is intentional. The recorded masters themselves need not cancel outside an edit due to mastering.

The underlying session and private vocal recordings are outside the skill archive. Its [saved trace](results/return.json), MIDI example distributed separately, listening manifest and diagnostics allow inspection. Exact reprinting requires the matching original assets and clock. No listener votes have been supplied for the new experiment.

## Credit and scope

The aggregate transition and interval counts are derived from [Nieto et al., Harmonix Set](https://github.com/urinieto/harmonixset) and [Dai et al., hierarchical structure analysis](https://github.com/Dsqvival/hierarchical-structure-analysis). Repository notices are included for [Oriol Nieto](LICENSE-Nieto.txt) and [Shuqi Dai](LICENSE-Dai.txt). Associated recordings have separate rights. [Pearce's research archive](https://github.com/mtpearce/musical-expectation-data) and [Cheung et al.](https://doi.org/10.1098/rstb.2022.0420) supplied experimental data for aggregate comparisons. [Henry Smith, Same-Brief v1.0](https://doi.org/10.5281/zenodo.24384754) is [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Changes include resampling, feature extraction, block permutations and grouped agreement statistics. Respect the existing kit, neural model, recording and research license terms for the rest of the skill.
