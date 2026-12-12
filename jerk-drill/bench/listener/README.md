# When should the song change?

Drill Bench · Listening experiment · 12 December 2026

[Run the listener](../../references/listener.md) · [Decision table](results/decisions.csv) · [Public listening controls](results/med-songs.csv)

## 1  A decision that can be challenged

The agent reopens competing stereo masters, identifies the best and weakest passages for each change, and can write two alternative rhythm parts for a repeated phrase. The most useful result in this test was a refusal to replace the current version merely because an edit made it less repetitive.

**Scope.** We compared 32 existing full prints of ten songs, using the same singer within each comparison. Each song included the earlier automatic arrangement (A), Kinetic (D) and Flow (G). Two also had Build (F). Flow was the incumbent throughout. These are development comparisons, including a song used for transfer in the earlier performance experiment. No new human judgments were collected on these prints.

| Decision | Balanced setting | Main objection |
|---|---|---|
| Thành Đô | Change to Build | Earlier voice exposure falls. The return is close. |
| Vết Thương | Change to Kinetic | Flow wins the early passage. Movement priority gives a hold. |
| Eight remaining songs | Hold Flow | No arrangement defeats every eligible rival clearly. |
| Two separate phrase tests | Keep each original phrase | Neither rewrite clears the decision rule. |

**Thành Đô.** Against Flow, Build's three signed margins are +0.410, +0.341 and +0.003. Mean sampled musicality rises from 3.60 to 3.82. The early estimate of vocal contrast falls by 1.06 dB. The enjoyment model leans away from Build on the return. This is a reason to check the later section and the singer even after choosing Build. All three priorities select Build.

**Vết Thương.** Against Flow, Kinetic scores −0.125, +0.196 and +0.531. The last return carries much of the case for changing the arrangement. When movement takes priority, the decision becomes a hold. A hold provides no evidence that listeners prefer Flow.

**What the evidence supports.** The system automates a first pass, identifies objections and retains a comparison print. Its neural components show modest agreement with external listening data. The full decision rule has no measured human accuracy on jerk drill. No reference remix, popularity count or listener annotation was supplied to the generator or used to fit these weights.

## 2  How much to trust a model

