# Drill Bench

[Layers, depth and room for a vocal](layers/README.md) · [Producer guide](../references/layers.md) · [Reproduce the checks](layers/reproduce.md)

[Does the variation earn its place?](context/README.md) · [Compare whole lead-ins](../references/context.md) · [Replay the evidence](context/reproduce.md)

[When a phrase returns](longform/README.md) · [Use musical memory](../references/memory.md) · [Replay the listening studies](longform/reproduce.md)

[Can a listener choose the better arrangement?](taste/README.md) · [Review a decision](../references/taste.md) · [40 challenges](taste/results/drill.csv)

[Emotional arcs, transitions and surprise](arc/README.md) · [Use the return writer](../references/returns.md) · [Ten-song review](arc/results/decisions.csv)

[Automatic listening and selection](listener/README.md) · [Use the listener](../references/listener.md) · [Song and phrase decisions](listener/results/decisions.csv)

[Performance and phrase decisions](expression/README.md) · [Run the tools](../references/expression.md) · [Ten songs](expression/results/songs.csv) · [Prints and references](expression/results/prints.csv)

[Vocal motifs, new grooves and harmony](composition/README.md) · [Composition tools](../references/composition.md) · [Per-song controls](composition/results/songs.csv)

[Effect generation and backing experiment](effects/README.md) · [Agent tools](../references/effects.md) · [Per-song changes](effects/results/balance.csv)

[Compare several mixes of one song](multimix/report.html) · [Methods and reproducible pilot](multimix/README.md) · [Academic foundations](multimix/research.md)

Use the multi-mix task to study alternative arrangements, check public-response confounds and calibrate automated judgments against external ratings. Keep a single named target for reconstruction.

[Full-track reconstruction results](reconstruction/results/assessment.md) · [Listen at the same release timestamp](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/)

The primary task for a named pair is to recreate its specific released drill mix from the original. Supply the registered target during analysis, render the reconstruction separately, and compare both at the same target timestamps. The [release reconstruction workflow](reconstruction/README.md) includes full-track rendering, decoded-audio checks, a stock-rhythm comparison and matched listening exports. The [recording ledger](reconstruction/results/coverage.csv) gives the available audio edition or missing role for every catalogue entry.

[Drill Bench 02](agent_eval/assessment.md) tests a mixing agent with hidden faults, calibrated source-separation measurements, known and unrelated phrase controls, and musical decisions on anonymous source excerpts. The [agent evaluation protocol](agent_eval/README.md) includes the research, runnable tools and listening method.

A case starts with an identifiable source recording and a public drill arrangement of the same song. The earlier source-only experiment withheld the published arrangement until grading to test independent production decisions. Its results provide a baseline for that task. Questions of release fidelity use the registered recording edition throughout analysis and grading.

## Corpus and splits

Each row in `corpus.csv` represents one composition. The two recording links, exact upload title, uploader or recording credit, audience observation and evidence URL stay with that row. For this edition an upload qualifies at 100,000 reported views or plays, or by a place on NhacCuaTui's Vietnamese remix Top 50. Counts refer to the particular upload on the collection date. Several listeners may account for multiple plays. A chart position is local to its named chart. Producer uploads are eligible. A creator's use of “official” in a video title carries no additional weight.

The source genre describes the source recording. The target style follows the release's own description. Use the explicit jerk and hybrid cases when testing a jerk-specific claim. Title and credit establish a song-level link. Identical vocal takes require separate confirmation. Exclude standalone type beats, medleys of several songs and tracks whose only documented connection is a sample of another work.

The split is reproducible from the primary source artist. Songs by that artist stay together. You may see the same remix producer in both splits. Use development cases to choose changes and reserve holdout cases for a frozen version. Keep the corpus SHA-256 with every run. Preserve failures, missing recordings and undecided votes in their original denominators.

## Earlier source-only evaluation

