# Does the variation earn its place?

Drill Bench · After the lead-in · 12 December 2026

[Producer guide](../../references/context.md) · [Reproduction](reproduce.md) · [Listening manifest](results/print.json) · [Response status](results/status.json)

## 1  One passage, three musical questions

**What changes if you hear exactly the same ending after a different beginning?** In the Thành Đô study a plucked phrase appears at 3:26.12 and 3:38.42. A call from the vocal melody comes back near 4:16. Leave the call alone. Change the answer, or let the singer carry the gap.

A variation can sound right for several reasons. Its last note can settle the chord. It can complete a pattern established much earlier. It can also make a gap sound deliberate by getting out of the way. Each explanation calls for a different comparison.

| Question | Hold fixed | Change |
|---|---|---|
| Did the earlier cue matter? | Final answer and second cue | First cue only |
| Did the order matter? | One exposure to each idea and the same answer | AB versus BA |
| Was the variation useful? | Entire lead-in, singer and call | Repeat, change or leave space |
| Is the color enough by itself? | Last 13 seconds for each ending | Include or remove earlier music |

**What the benchmark found.** When two continuations had already appeared in a song, retrieving the earlier passage with a similar approach recovered 77.1% of the written next notes. A model pooling interval statistics across earlier phrases recovered 44.3%. Both percentages give each song the same weight. Neither tells us whether the listener wanted that note.

**A revealing failure.** The adaptive interval model responds to AA versus BB. With one A and one B, swapping their order leaves its answer exactly unchanged. This is a mathematical property of the scorer. A listener can still hear the difference. That makes AB versus BA a useful test of a future model.

**State of the evidence.** Published participants supplied continuation choices, memory judgments, tension ratings and responses to repetition. These studies address different questions. The local test contains 15 playback conditions from one arrangement. It has **zero eligible first listens** so far. No version has earned a listener preference claim.

**If you know the design**, choose Studio. Start from the opening, compare AA and BA with the same ending, then try Space. A listener who has read the answer or heard a previous version is no longer blind.

## 2  Two plausible continuations from the same song

