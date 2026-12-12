# Does the last return earn its place?

Drill Bench · 12 December 2026 · Automated listening study

[Use the return writer](../../references/returns.md) · [Song decisions](results/decisions.csv) · [External evidence](results/deam.json)

## 1  Three different questions

The new `evolve` command starts from the previously selected performance. It identifies three separated drum entrances, writes two complete alternatives, renders them against the same recorded singer and inspects the resulting audio. The research questions concern movement over time, preparation of an entrance and whether a surprising change serves the song.

**Ten works.** Nine had three eligible returns. The Perfect Pair had too few suitable separated entrances, so the command retained its parent. Nine incumbent masters plus 18 new masters gave 27 prints and 81 entry checks. Every complete comparison used matched levels. The maximum span per group of the ten encoded listening excerpts was 0.02 LU. The full 131-work catalogue was checked for integrity. These experiments cover a smaller production set.

| Musical question | Intervention | Finding |
|---|---|---|
| Does the ending lift? | Reduce early density, shape a pickup, restore more weight later. | The last entry contrast increases in all nine. Seven actually rise above the preceding four bars. |
| Can the singer arrive first? | Delay the kick and root, then return to the underlying rhythm. | All nine have increasing verified delays. Final waits are 640–890 ms. |
| Is a new response worthwhile? | Quote the singer in gaps. Change the register or order on later visits. | Fifteen phrases fit. A four-note melodic control produces unstable rankings. |

**First listen.** Start with the Suspension print of Chúc Phúc Cho Em. It clears the pairwise comparison against the incumbent Flow by +0.089 under the existing rule. Its +0.043 margin against Lift is too small and changes sign when a section is removed. The agent keeps Flow for delivery and preserves both new directions for listening.

**Strong counterexample.** In Thành Đô, the kick waits 175, 263 and 700 ms. The last Lift passage is still below its lead-in. The predicted change moves from −0.395 to −0.375. This is a slightly softer decline. The four-note answer at 4:30 is tested separately.

**Decision.** A new idea ranks first provisionally on seven works. No candidate beats every eligible rival robustly. All nine end in a hold. The local models provide no new human votes. No result here establishes release quality or what an audience will prefer.

## 2  Measuring an emotional arc