1. Record the renderer and groove-library hashes and the baseline production recipe. Give the arranger the original only. Document manual grid, harmony, vocal-isolation and arrangement work when present. Save the candidate and production plan before examining the target waveform or opening its mix.
2. Check the original and published drill recording for the same lyric or melodic phrase. Mark the beginning and end separately in each recording. A remix may change tempo, key, vocalist, section order or where a pickup lands. An automatic cue proposal needs a listening check. Mark an unmatched phrase as such and exclude it from matched-phrase preferences.
3. Use constant gain for the source, candidate and target excerpts. Remeasure the actual audition WAVs. The maximum spread between their integrated loudness readings is 0.2 LU and the true-peak ceiling is −1.2 dBTP. Keep the playback volume fixed within a trial. Whole-song comparisons use one gain per entire recording so that transitions retain their level contrast. [ITU-R BS.1770](https://www.itu.int/rec/R-REC-BS.1770/en)
4. Play the original once. Then switch between the two hidden labels at the corresponding point in the phrase. On the first pass, tap the pulse and follow the vocal without looking at meters. Replay a specific bar to describe the difference. The worksheet accepts either side, a tie or an unresolved judgment. Identify the listening device, the time of the event and what changed. [De Man and Reiss, The Mix Evaluation Dataset](https://www.brechtdeman.com/publications/pdf/DAFx-17.pdf)
5. Check a sung hook, a dense verse and a transition or exposed ending when full renders exist. Listen in stereo, mono and on a real small speaker at a comfortable low level. Record which conditions were actually heard. Recruit additional listeners familiar with each source language and drill scene. Preserve disagreements across listeners and playback systems. [ITU-R BS.1116](https://www.itu.int/rec/R-REC-BS.1116/en) · [Pras, De Man and Reiss](https://aes.org/publications/elibrary/elibrary-page/?id=19463)

## Listening questions for creative arrangements

| Dimension | What the listener does | Evidence to record |
| --- | --- | --- |
| Song identity | Sing the pickup and follow the hook through the first beat change. | A recognizable line, changed stress, missing answer or shortened tail. |
| Drill pocket | Tap a steady pulse through one phrase and the restart. Listen for the kick arrival, displaced snare, bass release and the space before the next syllable. | The bar or syllable where a version pulls forward, drags or loses the pulse. |
| Vocal integration | Listen quietly. Follow word endings, plosives, natural vowel tone and the distance from the voice to the music. | A specific word onset or tail, double, harsh consonant, pitch smear or room change. |
| Low end and translation | Follow the 808 note and kick separately through a change of pitch. Repeat on mono and on a second device when available. | A lost bass note, cancellation, blurred attack or change in balance and its playback condition. |
| Arrangement over time | Listen through entrances, release before drops, repeated hooks and the outro. | An exact transition, a bar that needs breathing room or an intentional surprise that works. |
| Overall preference | After the individual checks, choose a version or record a tie. | The phrase and the trade-off that decided it. |

Groove and vocal character are distinct outcomes. A listener can prefer opposite versions on these dimensions. Chance identification of a label or recognition of a commercial recording can affect a trial. Record this in the notes. Compare eligible votes per song first, then report results per source genre and target style with their counts. Do not turn missing votes, unavailable audio or dissimilar sections into losses. [De Man and colleagues, Perceptual Evaluation of Music Mixing Practices](https://aes.org/publications/elibrary/elibrary-page/?id=17659)

## Frozen excerpt baseline

The runnable baseline tests the existing renderer with prepared inputs. For each available source, take an interior region, estimate a 4/4 pulse and beat phase from the source, isolate its vocal, bass and accompaniment with HTDemucs, and estimate a bass root per bar. The bundled groove uses eight bars alternating the shipped bounce patterns, with a turnaround. The baseline output tempo is 148 BPM. The selection and engineering settings are shared across songs. This gives every excerpt a repeatable starting point. The skill also supports producer-authored sections, patterns, samples and automation, as in the independent full-song “Có Em” case.

A machine run measures the input coverage, render completion, duration, true peak, tempo change, low-band energy share, transient contrast and midrange mono translation. A spectrum of the stereo master cannot isolate a singer. Use separated roles to locate masking hypotheses, and a lyric-aware listener to judge clarity. Scoring one interior excerpt leaves full-song arrangement, fatigue and transitions open. The style reference remains private until the candidate export. Report the signed differences with units and their sample sizes. A close numerical match cannot decide a listening preference.

See [the measured run](assessment.md) for the scope and results of this edition.

## Run the earlier creative baseline

Use the renderer environment with NumPy, SciPy, SoundFile and FFmpeg. The separator command needs a Python environment with PyTorch, Demucs 4 and the HTDemucs weights. Run these commands from the bench directory. The corpus and score sheet can be used independently of a local audio installation.

```sh
python fetch_media.py corpus.csv /path/to/media
python run_baseline.py --media /path/to/media --out /path/to/run \
  --separator-python /path/to/demucs-env/bin/python
python evaluate.py --run /path/to/run --media /path/to/media --out /path/to/session
python profile_pairs.py --media /path/to/media --out /path/to/session/full-pairs.csv \
  --duration-out /path/to/session/release-lengths.csv
python vocal_review.py --media /path/to/media --run /path/to/run --out /path/to/vocal-check \
  --separator-python /path/to/demucs-env/bin/python
python groove_review.py /path/to/vocal-check /path/to/session/groove.csv
python second_pass.py --media /path/to/media --primary /path/to/run --out /path/to/later \
  --separator-python /path/to/demucs-env/bin/python --session /path/to/session
python bass_experiment.py --run /path/to/run --session /path/to/session --out /path/to/bass-test
python kick_experiment.py --run /path/to/run --session /path/to/session --out /path/to/kick-test \
  db-6bbc63b179 db-731eb26433
python tempo_experiment.py --run /path/to/run --session /path/to/session --later /path/to/later \
  --out /path/to/session/tempo-experiment.csv
python build_player.py --session /path/to/session --coverage-out /path/to/session/coverage.csv
```

`fetch_media.py` uses the public download options on the linked NCT recording pages. The original and reference links in the catalogue also work as listening links. Source repairs made during intake have a separate ledger. The final catalogue includes them, so a fresh run can use the repaired media directly. The renderer records the source hash and cue, inferred roots, actual plan, audio and audit for each run.

Open `index.html` beside its audio directory. The catalogue can be filtered by artist, genre, target style and available trials. In the listening room the Original button plays the source. The A and B buttons keep the relative position within the phrase when switching. Playback stays at each recording's own tempo. The files use lossless encoding. The builder checks decoded samples against the loudness-verified WAVs.

If a browser restricts local files, run `python serve_player.py /path/to/session` and open the printed loopback address. Direct links such as `index.html#db-6bbc63b179-kick` open a particular listening trial. A session export includes the A/B identities for committed trials after the listener reveals the pair.

### Local recordings and additional passages

Use `add_trials.py` to add any locally supplied original, candidate and corresponding published recording. It also supports a second verse, a repeated hook, or an entire arrangement. Specify positive durations and start times independently in seconds. Give each trial a unique ID. Use the real corpus case ID for a published-target comparison. A source and two in-house revisions can be added under a separate trial kind. For aggregation use the names and kind in the example for candidate-versus-published trials.

```json
[{
  "id": "payphone-final-hook",
  "case_id": "db-c2c6e1e224",
  "song": "Payphone",
  "artist": "Maroon 5",
  "kind": "Published drill vs harness",
  "label": "Final sung hook",
  "cue": "Follow the pickup into the first downbeat.",
  "leftName": "Frozen harness",
  "rightName": "Published drill mix",
  "original": {"file": "original.wav", "start_s": 0, "duration_s": 12},
  "left": {"file": "candidate.wav", "start_s": 0, "duration_s": 12},
  "right": {"file": "published.wav", "start_s": 0, "duration_s": 12}
}]
```

Replace the example times with the actual cue boundaries. A timestamp in one recording can point to a different lyric in another.

```sh
python add_trials.py local-trials.json /path/to/session
python build_player.py --session /path/to/session
python summarize_votes.py listener-one.json listener-two.json
```

Set the listener and device, confirm that the phrase corresponds and record each preference before revealing the hidden labels. Notes and scores lock after a reveal. Export the session to keep the observations. The summarizer counts ties and splits explicitly. Repeated trials from one listener first resolve at song level. A song contributes once per dimension to its genre and style result. The human dataset begins empty.

### Measure interpretation

Reference cue search compares a sequence of twelve pitch classes across candidate start times, changes of speed and pitch shifts of up to four semitones. The window is provisionally usable at a normalized correlation of 0.45 and at least 0.08 above a shuffled-phrase control. A repeated chorus can match at several times. The listener can reject any proposed cue. `full-pairs.csv` describes three independent positions per recording for whole-track context. Only matched-phrase rows receive candidate-minus-reference differences.

Low energy is the percentage of measured 25 Hz–16 kHz stereo spectral energy in the 25–120 Hz bands. Bass-envelope spread is the 90th to 25th percentile ratio of 50 ms bass-band powers in dB. Peak-to-loudness is true peak minus integrated loudness for the excerpt. The vocal check runs the same separator on both stereo mixes and estimates the voice-to-remainder margin in 1–4 kHz frames with active singing. A margin can change with vocal tone, accompaniment, compression or separation error. Report a time and a listening observation before choosing an EQ or compression change.

The groove check subtracts the separated vocal, bass and accompaniment from each mix and measures its 45–170 Hz residual at 10 ms intervals. It detects peaks at least 100 ms apart, using 30% and 45% of a robust envelope range as prominence thresholds. A drum peak can include leakage or a resonant note. For each usable event it also measures the 35–130 Hz bass-stem power change from 70–20 ms before to 10–60 ms after the peak. Listen to the reported times and judge the recovery and next vocal entrance in context.
