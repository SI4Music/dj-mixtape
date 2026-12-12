# What improved in the drill reconstructions

This study tested whether the earlier mixes missed the time, emphasis or decay of a low hit, and whether a repeatable decision process improved the committed sound. The catalogue contains 131 original-to-drill pairs. Eighteen have complete source-and-release pairs for this test. The six current V-pop mixes revisit six of those songs using the most recently published audio. The remaining twelve supplied a separate transfer test for choosing whether to add new kick pulses. [Listen to the study](index.html) · [Research and methods](evidence.html)

## Calibrate the evaluator before using it

We recovered 33 usable recorded-kit and human-played MIDI pairs across 9 performers. Five otherwise eligible WAV archive entries for drummer 2 were empty. The partition uses 16 training performances, 5 for selecting the decision threshold, and 12 performances from three other drummers for final testing. Those twelve contain 729 labelled kick hits after the edge trim. The F1 values below are unweighted means over performances. The synthesized bass challenge adds no kick events.

| Held-out input | Earlier 20 ms | Earlier 50 ms | MIDI-trained 20 ms | MIDI-trained 50 ms |
| --- | ---: | ---: | ---: | ---: |
| Recorded kit | 0.474 | 0.896 | 0.879 | 0.946 |
| Same kit plus gliding bass | 0.375 | 0.718 | 0.810 | 0.843 |

On the twelve bass-only signals the earlier detector returned 836 false kick hits and the MIDI-trained probe returned 114. The latter still mistakes some bass articulations for kicks. Use its output on commercial releases as a proxy with an explicit event count. [Kit manifest](kit-manifest.csv) · [Detection results](kit-calibration.csv)

The velocity foil reverses the low-frequency emphasis of strong and weak hits at the same MIDI times. Median 20 ms onset F1 was 0.927 before the change and 0.929 afterwards. Agreement with the stronger of two adjacent MIDI hits fell from 100.0% to 13.3%. This exploratory check is sensitive to an error that the timing metric largely misses. On the 18 commercial masters just 11 songs supplied any qualifying adjacent pairs in withheld blocks, totalling 52 pairs. The accent rank has insufficient coverage for a promotion decision. [MIDI accent controls](midi-accent-controls.csv) · [Commercial accent coverage](release-accents.csv)

## Can the decision policy beat a fixed edit?

The strength selector receives three 10-second scouting blocks, tries a moderate repair and can try a stronger one. It never sees the odd-numbered blocks used to grade its choice. The transcription stage does see the target recording, including those times, and emits sparse parameters for an original-derived renderer. The target is required for this reconstruction task. In the uniform 18-song suite the selector picked strong on 18/18 songs and requested 36 candidate renders. Applying the same strength to every song gave the same selected outcome for those 18. The decision policy earned no accuracy credit beyond that fixed baseline.

The primary withheld measure compares attack-to-tail contrast in the lower spectrum around independently detected release events. The earlier and selected song medians were 3.58 and 1.84 dB. The median paired improvement was 1.96 dB with a song-resampled 95% interval of 1.10 to 2.61 dB. Only 14/18 songs had at least ten eligible reference events in these blocks. Across the four source-artist holdouts the medians were 4.08 and 1.87 dB. Four songs support a descriptive check only.

The published observation seed passed the predeclared outcome and guardrail criteria for 17/18 songs. The other result was Closer. 17/18 passed across all three observation draws. 18/18 selected the same action on every draw. The draws vary the scouting passages of a deterministic controller. No independent LLM-agent reliability estimate is inferred. The renderer reproduced all 24 tested source-derived strength outputs and all 18 final component choices from the earlier MP3 and a numerical score alone. All 18 final renders were also replayed with file and decoder input checks. Supplying the release in place of the required baseline was rejected for every song. [Instrumented replay](input-isolation.csv) · [Decision traces](policy-traces.jsonl) · [All intervention results](strength-results.csv) · [Frozen strength protocol](protocol.json)

The known-edit suite used actual 60-second release extracts. Its three observation blocks and three grading blocks cover alternate 10-second intervals. A keep passes if the committed PCM matches the input. A repair must lower withheld low-spectrum error by at least 0.15 dB and keep the upper guard within 0.28 dB. These constitute 90 separate tasks across the same 18 recordings.

| Known input condition | Tasks | Kept input | Passed | Median low-spectrum improvement, dB |
| --- | ---: | ---: | ---: | ---: |
| No Change | 18 | 18 | 18 | 0.00 |
| Constant Gain | 18 | 18 | 18 | 0.00 |
| High Band Only | 18 | 18 | 18 | 0.00 |
| Shift Low Band By 80Ms | 18 | 0 | 18 | 0.84 |
| Shift Low Band By 160Ms | 18 | 0 | 18 | 1.52 |

