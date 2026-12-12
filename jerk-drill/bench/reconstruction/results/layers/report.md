# Arrangement and effects in the drill reconstructions

The study covers 18 complete original-to-release pairs from the 131-pair catalogue, including 6 V-pop recordings. Every comparison uses the identified drill release as its target. The listening room offers 24 twelve-second passages, six complete V-pop comparisons and one eight-second vocal-send trial. All releases, earlier versions and revisions in a comparison use constant gain. The maximum decoded spread was 0.06 LU and the highest true peak was -1.23 dBTP. [Listen to the reconstructions](index.html)

## What the earlier evaluation missed

On each of 18 real release passages we introduced known mistakes. The median legacy mel error was 0.000 dB after swapping left and right. The signed pan meter moved by 1.30 dB. Removing three known cymbal tails changed the legacy mel score by 0.034 dB while median low-attack F1 was 1.00. In the actual event windows, 9–16 kHz error rose to 20.40 dB. These generated edits establish what each meter can detect on a real musical background. They do not identify the instruments in a release.

| Known edit on the same background | At expected tails, 9–16 kHz error | At three other windows, 9–16 kHz error |
| --- | ---: | ---: |
| In place | 0.00 dB | 0.00 dB |
| Remove three tails | 20.40 dB | 0.02 dB |
| Shorten three tails | 14.32 dB | 0.02 dB |
| Delay by 320 ms | 18.98 dB | 0.00 dB |
| Add three tails at the other windows | 0.02 dB | 18.88 dB |

Moving three known pitched notes up one semitone produced a median local pitch-class distance of 0.259. Swapping two two-second phrases produced a median aligned legacy error of 2.73 dB. Identity and a 6 dB gain reduction returned zero error at the published precision on the gain-invariant measures. [All 216 calibration rows](controls.csv)

## Which changes brought the reconstructions closer

The same transcription rules were applied to all 18 recordings. Space only changes bandwise width and signed position. New sounds only adds timed metallic hits and tails, rising noise and sparse pitched answers. Combined applies both edits. Every earlier master was verified in the preceding study from original audio and a numeric arrangement. All 18 combined renders and 18 upper-drum-cut renders replayed byte for byte using the original-derived inputs and numeric controls. Exact recreation of the published producer session remains unverified.

| Complete recordings, track medians | Earlier | Space only | New sounds only | Combined | Closer with combined |
| --- | ---: | ---: | ---: | ---: | ---: |
| Bandwise stereo-width error (dB) | 6.74 | 3.55 | 5.58 | 3.40 | 18/18 |
| Signed pan error (dB) | 0.87 | 0.81 | 0.85 | 0.81 | 12/18 |
| 9–16 kHz error (dB) | 6.11 | 5.90 | 5.01 | 5.03 | 16/18 |
| Upper-accent F1 (higher is closer) | 0.855 | 0.852 | 0.873 | 0.868 | 16/18 |
| Upper-accent tail-depth error (dB) | 5.26 | 5.08 | 4.77 | 4.62 | 18/18 |
| Section-change error (dB) | 5.12 | 5.38 | 4.45 | 4.63 | 13/18 |
| Pitch-class distance | 0.04782 | 0.04782 | 0.04747 | 0.04747 | 18/18 |
| Low-attack F1 (higher is closer) | 0.585 | — | — | 0.586 | 2/18 |
| Legacy mono mel error (dB) | 5.39 | — | — | 5.27 | 18/18 |

The base kit uses three synthesized drum sounds. A layer count is a poor proxy for reproducing their timing or timbre. A high-band detector also hears consonants and other bright sounds. The units above describe specific properties of the master. Listener preference, intelligibility, groove and actual producer track counts remain unmeasured. [Full-track data](recordings.csv) · [Time-marked passages](passages.csv)

| Group, earlier → combined | Stereo width error, dB | Tail-depth error, dB | Upper-accent F1 | Section-change error, dB |
| --- | ---: | ---: | ---: | ---: |
| V-pop | 6.084 → 3.139 | 5.155 → 3.887 | 0.860 → 0.879 | 4.960 → 3.919 |
| Catalogue holdout | 8.229 → 3.590 | 5.286 → 4.558 | 0.867 → 0.880 | 4.960 → 4.632 |

The 4 catalogue holdouts used the same rules as the development tracks. Each named target was available to the transcriber. Selection of a winning version on its own scores gives an optimistic estimate of performance. For that reason the main table compares the fixed combined intervention to the earlier version on every song.

Section-change error increased for The Perfect Pair, Mr. Saxobeat, Shape of You, Poker Face, Viva La Vida. The cut experiment reduced upper-band energy on the printed drum bus near surplus hits. Only 7/18 trials met the joint accent, tail and guardrail criteria. The blind player retains the earlier version and chooses the cut trial as its challenger only on those 7 songs. Both revisions remain available with labels. [Score events and replay receipts](scores-and-replays.csv) · [Playback meters](playback-levels.csv)

## Two passages to hear

**Chúc Phúc Cho Em, 2:24–2:36.** This diagnostic was fixed in the preceding study. The earlier version reproduced 32 detected high accents, missed 7 and added 29. The combined pass reproduced 33, missed 6 and added 19. Tail-depth error changed from 9.29 to 5.72 dB. Its whole-track low-attack F1 remained 0.349. This leaves part of the drum-and-bass phrasing unresolved. [Hear the same 12 seconds](index.html#db-6bbc63b179/1)

**Thành Đô, 1:41.32.** At this matched phrase ending, late vocal energy relative to the vowel measured -13.0 dB on the release estimate and -27.1 dB on the reconstructed lead. A filtered repeat of the source vowel brought the late value to -20.2 dB. Its gain was set using only the earlier 70–210 ms window. The 230–430 ms window was reserved for checking it. Listen for the colour of the tail and whether its repetition feels natural under the beat. [Hear the vocal-send trial](index.html#db-ef80c14546/vocal)

## How far the vocal evidence reaches

Only 55 endings in 10/18 recordings met the shared voicing and energy criteria. Just 2 eligible endings came from V-pop. Across the eligible endings, median late-tail error was 7.07 dB after the spatial and instrumental changes. A known filtered-window echo control added to the same lead changed the late window by a median 15.46 dB. Separated voice estimates can include breaths, backing vocals and interference.

The source-vowel send was tested only at the 21 endings whose early tail was at least 3 dB too quiet. These came from 4 songs. At the later window, median error moved from 6.88 to 3.22 dB. Only 12/21 improved. The example on Thành Đô was chosen for investigation after the initial diagnosis and is a separate audition. These observations cannot identify a particular delay unit, judge word clarity or establish a preferred version. No human preference results were collected for this study. [Ending coverage](vocal-coverage.csv) · [Measured endings](vocal-endings.csv) · [Send experiment](vocal-send.csv)

[Measurement and rendering method](method.html) · [English production skill](../jerk-drill.zip)