A damaging shortcut is to compare a composed note with a poor substitute. We first tried this on [POP909](https://arxiv.org/abs/2008.07142) with [two sets of phrase annotations](https://arxiv.org/abs/2010.07518). At a return at least 16 bars later, we found the first change after at least three shared notes. Its foil moved the same distance in the opposite direction from the expected literal copy. Both options were within an octave of the preceding note. The small ranking model used the chord, step, interval prior and recent pitch counts.

On 261 questions in 176 songs it recovered 93.1% from those features alone. Adding the whole pitch history and interval memory raised this to 95.2%. The paired change was +2.0 percentage points with a 95% song interval of −0.5 to +4.7. On 65 questions with both pitch classes previously heard and identical chord membership, the corresponding rates were 79.0% and 86.2%. That change also had an interval spanning zero. The second annotation gave the same caution.

**A stricter test.** Search the heard history after each successive opening of 3 to 16 notes. Stop at the first opening followed by exactly two distinct pitches in earlier passages, allowing a constant transposition. Hide the new note. The alternatives are both genuine. The test uses the annotated boundaries, with phrase names withheld from the scorer. It does not require the current phrase to be labeled a repetition.

| Strategy | First segmentation | Second segmentation |
|---|---:|---:|
| Repeat the most recent continuation | 38.4% | 33.6% |
| Choose the other continuation | 61.6% | 66.4% |
| Use the continuation two occurrences back | 62.3% | 67.7% |
| Use the training interval prior | 51.6% | 50.0% |
| Adapt to all prior phrases | 44.3% | 43.1% |
| Retrieve by one preceding note and its onset | 68.2% | 70.2% |
| Retrieve by eight preceding notes and onsets | **77.1%** | **78.3%** |
| Retrieve by 32 preceding notes and onsets | 76.7% | 79.6% |
| Retrieve by 128 preceding notes and onsets | 71.6% | 74.4% |

Training used songs 001–600. Evaluation used 601–909. There were 557 and 699 eligible openings. In 11 and 10 cases respectively the composer wrote a third option. We count those as outside the forced choice. The scored sets had 546 questions in 157 songs and 689 in 172 songs. They overlap. These are exploratory results from the same collection, including design inspection. New material is needed to establish transfer.

[Mirrored choices](results/variants.json) · [Two real alternatives](results/branches.json)

## 3  How far back should the composer look?

**Search widely and compare the approach to the phrase.** The eight-note rule takes the eight notes immediately before each occurrence. It compares pitch relative to the new opening and timing relative to its first onset. A close match in the past can be dozens of bars away. The eight notes describe each occasion. They do not limit how far back the search goes.

We align the two preceding sequences from their ends. For each pair, similarity decays exponentially with pitch difference measured in units of three semitones and onset difference in units of eight sixteenths. Divide by the longer available length. Take the continuation supported by the strongest match. A tie receives half credit in the benchmark and remains open in the producer report.

**Does the gain survive a long gap?** Require even the nearest earlier match to be at least 16 bars away, so both possible answers are distant. Compute each song's mean first, then resample songs 5,000 times. Intervals below are paired 95% percentile intervals in percentage points.

| Distant cases | First segmentation | Second segmentation |
|---|---:|---:|
| Questions and songs | 182 in 130 | 199 in 141 |
| Median distance to nearest earlier match | 23 bars | 24 bars |
| Interval memory over all earlier phrases | 54.0% | 51.3% |
| Alternate from last occurrence | 62.2% | 68.3% |
| Match eight preceding notes | **70.5%** | **74.1%** |
| Gain over interval memory | +16.5 [6.0, 26.8] | +22.8 [13.4, 32.2] |
| Gain over alternation | +8.3 [−2.2, 18.7] | +5.8 [−4.1, 15.2] |

**A useful objection.** In the larger sample, on occasions where a clear eight-note choice disagreed with simple alternation, the retrieval rule reached only 59.1% and 54.9%. An author choosing between competing ideas should hear exactly these passages. The 128-note comparison also lost 5.4 and 4.0 points overall relative to eight notes. Wider windows can bring in unrelated sections.

**Where this stops.** The input supplies phrase boundaries and the melody. It omits the singer's emphasis, instrumental masking, production choices, expectations learned outside the piece and listening fatigue. Repeated sections can carry very similar lead-ins. A retrieval result may simply identify a copied section. The procedure flags alternatives for audition. A new third answer remains a legitimate creative choice.

## 4  Does the audio test track real listeners?

[Cassano-Coleman, Izen and Piazza](https://doi.org/10.1177/09567976251400331) rearranged music from Tchaikovsky's Album for the Young. On a prediction trial, listeners heard seven bars, then two possible next bars. A target came from the original continuation and a foil from a different section. The one-bar shuffle had no uniquely correct next bar. Its file label serves only as a negative control.

**Audit.** We linked the [experiment files](https://osf.io/mej7a/) and [individual reports](https://github.com/riesacassano/Scramble_Music/tree/ef8764a2042b7356c13360583dba2024e809cc8f). The article abstract reports 108 participants for prediction. The processed release exposed 105 distinct IDs, with two extra copies of complete blocks. The primary files yielded 3,150 trials and 3,098 answers with verified response side. On 20 rows the prompt filename indicated an intact phrase while the condition indicated a one-bar shuffle. We excluded both appearances of the repeated prompt for affected participants, retaining 3,058 choices for 81 prompts.

Per listener, original continuation choice was **69.47%** with an intact phrase versus **58.82%** with shuffled pairs. The gain was 10.65 points [6.52, 14.70]. Including the disputed rows gave 10.34 points. The arbitrary one-bar target received 51.93%. A separate memory sensitivity check on 99 single-block IDs gave 80.43% versus 67.67% for recognizing a heard bar. The manipulation changed coherence at a fixed length.

**Can a machine follow their choices?** We decoded 243 MP3s and compared pitch-class content by cosine similarity after removing a uniform profile. Ties count half. Each prompt receives equal weight. For the 54 prompts with a meaningful target, the comparison covers 2,044 decisions.

| What the model sees | Agreement with individual choices |
|---|---:|
| Last seventh of active prompt frames | 48.65% |
| Full prompt | **56.09%** |
| Earlier portion alone | 57.03% |
| Other prompts from the same set and condition | 49.57% |
| Two earlier positions, comparing ordered halves | 52.75% |
| Same positions after swapping internal chunks | 56.86% |

Resampling both listeners and prompts inside the three sets gave 49.37–62.74% for the full score. Its advantage over the last portion was +7.44 points [0.51, 15.10]. The advantage over unrelated prompts included zero [−0.57, 13.84]. The full score chose the nominal target only 48.15% of the time. Reordering frames cannot affect an average pitch profile. The ordered comparison also failed to beat its shuffled control. These results support further testing of context and show why the score alone cannot judge musical development.

[Reanalysis](results/audience.json) · [Audio results](results/hearing.json) · [Aggregated choices](results/choices.json)

## 5  Familiarity, tension and liking can diverge

**Repetition.** [Popescu and Holman](https://doi.org/10.1177/10298649261419790) built stimuli from 50 motifs. We used their [data and analysis criteria](https://osf.io/stevm/) for participants without formal music experience, reversing the fluency scale so higher means easier processing. The sample contains 4,013 ratings from 216 listeners on 167 stimuli across six conditions. Means give each listener equal weight.

| Arrangement | Liking | Fluency | Perceived complexity |
|---|---:|---:|---:|
| No repetition | 6.68 | 8.32 | 6.32 |
| Verbatim | 5.55 | 8.57 | 4.09 |
| Rondo | 6.61 | 8.61 | 5.77 |
| Early | 6.30 | 8.46 | 5.37 |
| Late | 6.12 | 8.34 | 5.53 |
| Alternate | 6.09 | 8.59 | 5.26 |

The rondo advantage over verbatim repetition was **+1.06** in liking [0.84, 1.28]. The fluency difference was +0.04 [−0.15, 0.23]. Rondo versus no repetition gave −0.07 in liking [−0.28, 0.14]. A return can be a good alternative to straight copying without beating a through-composed passage.

Early versus late placement gave +0.18 [−0.02, 0.39]. Pairing 20 shared motif identifiers across designs after centering each listener gave +0.24 [0.01, 0.48]. The two analyses weight different material and audiences. Treat placement as an open decision. Neither contrast isolates a single changed note.

**Tension.** [You, Sun, Li and Yang](https://doi.org/10.1525/mp.2024.2329498) manipulated local and global key congruence. We used the [behavioral workbook](https://osf.io/rzyat/), excluding IDs 12, 16 and 27. Its 5,200 values cover 26 listeners, 10 items, four combinations and five repeated time windows. We estimated the effect of global incongruence under local congruence minus the same effect under local incongruence.

That interaction went from +1.88 [−0.20, 4.30] in the first window to −1.30 [−3.01, 0.33] in the last. All five intervals included zero. The point estimates suggest a changing trajectory with considerable uncertainty. The analysis makes no inference about EEG.

**Completion.** [Choi and Fujioka](https://doi.org/10.1525/mp.2025.2347984) report that completion and valence can depend differently on the terminal chord and the mode before it. For a producer the practical question is whether an open ending serves the next vocal phrase. A comfortable chord, a recognizable figure and an enjoyable moment deserve separate responses.

## 6  A full lead-in for Thành Đô

**The writing decision.** The final call keeps F–E–C. A answers C–E–F and B answers C–F–E. Under the estimated F major harmony, A lands on the root and B leaves a major seventh. Space removes just the three answer notes. All other parts stay. The singer and backing continue. The full master continues after this passage.

| History | Cue at 3:26.12 | Cue at 3:38.42 | Answer at 4:16.50 |
|---|---|---|---|
| AA | A | A | A, B or Space |
| BB | B | B | A, B or Space |
| AB | A | B | A, B or Space |
| BA | B | A | A, B or Space |
| Short | Starts at 4:08 | Earlier cues absent | A, B or Space |

**A strong control.** With the answer fixed, AA and BA have identical decoded audio from the end of the first edited window at 3:26.92 through 4:21. The same holds for BB and AB. The later cue and roughly 54 seconds of subsequent music cannot explain a difference via a change to their waveform. Comparing AB and BA preserves the number of exposures while swapping the order and the position of each idea.

**The score's expectation.** The following costs in bits cover the three reply notes conditional on the call. Smaller means more predictable to the adaptive model. The previous study reported only the last two intervals. Nine completed motif statements precede this call. The model excludes music after the decision.

| History | Cost of A | Cost of B |
|---|---:|---:|
| AA | 8.41 | 11.09 |
| BB | 11.68 | 8.48 |
| AB | 9.42 | 9.43 |
| BA | 9.42 | 9.43 |

Changing the learned AA or BB ending costs 2.94 additional bits on average. Removing the two cues or using only the last eight bars erases that interaction. Using the cues alone increases it to 3.35 bits. The model pools earlier transitions without storing their order. The same cost for AB and BA exposes this limitation. The more conservative earlier predictor also lacked evidence for a decision. Space receives no pitch cost.

**Playback.** Five continuous source masters measured −15.0 LUFS and −4.5 dBTP. All 48 tested pluck attacks across the four crossed prints beat their pitch controls. The listening page shares a base recording and applies 35 ms fades around short edits. Its full conditions cover 0:00–4:21. Short covers the final 13 seconds with a 40 ms entrance. The final eight seconds are sample-identical across histories for a fixed answer. The full conditions measured −19.45 to −19.44 LUFS and Short measured −19.89 to −19.82. Acoustic presence does not guarantee attention.

[Decoded conditions](results/playback.json) · [Score and controls](results/print.json)

## 7  What would justify a change?

**First encounter.** The listening file assigns one of 15 conditions uniformly. The listener hears one passage without seeking, answers five separate questions from 1 to 7 and declares prior exposure. The labels appear only after saving. Ratings stay in the browser until explicitly downloaded. Free Studio playback has no vote.

**Primary comparison.** Use fit with the preceding music as the primary outcome. Write AA/B for the mean fit of B after AA. The effect of changing the learned pattern is

~~~text
change − repeat = (AA/B + BB/A − AA/A − BB/B) / 2
~~~

An answer preferred equally in both contexts contributes zero to this contrast. Keep all raw cell means. A negative difference may favor a familiar answer. A positive difference may favor a departure. Either direction needs the following checks.

| Check | Interpretation |
|---|---|
| Change versus Space | Does a changed answer earn the space it occupies? |
| Change gain over Short | Subtract the average A and B benefit over Space in Short from the corresponding full change benefit. |
| First cue with second fixed | Does the earlier cue shift the effect of the ending after an identical later cue? |
| Latest versus first, once each | After AB or BA, compare matching the most recent order with matching the first. |
| Recognition, surprise, release, enjoyment | Describe why a change may work, or why an expected answer feels unsatisfying. |

**Analysis rules.** Exclude other studies, malformed or incomplete responses, prior exposure, interruptions, nonblind trials, incorrect timing and duplicate sessions. Reject conflicting records for the same session. Each cell has equal weight. With incomplete cells leave the corresponding difference blank. An exploratory interval requires two or more independent records per contributing cell and uses 5,000 resamples within cells. Two records are mathematically sufficient to resample and far too few for a strong conclusion.

**Limits and next test.** The page cannot detect a person returning on another device, muted playback, selective nonresponse or forged notes. Short differs in duration and may change the listener's frame of reference. Keep a separate assignment log for formal work. Choose a smallest useful change and sample size before recruitment. Replicate with counterbalanced first exposure across multiple singers and songs. Analyze the song and listener as separate sources of variation. Treat other endpoints and subgroup comparisons as exploratory.

**Current decision.** The evidence justifies a sharper comparison. It leaves the musical choice open. The agent can identify two plausible answers, flag a disagreement and produce a controlled listening test. No human has yet rated this particular intervention in the study.

[Response analysis](responses.py) · [Reproduction and source links](reproduce.md)
