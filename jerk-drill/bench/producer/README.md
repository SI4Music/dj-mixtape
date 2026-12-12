# Producer sessions

The updated skill can plan a song from the original recording, print competing performances and document what it changed. It can also revise a mix that already follows a released recording. The two tasks use separate inputs and different tests.

[Listen to the full sessions](https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/producer/) · [Blind listening test](https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/producer/blind.html) · [Run the workflow](../../references/producer.md)

## What the tests cover

| Test | Cases | What was actually done |
| --- | ---: | --- |
| Catalogue | 131 | Historical original and remix links across genres |
| Eight-bar stress test | 112 | Rendered two different isolated rhythm beds at each saved source tempo. 94 used a readable original cue for bass estimates. The other 18 tested timing with drums only. |
| Release revision | 18 | Reopened the full archived reconstruction and matching edition, tested two automation depths, then regraded full prints. |
| New arrangements | 9 | Separated nine originals, screened 648 hook performances and rendered nine complete phrase edits, including six V-pop songs. |
| Authored retry | 1 | Reworked the previous Gia Huy session and measured a failed attempt, a repair and a mix revision. |
| Real listening responses | 0 | No preference model was trained on these recordings. Browser tests used separate artificial responses. |

The rows overlap. There are 18 paired full recordings, not 131 usable pairs. “Paired” refers to the archived edition specified in the catalogue. Some editions differ from the linked video. No result here is an untouched artist holdout. The nine new sessions used the originals only at render time. Previous exposure to some songs and the case-driven tuning preclude a blind generalization claim.

## A failed revision and a repair

On *Thương Nhau Đến Thế*, the original-derived vocal was already cut to the 110 BPM Jerk Drill × Synth Club timeline. The previous dry lead nulls exactly before bus processing. Reprise added a three-note answer built from a 261.7 Hz vocal fragment at 19.95 s, changed the kick and bass articulations, and ducked the upper percussion during the singing. It missed the reference attack pattern despite a similar event count.

| Render | Low attacks detected | F1 within 50 ms ↑ | Log-mel error in dB ↓ | Two-second level correlation ↑ |
| --- | ---: | ---: | ---: | ---: |
| Published reference | 218 | 1.0000 | 0 | 1.0000 |
| Skip, prior mix | 220 | 0.9269 | 5.194 | 0.9740 |
| Reprise, rejected | 216 | 0.3456 | 5.403 | 0.9788 |
| Recall, restored low band | 220 | 0.9361 | 5.235 | 0.9751 |
| Balance, further mix pass | 221 | 0.9294 | 5.128 | 0.9779 |

Recall applied a zero-phase crossover to the difference between the new rhythm and the previous performance. It retained Skip below the crossover and blended the new higher percussion back in. Balance then applied six slow controls estimated from the release. Recall has the closest low attack pattern. Balance slightly reduces the overall spectral discrepancy relative to Skip. An older Glass mix still has lower spectral error at 5.087 dB. These are trade-offs. The attack detector sees peaks in the 45–170 Hz envelope and cannot identify a particular instrument with certainty.

Independent HDemucs separation followed by pitch tracking found a lead within one semitone on 89.17% of the target's voiced frames for Balance, compared with 89.31% for Skip. Bass pitch agreement was 87.12% for both. The vocal result slipped to 87.43% on the return, from 88.74%. The pitch check provides no direct evidence of improved diction. Listen at 0:19, 1:49 and 2:56. The four full MP3s in this session measure −20.0 LUFS integrated each.

## Original-only arranging

The engine estimates a clock, bar roots, vocal activity, energy and repeated harmonic patterns. Six two-bar drum patterns, four bass articulations and three palettes are printed against the same eight-bar bed. The three kits come from 72 measured one-shots. The internal baseline favors fixed levels of syncopation, bass coverage and energy movement. The second ranking adds vocal onset support, clap interference and articulation-dependent bass duration. It chooses two distinct pockets with different bass articulation on the same kit. The phrase edit combines them, revises the ends of lines and reduces selected bright hits under vocal attacks.