The timing controls test an edit in the requested direction. Passing them establishes improved low-frequency envelopes. It does not establish that every original sample was restored or that timing perception improved for a listener. [All 90 known-edit traces](decision-controls.csv)

## Which production change mattered?

On the six current V-pop mixes, the earlier median withheld attack-to-tail error was 3.06 dB. Adding synthesized pulses on their own gave 3.04 dB. Reshaping the attack and sustain of existing low frequencies gave 0.80 dB. Combining both gave 0.84 dB. This ablation prompted a second, exploratory rule. Keep the reshaped low end unless adding a pulse improves scouting contrast by at least 0.20 dB on at least eight detected release accents while passing two spectral guards. Freeze that rule and then test the component choice on twelve songs from other genres. [V-pop component removals](vpop-ablation.csv) · [Component rule](pulse-policy.json)

| Withheld song medians, earlier → final | V-pop design set, 6 | Other-genre transfer, 12 |
| --- | ---: | ---: |
| Attack-to-tail error, dB | 3.06 → 0.80 | 3.72 → 2.17 |
| Low-spectrum error, dB | 5.33 → 4.95 | 7.33 → 5.95 |
| Earlier low-peak F1 at 50 ms | 0.610 → 0.716 | 0.692 → 0.695 |
| MIDI-trained kick-like F1 at 20 ms | 0.319 → 0.375 | 0.229 → 0.203 |
| Upper guard, dB | 2.67 → 2.67 | 3.72 → 3.72 |

New synthesized pulses passed on 0/18 songs. 11/18 scouting sets contained fewer than eight detected reference hits. The test therefore often lacked evidence to promote a pulse. An always-reshape policy matched the delivered choice on 18/18 songs. The median paired change in contrast error was 2.45 dB on the six V-pop songs (95% paired bootstrap 0.67 to 3.06) and 1.63 dB on the other twelve (0.94 to 2.86). On the other-genre cohort the separate 20 ms timing medians fell from 0.229 to 0.203. Looking within each song, 8/12 improved and the median paired change was +0.011, with a 95% interval from -0.004 to +0.038. A general timing improvement remains uncertain. [Per-song choices](component-choices.csv) · [Paired intervals and denominators](song-paired-intervals.csv) · [Whole-song, scout and passage data](component-results.csv)

![Paired changes in decay contrast and strict timing by song](song-changes.png)

## Listen to the difference

**Thương Nhau Đến Thế, 1:49–2:01.** The release has 10 detected kick-like accents in this passage. Attack-to-tail error moves from 4.15 to 0.82 dB. Switch versions as the vowel follows the low hit. [Hear the passage](index.html#db-731eb26433/excerpt)

**Chúc Phúc Cho Em, 2:24–2:36.** The calibrated probe found no reference kick-like event here. The low-spectrum error changes from 6.62 to 5.76 dB. Listen to the low hits directly. Event-relative timing and decay are unscored in this passage. [Hear the passage](index.html#db-6bbc63b179/excerpt)

The public room includes 18 comparisons of twelve-second excerpts and six full-length V-pop revisions. It provides separately audible components when available. Maximum loudness spread after decoding was 0.10 LU. The highest encoded true peak was -1.44 dBTP. The blind block randomizes a real comparison, an identical pair and a timing foil. Its two questions cover low-end fidelity and vocal masking. Listener responses stay local until exported. No listener or producer preference was measured for this report. [Listen blind](index.html#db-731eb26433/blind) · [Decoded playback measurements](playback-levels.csv)

## Coverage and reproducibility

The frozen catalogue split groups original artists. Among the 18 complete pairs, 0 normalized primary-artist strings, 0 original audio hashes and 0 target audio hashes occurred on both sides. 0 upload credits span development and holdout. An upload credit can be a channel or distributor. This is an explicit limitation on claims about unseen producers. The six V-pop repeats are reported as a separate baseline cohort. The kit calibration performances do not increase the count of original-to-drill pairs. [Catalogue and split audit](split-audit.csv)

The source review maps published findings to implemented decisions and scope limits. The procedures, protocols, model coefficients, decisions, numerical scores and audio replay commands are available in the English skill. [Academic review](evidence.html) · [Reproduction instructions](method.html) · [Research data and scores](research-packet.zip) · [Download the skill](../jerk-drill.zip)
