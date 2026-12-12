# Release reconstruction

## Current default and archival replay

Use the [production review](../production_review/README.md) when diagnosing weak arrangements. The original catalogue results below document schema 1. Its 148 BPM pattern confounds tempo and groove for other tempos. Keep those results labelled as historical. Run a controlled rhythm comparison at the reviewed pace of the performance.

New scores use schema 2. Set `target/grid.json` to `{"bpm":110,"downbeat_s":0}` for the worked edition only. Verify the first downbeat, pickups, meter and drift before writing the corresponding values for another song. Without it, the automatic proposal searches 76–186 BPM using the concentration of beats and subdivisions. The estimated bar phase can be wrong even at the correct BPM. Treat every estimated grid as a draft. A score without a usable pulse gets an identity control. Exclude it from rhythm comparisons. For changing tempo or another meter, provide reviewed beat positions and render a custom control in the session.

The new detector infers kick, snare and hat independently from overlapping spectral context. Check its `drums` against `alternative_band_peaks`, especially for hats and high claps. Unreviewed pitched peaks remain available in `harmony_notes`. The automatic pass now starts with the original accompaniment alone. Set `harmony_mode` to `reviewed` with `reviewed_notes` as a list of `[seconds, duration_seconds, midi, strength]` after confirming a missing line. Save hand edits as a separate score and render with `rebuild.py`. Keep automatic proposals separate from final performances. For original behavior run `transcribe.py CASE --legacy` and replay the schema 1 score. Previously saved scores still use the archived synthesizer and clock.


The model-assisted V-pop case separates a missing high-register instrumental line from a new creative answer. It includes the YuE2 VAE effect, SheetSage2 scores, printable instruments and level-matched versions. [Model-assisted arrangement](creative/README.md)

Given an original and its named drill release, recover the producer's arrangement and mix decisions, render a new performance from the original stems and measure where the render differs from the release. A loop that happens to sound good can still be a poor reconstruction. [Catalogue coverage](results/coverage.csv) · [Measured full-track errors](results/full-recordings.csv)

The completed experiment includes a time-coded V-pop case study, the results for every playable pair, and a comparison to the fixed four-bar rhythm. [Reconstruction assessment](results/assessment.md) · [Listen to the releases and reconstructions](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/)


The arrangement-and-effects study adds a source-only spatial and percussion revision, known-edit calibration, held-out results and an aligned comparison with isolated changes. [Method](layers/README.md) · [Results](results/layers/report.md)

The low-end study connects agent evaluation, expressive drum transcription and listening research to an independently calibrated renderer and evaluation protocol. [Research synthesis](research/evidence.md) · [Results](research/results/report.md)

## Recording identity and signal path

Record the artist, producer credit, public recording page, exact audio edition, decoded duration and SHA-256 for each side. The catalogue can link a video and specify an audio-release edition of the same production. Small video intro and mastering differences remain possible. A producer posting that links directly to the catalogue video is labelled separately in the ledger. Alternate, sped-up or re-uploaded versions with unresolved identity stay outside the scored set.

1. Separate the original and target with the same pinned four-source Demucs model. Preserve the original stereo files. New separation jobs keep the direct drum estimate alongside the other three stems. Cached three-stem jobs and archival replay use the master minus the vocal, bass and other estimates. The score records the source for new runs. Re-separate in a fresh working directory for the direct comparison.
2. Estimate the pitch shift and original seconds per release second from vocal anchors across the song. Recover cuts, repeated passages and locally varying speed with a continuity-constrained search that allows jumps back into the original. Refine timing with short vocal articulation envelopes. Low-confidence locations need lyric confirmation.
3. Transcribe the target drum attacks and velocities, 808 pitches, note lengths, amplitude contours and slides. Extract pitched accompaniment notes, approximate kit decay and pitch, broad EQ, stereo width and half-second level changes. Save this numeric arrangement in `score.json`.
4. The renderer takes the score and the **original** vocal and accompaniment stems. It splices and warps the original performance, synthesizes new drums, bass and pitched accents, applies the measured mix choices and exports a stereo master. Its interface takes no target audio file. The score contains no target waveforms, spectral frames, residual audio or separated release clips. Each reconstructed track spans the full decoded target timeline.

The alignment search assumes one global pitch shift in the range −5 to +6 semitones and starts with a speed range of 0.60 to 1.90 source seconds per target second. It refines the rate and allows local timing variation within source spans. Rerecorded verses, key changes between sections, instrumental breaks and repeated hooks can defeat vocal alignment. The renderer uses three synthesized drum voices and one bass synthesis model. Untranscribed risers, producer tags, vocal doubles and unique samples can contribute substantial audible error.

For an instrumental source or a replacement singer, mark corresponding motif entrances and phrase endings in both recordings. Use those timestamps to author the source spans in the score and check an interior landmark before rendering. Identify manual anchors in the production notes. The measured catalogue run below uses automatic vocal maps.

## Measurements

Check decoded multichannel sample equality and fit one positive common gain for a stereo null test at zero lag. The waveform report includes both decoded PCM hashes. A sample-identical render or a pure gain change has zero residual after the fit. Small timing changes, different samples, polarity and lossy encoding can produce large residuals. Inspect the time-resolved and musical measures alongside this strict result.

Reopen the two masters and compare the same timestamps. The time-aligned log-mel error measures broadband RMS-matched mono energy in 48 perceptual bands at two analysis window lengths. Lower error means closer spectral content at those times. Low-attack F1 matches detected bass-region attacks in stereo masters one-to-one within 50 ms. This detector responds to bass and drums. A separate measurement compares the isolated rendered drums with the estimated release drums. The two-second level correlation describes broad dynamic changes and is reported separately from timing.

