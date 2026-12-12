# Phrasing, naturalness and musical choice

The main improvement came from deciding how much rhythm belongs under the singer. A very small shift in a drummer's predicted attack time was a weak reason to change a production. On six works with released drill versions, keeping a sparse 808 under some quiet phrases brought the overall low-frequency share closer on five works. The previous automatic writer still tracked changes in bass energy better on five. **Listener preference, naturalness and professional readiness remain unmeasured.**

[Run the tools](../../references/expression.md) · [Song controls](results/songs.csv) · [Decoded audio measurements](results/prints.csv) · [Blind trial manifest](results/listening.json)

## What changed in the agent

The earlier composer could answer a detected return with three notes. The new planner keeps the same vocal, backing, drum library and existing replies and considers an entire sequence of decisions. It reads the original drum and bass stems, the singer's activity, the estimated harmony, recurrent calls and occupied effects. A phrase can carry the pulse, leave a rest, expose the upper drums, sustain a chord root, set up an entrance, add a pair of moving voices, echo or turn part of the theme, or move a reply into the 808. This is a deterministic music planner with hand-set utilities. It has no learned listener reward.

1. Split at changes in sustained accompaniment, strong returns and four-bar intervals. A quiet region needs two bars with drums below −12 dB and bass below −10 dB relative to their own 75th percentiles. Missing evidence from a silent stem disables that test. Preserve the old lyric recording and stem hashes.
2. Find opportunities using 10 ms vocal activity and the earlier answer and FX schedule. Exclude new replies over reserved cues. Consider theme rhythm, expansion, reversal, register, ending chord and adjacent intervals. Require two confident occurrences before proposing pitched statements. Quiet tails can cross a decaying note. A second-order dynamic program prices the last two actions and scores complete paths. A reverse pass measures the loss after forcing each available alternative and re-optimizing the rest. Listen to the smallest gaps first. The shortlist and weights can still exclude stronger musical ideas.
3. Apply expression separately. The notation preserves anticipations and rolls. Timing movement relative to the written attack is bounded by 8 ms and 8.5% of a sixteenth. The paired sub follows a kick, a clap follows its snare and downbeat kicks stay fixed. Articulation changes gain, hat decay, note release and small phrase-related timing shifts. An optional bass pass raises relative emphasis and extends stationary roots without entering written rests, cutting through the next note or stretching slides. Earlier sessions have no damping or bass change by default.

## Human performance evidence

