# When a phrase returns

Drill Bench · Musical memory, surprise and satisfaction · 12 December 2026

[Producer workflow](../../references/memory.md) · [Methods and reproduction](reproduce.md) · [Ten-song audit](results/drill.csv)

## 1  The rise and the landing

Listen at **3:26, 3:38 and 4:16** in the new Thành Đô study. A short plucked response appears twice. After another 27 bars, the singer leaves room for a call and a reply. Two versions end with exactly the same audio. Only their earlier cues differ. Is the response you expected also the one you wanted?

**The central finding.** A surprising event followed by a more familiar event was associated with a larger rise in pleasantness. The final level was much less conclusive. A producer can get a convincing rebound by starting low. That alone says little about how much the audience values the destination.

We reanalyzed [Cheung and colleagues, 2023](https://doi.org/10.1098/rstb.2022.0420) using their [published slider observations](https://osf.io/5fk2q/). Twenty-five people rated surprise. Another 39 rated pleasantness. We aligned the two groups by stimulus and chord after removing the first chord of each sequence. The resulting 1,009 events came from 30 pop chord progressions played with synthetic timbre.

| Comparison within a progression | Estimate | 95% interval |
|---|---:|---:|
| Correlation of mean human surprise with pleasantness | −0.267 | −0.365 to −0.167 |
| Larger rise after high surprise, matched pairs | +28.0 | +7.1 to +50.1 |
| Higher endpoint after high surprise, same pairs | +3.9 | −11.4 to +20.4 |

**How the contrast works.** Divide each progression at its own median human surprise. Compare high-to-low transitions with low-to-low ones. Match the current chords on the surprise group's mean rating within the same song, without reuse of a transition, within 5% of the slider range. The result has 160 pairs across 30 songs. The last two rows use the independent pleasure group's 0–1,023 scale. We give each song equal weight.

**Limits.** The matched endpoints still differ by 9.5 surprise units. Starting level, chord identity, preceding harmony, adaptation and slider inertia remain potential explanations. The original authors already allowed for response lag. We did not shift responses again. This is a descriptive follow-up. It cannot establish a causal benefit, a physiological release or the ideal ending for a drill song.

**Decision.** The new listening session asks independently about recognition, surprise, release and enjoyment. All four remain unrated for our new arrangements. The existing automatic selector retains its authority only within its previous scope.

## 2  What can be predicted in advance?

Uncertainty describes how many continuations are plausible before a note. Surprise describes the realized note under that distribution. One stable expectation can make a single departure conspicuous. A diffuse prediction can make the same departure feel ordinary.

**Models and human responses.** Using the same 30 sequences, we left one entire progression out at a time. The table gives the mean within-song Spearman correlation between predicted and observed listener means. Every model includes position and log position. Prediction uses the current chord's published descriptors where indicated. The targets are ratings after the chord sounds.

| Inputs | Surprise | Pleasantness |
|---|---:|---:|
| Position alone | .096 | .189 |
| Chord information content from IDyOM | .567 | .416 |
| Add entropy | .585 | .440 |
| Add interaction and two quadratic terms | .579 | .455 |
| Sensory descriptors alone with position | .441 | .527 |
| Combined cognitive and sensory descriptors | .641 | .595 |
| Also use the previous three events | .685 | .596 |
| Also model a drop in surprise and cross-event products | .685 | .593 |

**What changed.** Relative to the combined model, extra history adds .044 for surprise (paired 95% interval .015 to .076) and .001 for pleasantness (−.015 to .016). Sensory inputs include periodicity-pitch dissimilarity, dissonance, centroid and spectral complexity. Adding them to the information-only model changes pleasantness correlation by .179, with a paired interval of .106 to .253. That comparison also includes entropy and nonlinear terms.

**Check the alternative explanation.** The interaction and quadratic terms alone add .015 over the linear cognitive model for pleasure (−.016 to .049). This test has little power to choose the shape of an ideal surprise curve. The published models and experiments by [Cheung et al., 2019](https://doi.org/10.1016/j.cub.2019.09.067) and [Gold et al., 2019](https://doi.org/10.1523/JNEUROSCI.0428-19.2019) motivate conditional and nonlinear effects. They give no license to hard-code a single target for every song.

**Scale of inference.** The same listeners rated multiple sequences. The holdout is a new progression, without a new listener population. This analysis uses ridge regression and ranks, a different estimand from the authors' Bayesian mixed models. The released cognitive and sensory inputs themselves encode context. The extra three events measure incremental information. The chord regressions stay in the research directory. No chord-rating coefficient is applied to a pluck or a drum pattern.

## 3  Can the model tell which section came first?

A song can have plausible transitions throughout and still spend its most important idea too early. The question here is whether the history of a section helps identify the released ordering after local clues have been controlled.

**A musical puzzle.** In the [Mozart](https://doi.org/10.1177/1029864911409508) and [Haydn](https://doi.org/10.1177/1029864911423146) studies, listeners rearranged sonata segments. Responses could reveal sensitivity to grouping, direction and opening or closing gestures even when exact reconstruction was difficult. [McFee et al.](https://doi.org/10.3389/fpsyg.2017.01337) explain why multiple levels of structure matter when comparing annotations.

For our control, take three appearances of the same section type. Exchange the two intervening paths including their closing returns. For example, chorus → verse → chorus → bridge → chorus becomes chorus → bridge → chorus → verse → chorus. Every adjacent transition still occurs exactly as often. The stricter subset also preserves all contiguous triples and the opening pair.

| Held-out ordering test | All | Hip-hop | Same triples |
|---|---:|---:|---:|
| Songs with eligible alternatives | 784 | 100 | 282 |
| Unique alternatives within songs | 4,289 | 473 | 696 |
| Last role only | 50.0% | 50.0% | 50.0% |
| Last two roles | 72.0% | 70.9% | 50.0% |
| Last role and its visit count | 83.1% | 79.5% | 77.0% |
| Joint context with backoff | 82.3% | 80.7% | 76.3% |

We used the [Harmonix Set](https://github.com/urinieto/harmonixset) with 912 annotated tracks. Each score uses unseen artist-name groups across eight folds. Identical normalized test titles are excluded from training. Alternatives have equal weight within songs, songs within artists and then artists within the experiment. A tie gets half credit. These are three overlapping views of the corpus.

The combined model gains 26.3 points over a two-role history on the strict subset (95% artist interval 21.3 to 31.0). The simpler visit model slightly leads overall. The combined model keeps both grammatical and visit information available for diagnosis. The data do not establish its superiority over counting visits.

**Production consequence.** Keep the first and last gesture fixed while testing a different middle. Check how many times a listener has already heard the hook. This diagnostic measures familiarity with section patterns. It uses supplied section roles and ignores durations, singer identity and creative purpose. An intentionally early bridge may be the most interesting cut.

## 4  Recognizing a motif through change

[Dowling and Fujitani](https://doi.org/10.1121/1.1912382) separated exact pitch, intervals and contour in melody recognition. The practical distinction is audible when a singer changes key or a response migrates to the bass. We compare absolute notes, pitch steps and the ratios between attack spacings.

**The test.** We used [Dai, Zhang and Dannenberg's two phrase analyses](https://arxiv.org/abs/2010.07518) of the [POP909 corpus](https://arxiv.org/abs/2008.07142). Start from a marked melodic phrase. Reveal its first eight attacks. Retrieve a previous member of its family from at least 16 bars earlier, with another family competing. Labels determine eligibility and scoring. The matcher sees only attack times and pitches. The median nearest valid return is 26 bars in view 1 and 25 in view 2.

| Top match, averaged within song | View 1 | View 2 |
|---|---:|---:|
| Eligible songs and queries | 822 / 1,950 | 831 / 2,007 |
| Most recent eligible phrase | 44.4% | 45.9% |
| Absolute pitch and onset match | 97.5% | 97.3% |
| Relative steps and timing | 97.3% | 97.8% |
| Blend with absolute pitch proximity | 97.8% | 98.4% |
| Same blend, no exact positive match | 80.9% | 87.0% |
| Difficult songs and queries | 158 / 213 | 170 / 229 |

**Why the headline is misleading.** Most marked returns begin almost identically. In the difficult subset, the blend gains 2.2 points over literal matching in view 1 (−2.9 to 7.2) and 8.2 in view 2 (3.6 to 12.7). The advantage is sensitive to the annotation. With only four notes, hard-case agreement falls to 66.0% and 73.1%.

**Intervention.** Raise every query five semitones. The literal score falls to 36.4% and 37.5%. Relative recognition stays at 97.3% and 97.8%. The perturbation checks an invariant of the algorithm. Natural musical transformations include omissions and changes of rhythm, so this control is easier than real development.

**What is still missing.** Phrase boundaries were provided. Only known returns with a competitor entered this test. It says little about finding new phrases in a recording or getting a listener to remember one. When a short cell returns, the skill also names the transposition, reversal, rhythmic change or extension relative to the sung source. It separately checks the rendered instrument at its expected attack.

## 5  When memory becomes overconfidence

Predict the fifth note after four attacks, using only the earlier complete phrases and the four-note prefix. Here new ideas are included. Fit a background distribution of pitch intervals on songs 001–600. On the remaining 309 songs, compare that prior with memory of phrase starts in the last eight bars and all earlier phrases. The score counts the most probable interval as the prediction.

| Fifth-note accuracy | View 1 | View 2 |
|---|---:|---:|
| Eligible queries | 2,777 | 2,876 |
| Population prior | 31.9% | 31.8% |
| Eight-bar history | 49.1% | 50.3% |
| Full history | 71.4% | 71.6% |
| Full history, returning family only | 92.2% | 90.7% |
| Full history, new family only | 34.6% | 31.9% |

**Failure.** On new families, the log loss of full history rises from 2.85 to 2.96 bits in view 1 and from 2.87 to 3.10 in view 2 relative to the prior. Confidence in a misleading precedent makes a wrong answer costly.

**Intervention.** Keep a second forecast. Only trust song-specific conditioning when at least three observed notes match an earlier opening in pitch intervals and relative timing, with an earlier continuation available. Otherwise use the population distribution. This rule was designed after inspecting the first split.

**Transfer check.** Refit on 301–909 and examine 001–300. This is an internal check in the same corpus, with some earlier exposure through aggregate training and retrieval. The guard reduces new-family loss by .157 bits (95% interval .060 to .255) and .192 (.088 to .296). On recognized families it costs .117 and .094 bits. Overall accuracy declines from 71.0% to 68.8% and from 72.3% to 70.0%. Show both forecasts when they disagree.

**Independent perception check.** [Omigie et al.](https://doi.org/10.1016/j.neuropsychologia.2012.02.034) provide 2,049 explicit responses from 24 people to 86 cued notes in 30 hymn melodies. The frozen population prior correlates .580 with the mean rating per probe. Pitch distance reaches .399 and the study's supplied information content .742. The prior's gain over distance has a melody-resampled interval of −.023 to .397. The hymn test checks the prior only. It does not validate the adaptive model on drill.

**Writing decision.** If the listener has barely heard a phrase, a large error from the adaptive model is a reason to listen again. Keep the option of introducing a new idea. A melody that always predicts itself can be musically inert.

## 6  What survives the printed audio?

We measured timbral and pitch-class change on a half-second grid in [Henry Smith's Same-Brief v1.0](https://doi.org/10.5281/zenodo.24384754). Our 34 tracks span five briefs. Each eight-second window looks for its strongest counterpart beginning at least 24 seconds earlier. One version preserves order within the window. The other averages its features.

**A controlled disturbance.** Shuffle interior four-second blocks sixteen ways per song while keeping the first and last blocks. Work on features after decoding to avoid using edit clicks as a clue. The global average feature stays identical. A score above half means the original more often has stronger recurrence than its shuffles.

| Higher recurrence favors | Ordered | Pooled |
|---|---:|---:|
| Original over shuffled passages | 73.5% | 12.5% |
| Higher human structure score | 54.1% | 55.4% |
| Higher human overall score | 45.3% | 50.4% |

The first test has a 95% song interval of 60.5–85.5% for ordered recurrence. Random mixtures of sections can become unusually similar under pooling. The human results compare untied song pairs within each listener and brief. Three lay raters in a shared session judged contrast, a memorable chorus and the naturalness of beginnings and endings. Ordered agreement varies from **35.2% to 75.0%** by brief. Strong repetition is a poor substitute for those criteria.

**Ten existing drill arrangements.** We separately re-opened the selected masters and charts. All ten contained a repeat of the first statement's pitches at least 16 bars later. Of 105 statements, 62 began with the source pitches or their transposition under a common-prefix comparison. Two reversed the compared source notes and 41 used other contours. These are authored parts, distinct from vocal repetition already in the recording.

The pick template tested at the written attack beat eight alternative pitches for 256 of 271 pluck notes. Fifteen require inspection. Six are in Thương Nhau Đến Thế. A matching waveform can be perceptually masked. A losing template can be caused by interference. Compare the line in isolation and in context before changing its level.

**One place to listen.** In the new Thành Đô master a strong sixteen-bar acoustic recurrence connects 1:09.20 and 2:39.54. The later pluck experiment runs from 3:26 to 4:17. A judge listening only to the most similar choruses could miss the actual writing decision.

## 7  Four versions of the same return

The new arrangement starts from the saved Lift study of Thành Đô. The sung source motif is F–E–C. We keep its descent in the final call, then answer in one of two directions. At 3:26.12 and 3:38.42 the higher plucked line establishes either C–E–F or C–F–E. At 4:16.50 its reply finishes on F or E. The estimated local harmony is F major.

| Earlier cues | Later reply | Final color | Adaptive last two intervals | Guarded reading |
|---|---|---|---:|---:|
| C–E–F | C–E–F | Root | 5.26 bits | 7.34 |
| C–E–F | C–F–E | Major seventh | 7.93 | 8.62 |
| C–F–E | C–E–F | Root | 8.53 | 7.34 |
| C–F–E | C–F–E | Major seventh | 5.32 | 8.62 |

**A useful disagreement.** The adaptive model expects the learned order. The cautious model cannot establish the longer opening required for its memory test and gives the same estimate to identical replies. The full-song demonstration takes the third path. It breaks the established order while landing on the estimated root. The fourth path honors that order and leaves a major seventh in the air. These claims describe the score. Only a listener can say which ending feels satisfying here.

**A correction before release.** In the first render the C at 3:38.31 lost to a neighboring template. We shifted that three-note cue about 111 ms into a quieter vocal gap, leaving pitches, gains and note spacing intact. All twelve tested attacks then beat their controls in every version. All four unspliced masters measured −15.0 LUFS integrated and −4.5 dBTP. The alternate was chosen for demonstration and has no human votes.

**Blind test.** Each take runs from 3:23 to 4:21. Use a first pass from the beginning. The gap between the second cue and the answer is 38.08 seconds. The player assembles the conditions from shared decoded audio with 35 ms fades outside the events. All four measured −19.01 LUFS in the playback reconstruction. We verified equal samples for the common context and for equal endings. The full master is a separate, continuous render.

**What would change the decision.** Check recognition, surprise, tension release and enjoyment separately. For a history effect, compare identical endings. For an ending effect, compare identical histories. Use the difference between those two ending contrasts to test whether the cue changes the effect of the ending. Replicate across works and counterbalance first exposure before drawing conclusions about preference. No responses are transmitted.

[Reproduction and sources](reproduce.md) · [Complete trace](results/return.json) · [Experiment manifest](results/session.json)