Vocal and bass pitch coverage count release-voiced frames whose rendered stem is voiced within one semitone. Unvoiced candidate frames at those positions count as misses. These use estimates of the released stems. They measure pitch agreement, while diction, the actual instrument sample, fine timing and reverberation still require audition. Inspect deviations at a named time before changing the arrangement.

The ablation holds the vocal edit map, harmonic bed, kit, coarse per-role mix automation and bass-root information constant and substitutes the earlier 148 BPM four-bar drum and bass pattern. The grader also checks the release against itself and against a 370 ms delayed copy. Duration is fixed by construction. Results describe fits to supplied targets. Keep the fitting reference available for this task and use fresh artists when assessing generalization of parameter choices.

For listening, switch between clearly labelled target and reconstruction at the same position. Full tracks and 12-second excerpts use constant playback gain. Reopen both encoded MP3s to verify a within-pair spread of at most 0.20 LU and a ceiling of −1.2 dBTP. Record errors in lyric occurrence, rhythm, bass articulation, timbre and transitions against the named release. A musical preference can be collected separately.

ITU-R BS.1770 defines the loudness and true-peak measurements used for playback matching. ITU-R BS.1116 describes controlled listening for small impairments. The local ABX uses a short excerpt and a browser. Equipment, training and repeated trials across listeners matter when judging subtle remaining differences. [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770/en) · [ITU-R BS.1116](https://www.itu.int/rec/R-REC-BS.1116/en)

The player can jump to the full-track passage with the largest measured spectral error. The passage table divides each track into consecutive 12-second windows using a single RMS gain per complete master. Energy, side-to-mid differences and low-attack timing are measured within each window. The jump selects the largest spectral error among windows at least eight seconds long with release level within 25 dB of its full-track RMS. A spectral mismatch can have several causes. Listen at that time and use the edit map and stems to identify the cause. [Time-coded passages](results/passages.csv)

Open the vocal edit map in the listening room to play the corresponding passage from the original stereo recording at its original speed and pitch. When an audition excerpt spans a cut, the player uses the longest source-mapped portion and displays the two sets of timestamps. The original passage is exported with constant gain and a measured peak ceiling. [Original listening cues](results/original-phrases.csv)

The optional ABX test uses the same gain-matched excerpt for ten trials. A and B are the labelled recordings. X is independently assigned to A or B with equal probability each time. The page withholds responses until the run ends. It reports correct identifications and the exact one-sided binomial probability for independent guessing, and lets a listener export the session. The public player schedules both excerpts on one Web Audio clock where supported. The offline player can also use native audio. Select different passages, fresh listeners and independent runs for claims spanning songs. A low score on this short test leaves perceptual equivalence unresolved.

An optional Vietnamese singing probe runs the same local Faster-Whisper Base decoder on the two masters and their vocal stems at three locations per V-pop song. Keep tone marks and count whitespace-separated orthographic tokens. Mark a target passage usable when its master and separated vocal each produce at least five tokens and their token edit distance is at most 40% of the master transcript length. On these passages compare candidate and target master outputs, and compare a candidate at a different location as a control. The filter uses only the target. These are model agreement counts. Human transcription and listening remain necessary to assess diction. [Vietnamese word probe](results/vietnamese-word-probe.csv)

## Reproduce

Use Python with NumPy, SciPy, SoundFile, SoXR and praat-parselmouth, plus FFmpeg with Rubber Band and libmp3lame. Use the existing Demucs environment for separation. Run these commands from this directory with the media, work and result directories selected for the run.

```sh
python prepare.py --media "$MEDIA" --work "$WORK" --coverage "$RESULTS/coverage.csv"
"$SEPARATOR_PYTHON" ../separate.py "$WORK/separation-jobs.json" --threads 3
OPENBLAS_NUM_THREADS=1 python run.py --work "$WORK" --results "$RESULTS"
python passages.py --work "$WORK" --results "$RESULTS"
python source_phrase.py --work "$WORK" --results "$RESULTS"
python verify_replay.py --work "$WORK" --results "$RESULTS"
python package.py --work "$WORK" --results "$RESULTS" --out "$PACK" --archive "$ARCHIVE"
```

Use `prepare.py --editions receipts.json` for additional verified recordings. Each receipt contains the catalogue case ID, role, file path, recording URL, title, duration and SHA-256. A producer cross-post receipt also carries the verified producer credit, linked catalogue URL and video ID. Raw persistent file paths and any service delivery parameters are local to the work directory. Use `run.py --case CASE_ID` for focused rerenders. The separate `rebuild.py --original-stems DIRECTORY --score FILE --out DIRECTORY` command reproduces the audio with the target recording offline.

For the documented kick experiment, run `refine_kick.py` with the same work and results and repeat `--case` for Chúc Phúc Cho Em, The Perfect Pair and Mr. Saxobeat using their catalogue IDs. Rerun `run.py` to refresh the table, then run the passage and replay checks. The experiment squares transcribed kick velocities. A changed score is selected for that recording only when whole-master spectral error falls, whole-master low-attack F1 holds or improves, and isolated-drum F1 increases. Both the baseline and tested render are retained in the work directory. [Before and after](results/kick-refinement.csv)

Run `word_probe.py --work "$WORK" --results "$RESULTS" --model "$LOCAL_WHISPER_BASE"` in an environment containing Faster-Whisper. The model revision is identified by SHA-256. Open `index.html` in an extracted listening pack or serve the directory with a static file server. Add `--web --all-full` to `package.py` for a site with full playback on every evaluated recording.

For the completed catalogue run, `assess.py --work "$WORK" --results "$RESULTS"` generates a Markdown report and an HTML version using Python-Markdown. The report verifies that each pair with both inputs has full-track measurements, a passage table and a successful source-only replay.