**Different mixes of the same work.** We matched 205 files by SHA-256 to the [recovered Mix Evaluation Dataset](https://rd-conx.github.io/med-web/). The [original paper by De Man and Reiss](https://www.brechtdeman.com/publications/pdf/DAFx-17.pdf) motivates matched comparisons. This recovered edition covers 20 works and 16 artist groups. The [existing MED protocol](../multimix/research.md) excludes missing and possible self-ratings, averages repeated observations and removes ties. There are 5,354 eligible rating rows and 20,221 derived comparisons of 830 distinct mix pairs. They are correlated observations.

Each model sees one centered excerpt at common RMS. Each participant panel gets equal weight within a song, then each song gets equal weight. Model ties receive half credit. Intervals are 5,000 artist-block bootstrap percentile intervals. No fitting took place.

| Rule on MED | Agreement | 95% interval | Coverage |
|---|---:|---:|---:|
| Audiobox content enjoyment | 57.5% | 53.8–61.7% | 100% |
| Audiobox enjoyment with production quality | 58.4% | 53.1–63.6% | 100% |
| Four LAION attributes combined | 56.0% | 50.6–61.9% | 100% |
| Both families, every comparison | 58.8% | 53.8–64.1% | 100% |
| Both families, screened comparisons | 63.0% | 56.4–70.0% | 58.8% |

The last row applies the same margin and model disagreement checks to one excerpt. It excludes the vocal, pulse, multi-passage and tournament rules. It retains 11,721 comparisons. Coverage uses the same panel and song weighting. Agreement is recomputed on retained panels. Screening changes the population, so these values do not establish an accuracy gain on the same examples. Four songs still fall below chance on this subset. ColdStar reaches just 32.6%. Repeated listeners across artists and model training overlap remain possible.

**MusicPrefs.** [Huang et al., ICML 2025](https://arxiv.org/abs/2503.16669) distinguish musicality from audio fidelity and show weaknesses in common distribution metrics. We processed the first of twelve [instrumental audio shards](https://huggingface.co/datasets/i-need-sleep/musicprefs) in file order. The shard contains 132 clips of 5.11 seconds, 164 of 10.242 seconds and 124 of 29.92 seconds. Audiobox heard the central ten seconds or the unpadded clip when shorter. The original replay helper padded short clips with zeros. We corrected that helper after checking the saved outputs. Of 420 clips, 208 pairs matched both filenames, systems and prompt hashes in the published ratings. We removed ties separately.

Content enjoyment agrees with 65.9% of 185 musicality decisions (worker bootstrap 61.5–69.6%). Production quality agrees with 59.6% of 166 fidelity decisions (56.3–64.8%). On 48 pairs where the two human choices oppose each other, content enjoyment follows the musicality choice 64.6% of the time and production quality 45.8%. Nine workers and a single shard limit generalization. The longer song model was excluded from this short-clip test.

## 3  From criticism to a different performance

**Music-specific evidence.** [Meta Audiobox Aesthetics](https://arxiv.org/abs/2502.05139) separates content enjoyment, production quality, complexity and usefulness. We record all four. [SongEval](https://arxiv.org/abs/2505.10793) supplies the five dimensions learned by [LAION Music Aesthetics](https://huggingface.co/laion/music-aesthetics) on 2,399 English and Chinese songs. Naturalness, musicality, coherence and memorability influence selection. Clarity stays available for diagnosis. Five heads share one encoder and count as one family.

[SongBench](https://arxiv.org/abs/2604.25937) separates vocal, instrument, melody, structure, arrangement, mixing and musicality. That distinction motivates separate checks for the singer and the rhythmic contour. We did not run its model. [MixAssist](https://arxiv.org/abs/2507.06329) grounds advice in an actual production exchange. Here the corresponding unit is a specific timestamp, a testable change and an audio comparison after rendering.

**A local experiment.** Each test starts from the previously heard Flow arrangement, independently of the full-song winner. We rendered four new full masters. Push displaces drum accents, then changes density. Withdraw creates space before rebuilding. Both preserve the singer, pitched replies, string and pluck notes, external FX plan and the chart outside the eight bars. The model evaluates the edited passage at its center and with boundaries shifted ±1.5 seconds. The same local rhythm estimate is used across those views.

| Work and start | Version | Repetition | Enjoyment | Musicality |
|---|---|---:|---:|---:|
| Thành Đô · 0:16.94 | Flow | 0.920 | 7.484 | 2.498 |
| | Push | 0.554 | 7.423 | 2.496 |
| | Withdraw | 0.559 | 7.338 | 2.523 |
| Chúc Phúc Cho Em · 0:12.30 | Flow | 0.785 | 7.765 | 3.363 |
| | Push | 0.463 | 7.725 | 3.062 |
| | Withdraw | 0.528 | 7.801 | 3.314 |

For Thành Đô the first edit leads by just +0.071, with a contrary enjoyment estimate. For Chúc Phúc Cho Em the ranking of Withdraw and Flow changes with the crop. Both holds follow from the frozen rules. Repetition can provide continuity. A lower similarity value alone has no preferred musical meaning.

**Failure probes.** In two central passages, halving amplitude left all normalized scores unchanged. Reversal, a 1.2 kHz low-pass filter and repeating two seconds fifteen times all reduced enjoyment, production quality and musicality. On Thành Đô the extreme repeat lowered musicality by only 0.12 out of five. These two examples test sensitivity to gross faults. They do not establish sensitivity to subtle timing or an intentional hook.

## 4  Inspect and reproduce the experiment

**Analysis.** For full songs at least 162 seconds long, sample centers are 17% of the duration, the hook plus five seconds clipped to the 36–62% range, and 80%. Shorter songs use three evenly spaced centers. Each excerpt becomes mono at 16 kHz and normalized RMS. Audiobox takes the central ten seconds and Music Whisper takes thirty seconds. This is a custom inference protocol. It samples long-range structure sparsely.

We scan the whole stereo file against the aligned dry lead. The 950–4,400 Hz voice estimate uses a median transfer gain over active 50 ms frames, then compares estimated lead energy to the residual. Shared stem leakage, reverb and compression can bias it. Repetition compares low-band and bright attack contours two bars apart. Pulse uses the spread of local attack energy. Its chosen target is an engineering assumption.

**Policy.** Differences are bounded to ±1 before weighting. The balanced rule assigns 36% to Audiobox, 34% to the LAION family, 15% to estimated vocal exposure and 15% to pulse and repetition. The first family uses 80% enjoyment and 20% production quality. The second uses 40% musicality, 25% naturalness, 20% coherence and 15% memorability. [The code](../../scripts/producer/verdict.py) specifies scales, alternate priorities, technical vetoes and tie handling. These are design choices, with no probability interpretation.

A challenger needs an average margin of at least 0.085 against every eligible rival, support above 0.025 on two of three views, a positive remaining margin when any single view is removed and no family with average opposition beyond 0.10. Technical vetoes check playback level, true peak, mono fold and lead retention. Overlapping song windows prevent a switch. The local comparison uses shifts as a sensitivity check on one passage.

**Replay.** Start at the skill root. The saved evidence supports 324 combinations of input order and priority without audio or model downloads. For the rating checks, obtain the [MED archive](https://raw.githubusercontent.com/rd-conx/med-web/7fe67aea18128d0b9beac79bb017ab1f0125192a/data.json) and [MusicPrefs ratings](https://huggingface.co/datasets/i-need-sleep/musicprefs/blob/main/human_preference.csv). Both are hash checked.

~~~sh
L=bench/listener
python "$L/test_listener.py"
python "$L/verify.py"
mkdir -p replay
cp "$L"/results/*-features.csv replay/
python "$L/benchmark.py" med med-data.json replay
python "$L/benchmark.py" prefs human_preference.csv replay
~~~

To regenerate features, follow the [model setup](../../references/listener.md), install DuckDB, and use [the MED audio sources](../multimix/README.md) and MusicPrefs shard 00000. Supply model and output folders after the source path.

~~~sh
python "$L/extract.py" med med "$MODELS" replay
python "$L/extract.py" prefs train-00000-of-00012.parquet "$MODELS" replay
~~~

**Next validation.** Freeze ideas and the decision policy before testing unfamiliar artists. Compare the same sung phrase with several independent arrangements. Include matched loudness, an identical control, ties and a separate choice for musical preference. Report disagreement and coverage by artist. Keep decisions about lyrical meaning and longer emotional arcs open until tested.