[Aljanaki, Yang and Soleymani](https://doi.org/10.1371/journal.pone.0173392) and the [DEAM manual](https://cvml.unige.ch/databases/DEAM/manual.pdf) distinguish arousal, the perceived activation in music, from valence, its positive or negative character. We use all 58 full recordings in the 2015 release. The averaged annotations start at 15 seconds and are sampled twice per second. We aligned 25,355 valid time points using a fixed 2.5-second response lag. Overlapping frames are correlated.

We extracted sixteen descriptors from decoded sound, including spectral energy, attack strength, spectral change and harmonic cues. After within-song scaling we calculated short and broad context and their difference. Two ridge regressions were fitted with a fixed penalty and equal weight per song. Each prediction excludes all tracks with the same artist string in the metadata. Forty-nine artist groups were available. This is an offline estimate using the complete recording.

| Check | Mean within-song Pearson correlation |
|---|---:|
| Continuous arousal estimate | 0.736 |
| Smoothed level alone | 0.588 |
| Same model at 17%, 50% and 80%, interpolated | 0.352 |
| Continuous estimate shifted by half a song | −0.186 |
| Six-second changes in arousal | 0.577 |
| Valence estimate | 0.060 |

The 95% artist-block bootstrap intervals span 0.685–0.783 for arousal and −0.074–0.188 for valence. Three samples form a controlled sparse baseline with the same regressor. They do not measure the older aesthetic selector's accuracy.

**Beyond loudness.** Within each work we compared moments at least ten seconds apart, within 1 dB of smoothed RMS level and separated by at least half a standard deviation in annotated activation. Per-song direction agreement averages 76.6% for the model and 59.7% for level alone. This is a selected subset of time points. The model cannot assign a listener's feelings or interpret a Vietnamese lyric.

**Deployment.** The [small production model](results/activation.json) is refitted on all 58 works for arousal alone. No DEAM recordings are included. The relative scale is normalized separately for each song. Use the curves to identify passages. A larger peak does not imply a better song. The model has no separate validation on Vietnamese drill.

## 3  What happens at the transition?

[Nieto et al., The Harmonix Set](https://ccrma.stanford.edu/~urinieto/MARL/publications/ISMIR2019-Nieto-Harmonix.pdf) provide beat and section annotations. We examined 912 works, normalized numbered labels, and counted transitions into a chorus from a different section. The 2,608 entrances include 1,164 directly from verses and 648 from prechoruses. There are 1,798 within 100 ms of the closest annotated downbeat. In 140 hip-hop tracks, 309 of 430 meet the same test. Section labels locate formal boundaries. They cannot tell us the timing of a kick or whether a transition sounds smooth.

**Timing.** The writer tries delays of 2, 4 and 8 sixteenths for the three visits. In the pilot the second kick crowded a snare at slot 4.25. The revised writer tries an earlier attack whenever the gap is under 60 ms. All nine middle entries moved to slot 3. Existing authored sub phrases are excluded. The writer respects planned cuts and checks melodic gaps against singing, existing replies and effects.

**Verification on the decoded master.** An initial full-band template sometimes latched onto low bass. We selected a 180 Hz high-pass filter and 60 ms template on four development works. The offline test requires normalized correlation of at least 0.30 and an attack within 20 ms of its written time. It searches slightly wider than a sixteenth. The controls use the same recording at half amplitude and with a timestamp one sixteenth early.

| Checks on incumbents | Initial | Revised |
|---|---:|---:|
| Four development songs | 9 / 12 | 12 / 12 |
| Five reserved songs | 13 / 15 | 14 / 15 |
| All entries | 22 / 27 | 26 / 27 |
| Shifted timestamps accepted | — | 0 / 27 |

Halving the level leaves every decision unchanged. Lo Người Ướt Áo at 1:22.36 remains unverified. Its match is weak despite an aligned peak. The revised method verifies 79 of 81 entries across all prints. These controls test known-kit alignment on our own renderer. General beat detection and naturalness are separate tasks.

**Context.** Inspired by [local audio novelty](https://www.audiolabs-erlangen.de/resources/MIR/FMP/C4/C4S4_NoveltySegmentation.html) and [McFee and Ellis](https://brianmcfee.net/papers/ismir2014_spectral.pdf), the comparison reports a nearby change of timbre alongside four-bar activation contrast. No bonus is given for an extreme change. The new local guard can stop a switch if a previously detectable kick disappears or estimated voice exposure falls by over 1.5 dB.

## 4  Is the surprise useful?

[Gold et al.](https://doi.org/10.1523/JNEUROSCI.0428-19.2019) and [Cheung et al.](https://doi.org/10.1016/j.cub.2019.09.067) relate musical pleasure to expectations and uncertainty. [Witek et al.](https://doi.org/10.1371/journal.pone.0094446) found a nonlinear relationship between syncopation and groove ratings. These findings motivate controls. They do not supply a preferred level of surprise for jerk drill.

**Expectation test.** A simple model learns each kick, snare and hat slot from eight preceding bars. The composition analysis reserves the final two lead-in bars for the preparation. It includes the information in missing attacks and reports landing cost relative to expected uncertainty. It skips sparse histories. Absolute values depend on grid resolution. Microtiming, timbre and the 808's pitch need other checks.

We tested a one-bar prediction on 17,033 bars from 364 eligible performances by ten players in the [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove). We averaged by performance and then player. Played bars average 0.469 bits per cell. Rotating the next bar by one sixteenth raises this to 1.165. Copying the previous bar lowers it to 0.375. A preference for the most predictable answer would favor a loop. Suspension raises final excess information in five of eight measurable songs and lowers it in three. One lacks adequate history.

**Melodic control.** We kept the lead, drums, harmonies and effects of Lift fixed in Thành Đô. The exchanged version swaps the first two pitches and preserves the ending, timing and dynamics. The third removes the response. We reopened each master and shifted the center of the same listening window.

| Musicality estimate | Center | 1.5 s earlier | 1.5 s later |
|---|---:|---:|---:|
| Written | 3.212 | 3.334 | 3.086 |
| Exchanged | 3.202 | 3.336 | 3.063 |
| Removed | 3.214 | 3.327 | 3.088 |

The ranking reverses. This example exposes sensitivity to context. It establishes no listener preference. Repeating the experiment across unfamiliar songs with human judgments of timing, musicality and intentionality would test the remaining uncertainty.

**Replay.** The [reproduction guide](reproduce.md) covers commands and licenses. This is a noncommercial research version using DEAM, the research kit and locally loaded aesthetic models. Reference audio, individual annotations and third-party neural weights are excluded.