On the first three V-pop recordings the fixed ranking chose Swing with Punch and palette 2 every time. Across nine final grids the primary choice changed on seven songs. The old ranking used four distinct combinations of pattern, bass and palette. The new one used seven. Increased variety alone does not establish musical quality.

| Original | Primary pocket and bass | Second pocket and bass | Hook cue | Unresolved bars |
| --- | --- | --- | ---: | ---: |
| Chúc Phúc Cho Em | Swing / Punch | Space / Slide | 3:17.32 | 7 |
| Thương Nhau Đến Thế | Cut / Slide | Swing / Tie | 4:34.42 | 16 |
| Lo Người Ướt Áo | Swing / Punch | Drag / Late | 3:01.92 | 11 |
| LAVIEM | Cut / Punch | Drag / Late | 3:46.76 | 13 |
| Sự Thật Đã Bỏ Quên | Swing / Punch | Cut / Late | 3:37.36 | 11 |
| Vết Thương | Swing / Punch | Cut / Tie | 3:54.38 | 6 |
| The Perfect Pair | Drag / Late | Skip / Punch | 1:43.92 | 3 |
| Viva La Vida | Drag / Late | Skip / Punch | 3:15.28 | 3 |
| Zeehale Muskin | Swing / Tie | Cut / Slide | 6:45.60 | 60 |

The clock on Sự Thật Đã Bỏ Quên exposed two unusually long beat intervals. Cumulative phase agreement fell to 55.56%. A robust fit to the downbeat timestamps estimated 180.006 BPM on the double-time grid. 98 of 99 markers landed within 50 ms of this line with a 95th percentile error of 17.5 ms. The fitted residual measures consistency with the estimated markers themselves. The new grid selected a later hook and the whole song was rendered again. The nine final runs exclude this superseded first try.

The nine full edits total 43.57 minutes. They preserve source duration and measure between −13.9 and −12.5 LUFS integrated with a maximum true peak of −2.3 dBTP. Seven have clock warnings, including the repaired case. A total of 130 out of 1,720 bars lack a reliable root. The renderer leaves them unpitched. Only three pitched response events fit LAVIEM. Check whether a different answer or some deliberate vocal editing would help. The upper drum energy weighted by lead activity decreased on six songs and increased on three. That proxy is not a word-recognition test. The prior versus edit hook residual after gain matching was at least 0.4986. The gain-only control in the 112-case test nulled in all cases.

The public room includes seven full original-length edits alongside the 110 BPM session. The two extra V-pop test cases without accessible drill targets are included in the local evaluation. Five of nine original file digests match the historical pinned files. Four were current public downloads with different bytes. They are excluded from any claim of bit-identical source replay.

## Reference-conditioned revision

The reference path accepts an existing, sample-aligned arrangement. The release contributes five coarse power ratios and a stereo-width difference every two seconds. Automation is smoothed, limited to ±4 dB per frequency band and ±2 dB for the side channel. Recombination uses only the candidate's complex spectrum. Both the 55% and 100% passes compete with leaving it alone. Only calibration windows influence depth selection. The gates limit losses on width, bass attacks and envelope error. These thresholds are engineering choices.

On alternating two-second intervals, windows centered from 0.03 to 0.97 s supply the controls. Centers from 1.07 to 1.93 s are reserved for a finer 16-band check. The songs and neighboring passages are related, so this checks local transfer. The frozen full-song grader separately compares 48 log-mel bands at two resolutions and 50 ms low attacks. The full-song grade includes calibration passages.

