# How closely the reconstructions follow the released drill mixes

The locked catalogue contains 131 original-to-drill pairs. Full recordings were available and verified on both sides for 18 pairs across 8 source genres, including 6 V-pop releases. The selected renders cover 50:03 of release audio. Decoded stereo samples match the published master exactly on **0/18** pairs. Each reconstruction can be recreated sample-for-sample from its transcribed score and two original stems on **18/18** pairs. [Listening room](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/) · [Recording ledger](coverage.csv) · [Source-only replays](source-only-replay.csv)

## Whole-track results

| Measure | Reconstruction, median (range) | Fixed four-bar rhythm, median (range) |
|---|---:|---:|
| Time-aligned spectral error in dB, lower is closer | 5.39 (3.94–8.83) | 6.61 (4.84–10.16) |
| Low-attack F1 within 50 ms, higher is closer | 0.585 (0.349–0.904) | 0.171 (0.089–0.240) |
| Two-second level correlation | 0.977 (0.856–0.997) | 0.957 (0.705–0.992) |

Transcribing the target rhythm improved low-attack F1 on 18/18 individual releases and reduced spectral error on 18/18. The fixed-rhythm alternative shares the original vocal edit map, harmonic bed, estimated kit and coarse mix automation. All self-comparisons produced zero spectral error and perfect detectable low-attack timing. Delaying the target by 370 ms produced median low-attack F1 of 0.139. [Individual tracks and controls](full-recordings.csv)

Estimated vocal frames within one semitone have median (range) 77.8% (48.1–88.0). Bass pitch agreement is 89.3% (71.7–97.2). Isolated low-drum attack F1 is 0.777 (0.281–0.996). The greatest spectral error is on **Mr. Saxobeat** at 8.83 dB. **Cookie** has the lowest estimated vocal pitch agreement at 48.1%. Full-length matching is enforced by construction. The vocal edit map can still choose the wrong occurrence of a repeated lyric.

## Measured recordings by source genre

| Source genre | Songs | Median spectral error, dB | Median low-attack F1 | Median vocal pitch agreement |
|---|---:|---:|---:|---:|
| V-pop | 6 | 4.72 | 0.576 | 81.1% |
| Indian film | 3 | 6.22 | 0.645 | 71.9% |
| K-pop | 2 | 6.14 | 0.602 | 65.0% |
| Pop | 2 | 5.47 | 0.548 | 71.9% |
| R&B / soul / funk | 2 | 4.54 | 0.653 | 81.1% |
| Alternative / indie | 1 | 6.25 | 0.428 | 79.7% |
| Dance / electronic | 1 | 8.83 | 0.904 | 69.0% |
| Rock / alternative | 1 | 5.72 | 0.885 | 83.4% |

Each value summarizes the specific recordings with both verified inputs. Several source genres have one recording in this run.

## A measured revision on Chúc Phúc Cho Em

The 3:00.75 target edition is Tachi Mix. The original vocal advances about 1.575 seconds for each release second across three main source spans, with a global pitch change of zero semitones. At release 1:11.4 the inferred source jumps back to about 0:20 and at 2:16.2 it jumps back to about 0:52. The listening excerpt at 0:35 includes approximately 18.8 seconds of original audio in 12 release seconds. The original-speed passage is playable beside the edit map. [Original cue times](original-phrases.csv) · [Published recording](https://www.nhaccuatui.com/song/eKRyC8JYZzdd) · [Target and reconstruction](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179)

Local vocal alignment and broad per-role EQ moved spectral error from 5.78 to 4.31 dB. Pitch agreement on the lead changed from 72.9% to 77.3%. Bass pitch agreement moved from 96.3% to 95.5%. Increasing the contrast between strong and weak kicks then raised isolated-drum F1 from 0.606 to 0.664 with final spectral error 4.30 dB. This score edit also improved The Perfect Pair. The test retained the earlier kick velocities for Mr. Saxobeat because its stereo results worsened. [Three kick experiments](kick-refinement.csv)

At 2:24–2:36, overall level differs by +0.01 dB and the rendered side-to-mid level differs by -5.54 dB. Only 7 of 19 release low attacks have a corresponding attack within 50 ms. A global gain change would leave the stereo ratio and attack timing unchanged. [Hear that passage](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179@144) · [All 258 passages](passages.csv)

## Vocals and listening

The Vietnamese probe examined 18 passages on 6 songs. The release master and its separated vocal met the fixed decoder-agreement filter on 2 passages. On these passages, the candidate master needed 36 token edits against 26 target transcript tokens. Rotating candidates to a different passage of the same song needed 34 edits. The control failed to favour the correct timestamps in aggregate. Diction remains unscored. [Per-passage decoder results](vietnamese-word-probe.csv)

In Chúc Phúc Cho Em at 1:24–1:36, the decoder returned 18 tokens on the release and 0 on the reconstruction. Median 1–4 kHz lead-over-accompaniment level in vocal-active frames was +2.72 dB on the release and +4.38 dB on the reconstruction. Check the actual phrase, consonants and time stretch here before moving the vocal fader. [Listen at 1:24](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179@84.38)

Encoded A/B levels differ by at most 0.02 LU within a pair. The highest decoded true peak is -1.38 dBTP. The blind ABX test can collect real listener discrimination on the same passage. Listener discrimination remains unmeasured in this assessment. Studio sessions, the producers’ original one-shots, exact effects and human-verified phrase maps are unavailable in this run.

## Scope and recording identity

15 evaluated targets use the catalogue audio edition. Another 3 use alternate-platform uploads where the credited producer links the exact catalogue video. The comparison uses the audio bytes identified in the ledger. Video leaders and mastering can differ. A search across 115 catalogue videos returned 330 alternate-platform candidates, including four postings that named the exact video ID. The slowed and reverberated Shape of You posting ran about 70 seconds longer and was excluded. [Edition checks](source-checks.csv)

The remaining 113 pairs are unscored. 95 have an original without verified full target audio, 4 have a target without the original, and 14 lack both. Artists and styles in the scored set have unequal representation. Each result is a fit to a known target, and the kick-velocity experiment selected its result on the same recording. [Catalogue coverage](coverage.csv) · [Measurement and reproduction procedure](../README.md)