[Gillick et al., Learning to Groove](https://arxiv.org/abs/1905.06118) paired stripped rhythms with expressive playing and used listening comparisons. [MIDI-DDSP](https://arxiv.org/abs/2112.09312) separated note specification, performance control and synthesis. We used those distinctions to build bypassable controls. [Davies et al.](https://doi.org/10.1525/mp.2013.30.5.497) found that adding systematic deviations often lowered perceived groove in their stimuli. [A Grid in Flux](https://doi.org/10.1093/mts/mtab013) discusses timbre and rhythmic perception in electronic music. [Witek et al.](https://doi.org/10.1371/journal.pone.0094446) found an inverted U for syncopation and pleasure in their drum breaks. These results motivated testing sparse alternatives and articulation without optimizing for maximum irregularity. None establishes a universal target for drill.

[Music Transformer](https://arxiv.org/abs/1809.04281) and [Theme Transformer](https://arxiv.org/abs/2111.04093) motivated retaining the theme over multiple sections and testing recurrence separately from diversity. This implementation uses explicit motif indices, local harmony and sequence search. It uses no weights from those models.

The [Groove MIDI Dataset](https://magenta.tensorflow.org/datasets/groove), Google LLC and Gillick et al., is licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We derived the [aggregate table](results/profile.json) and take-level errors from its v1.0.0 MIDI archive. The archive and original performances are excluded. The skill's separate [D1D-Turbo kit](../../assets/research-kit/LICENSE.md) is for noncommercial research. Recording and performance rights remain separate.

Select 4/4 beats. Limit errors around the nearest sixteenth to the smaller of 42 ms and 34% of a cell, retaining the strongest mapped hit per lane per cell. Require eight pulse observations and eight events per retained lane. Remove each take's median quarter-pulse offset and each lane's median velocity. Fit robust medians by lane, metric position, concurrent kick or snare and rapid same-lane repetition. Shrink sparse groups toward the parent group. The custom player split differs from the dataset's file split. Players 1–5 supplied 208 takes and 95,444 observations. Mean absolute errors below weight takes equally. Fixed timing is a simplified 0 / 8.5 / 0 or 12 ms kick, snare and hat rule. Flat velocity uses the lane median.

| Players | Takes | Hits | Grid ms | Fixed ms | Context ms | Flat velocity | Context velocity |
|---|---:|---:|---:|---:|---:|---:|---:|
| [6–7](results/validation.csv) | 111 | 25,545 | 14.435 | 15.022 | 14.391 | 18.437 | 18.143 |
| [8–10](results/test.csv) | 118 | 57,524 | 14.044 | 14.240 | 13.971 | 18.183 | 18.141 |

Only player 8 improved on both grid timing and flat dynamics in the last group. The other two worsened. These are conditional reconstruction errors after within-take centering. They do not evaluate the full renderer, predict preference or establish transfer from live drums to programmed drill.

## Song study and failures

Nine previous production cases served as development material. The first planner was then applied to *Thành Đô* by GUrbane, outside the nine. The earlier automatic writer placed its final note half a sixteenth past the end. Only that excess was trimmed to make an audible control. Song titles and artist names are identifiers. The engine has no case-specific lookup. Reference recordings are separate from the input sessions.

| Take | What the listener hears | Songs |
|---|---|---:|
| A | Previous automatic composition | 10 |
| B | A with playing changes only | 2 |
| C | New phrase choices with the initial playing rules | 2 |
| D | C with expressive playing, called Kinetic | 10 |
| E | Build with a possible earlier opening | 2 |
| F | Build with stronger and longer root notes | 2 |
| G | Flow with the same bass treatment as F | 10 |

A–D form the controlled comparisons on *Thành Đô* and *Chúc Phúc Cho Em*. The earlier take is the automatic writer. The manually arranged Five Notes performance from a prior study is a distinct recording. D was frozen before the new song trial. E followed inspection of the 69.20 s kick entry on that song. F and G followed reference inspection. All results for the latter revisions are development results. This benchmark has no independent final listener test.

**Detecting a break can lead to a bad musical rule.** Across all ten recordings, A put a kick or sub onset in 449 of 515 bars where both original rhythm stems were more than 20 dB below their respective strong levels. D did so in only 2 bars. Rotating the original accompaniment evidence half a song while keeping singer and form fixed returned 333. The check shares source features with the planner. It demonstrates sensitivity. Treating every break as a reason to remove the low end produced abrupt jumps in the decoded audio. G kept a low pulse in 397 quiet bars and 809 of 830 strong bars. Strong bars have both stems within 5 dB of their strong levels or higher.

**The new lines use different openings.** On nine development songs 21/165 prior pluck attacks, 11/235 Kinetic and 10/238 Flow landed within 60 ms of a high-frequency vocal onset candidate. The separate detector measures a 30 ms rise above 2.1 kHz using a 96th-percentile threshold, with peaks separated by 120 ms. Breath, leakage and consonants can all trigger it. On the transfer case the count changed from 0/9 to 1/36. There were 106 close Flow decisions in 544 segments. Real intelligibility needs a listening or transcription test.

**The low-end repair had a cost.** Fifteen editions cover six works. We took each work's median across its available releases, compared the absolute difference for that work, then took the median across works. Song lengths, arrangements and mastering differ. The previous writer stayed closer on some measures. The 38 prints were all measured at −15 LUFS integrated to meter precision, with a maximum true peak of −3.3 dBTP.

| Median absolute error in dB | A | D | G | G closer than A |
|---|---:|---:|---:|---:|
| 30–120 Hz share | 1.030 | 1.808 | 0.531 | 5/6 |
| Changes in 35–120 Hz share | 0.332 | 6.390 | 0.613 | 1/6 |
| 400 ms level range | 3.443 | 1.782 | 3.551 | 2/6 |

Use [the acoustic measurements](../multimix/acoustic.py) and [the motion measure](../effects/reference.py). Motion is the 90th percentile absolute change between neighboring audible two-second blocks. The range compares the 90th and 10th percentiles of active frame levels. No metric is a grade for creativity.

## Listen and reproduce

In *Thành Đô*, compare Flow at 0:11.30, Build at 0:45.20 and the first planner's entry at 1:09.20. Listen through 1:44–2:01 for the string response, thinning of the drums and the reply. Flow still sustains a similar accompaniment for 41 opening bars. That is a risk for repetition. The pluck plays F5, E5, C5 at 1:58 and reverses it to C5, E5, F5 at 3:26. On *Chúc Phúc Cho Em*, compare the bass and the exposed singer around 3:30. The current beat maps carry timing flags. Verify pickups and chord estimates by ear.

The private deck contains seven paired contrasts per song and one identical-audio control. Pairs compare A/B, A/C, A/D, C/D, D/E, E/F and F/G. The largest decoded loudness spread was 0.02 LU. The [short preview](results/preview.json) compares A then G at 1:44 on the song clock. Give the listener time to switch, identify the phrase and record the reason for a preference. No votes were collected.

```sh
python bench/expression/test_expression.py
python bench/expression/verify.py
python bench/expression/profile.py /path/to/groove-v1.0.0-midionly.zip /tmp/drum-profile
```

The last command takes the [official archive](https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip). The first two need no recordings. The replay checks the recorded candidate tables, decisions, performance summaries, hashes and printed study denominators. Full acoustic reproduction requires the original licensed recordings and matching separated sessions. Use [the instructions](../../references/expression.md) and [compare.py](compare.py) for those checks. The shipped [Kinetic](results/kinetic) and [Flow](results/flow) plans contain event data and decisions. No original or release audio is in this study folder.