| Measure across 18 aligned prints | Median before | Median after | Better / worse / same |
| --- | ---: | ---: | --- |
| Alternating-window spectrum error, dB ↓ | 4.227 | 4.092 | 18 / 0 / 0 |
| Alternating-window envelope error, dB ↓ | 2.124 | 2.063 | 12 / 6 / 0 |
| Alternating-window side-to-mid error, dB ↓ | 4.755 | 4.192 | 17 / 1 / 0 |
| Alternating-window low attack cosine ↑ | 0.611 | 0.605 | 10 / 8 / 0 |
| Full-song log-mel error, dB ↓ | 5.387 | 5.232 | 18 / 0 / 0 |
| Full-song low attack F1 ↑ | 0.5902 | 0.6072 | 10 / 7 / 1 |
| Full-song level correlation ↑ | 0.9771 | 0.9853 | 13 / 5 / 0 |

Keep both onset diagnostics. One measures continuous attack strength in selected windows and the other matches discrete events over the whole track. Inspect the arrangement again when attacks regress. The revision does not write missing notes or effects.

## Listening and model policy

The deck has 11 randomly ordered A/B pairs with randomized sides. Three compare aligned sections from the authored case, seven compare phrase edits against fixed-priority drafts and one repeats identical audio. The MP3 excerpts were reopened with FFmpeg. Maximum pair spread was 0.01 LU and the highest true peak was −6.24 dBTP. Minimum exposure is three seconds per side. Choices include both, neither and unsure. Reason, timestamp and comments support a subsequent edit. The browser saves nothing remotely. A user can inspect the HTML, so this is hidden-label listening rather than tamper-proof blinding.

The optional Bradley–Terry-style model uses regularized logistic regression on differences in measurable features. Only directional votes on eligible creative pairs contribute. Identical audio, comparisons with a released master and neutral decisions are excluded from fitting. Synthetic tests stay outside the study. The initial guard requires 80 directional decisions, 7 artists and 12 session IDs, then at least 40 training and 12 test observations. Test artists and session IDs are disjoint from training. The model must beat chance log loss and exceed 50% accuracy. These are operational thresholds, not proof of expert consensus. A session is not a verified individual. No producer panel, independent genre ratings or physical playback checks have been completed.

## Reproduce the checks

The package includes scores for previous studies, the new scripts, case IDs, hashes and grid CSVs. It excludes commercial song audio and model weights. Run the [producer workflow](../../references/producer.md) with the identified source and archived beat CSV. For the aligned revision, AUDIO is the existing directory with case_id/full/target.mp3 and case_id/full/reconstruction.mp3. PRINTS denotes the earlier [production review](../production_review/README.md) output. Use the reconstruction dependencies for the frozen grader. Use a new work directory for a fresh run. The rerun utility can resume completed cases when input and output hashes match.

```sh
export OPENBLAS_NUM_THREADS=1
python bench/producer/test_producer.py
python bench/producer/transport.py --manifest "$WORK/sources.json" --results "$WORK/transport.csv"
python bench/producer/rerun.py --audio "$AUDIO" --output "$WORK/revised" --results "$WORK/revision.csv"
python bench/producer/reprise.py --session "$PRINTS" --out "$WORK/reprise"
python bench/producer/recall.py --session "$PRINTS" --previous "$WORK/reprise" --release "$AUDIO/db-731eb26433/full/target.mp3" --dest "$WORK/repair"
python bench/producer/crosscheck.py --audio "$AUDIO" --revised "$WORK/revised" --skip "$PRINTS/skip.wav" --reprise "$WORK/reprise/reprise.flac" --results "$WORK/crosscheck.csv"
```

The source manifest is a JSON object mapping case IDs to local original recordings. Omit it for a clock-only test. For the creative summary, evidence.py expects sessions/CASE/brief.json, sessions/CASE/new, originals/CASE and grids/CASE-beats.csv under --work. Use --release, --skip and --balance with three separated directories for the optional pitch comparison. Results contain raw search records, all 112 transport controls, revision and crosscheck tables, the nine individual review files, study manifest and empty feedback baseline.

All work here uses the noncommercial drum research kit described in the [credits](../../assets/research-kit/LICENSE.md). Owners retain their recording rights.
