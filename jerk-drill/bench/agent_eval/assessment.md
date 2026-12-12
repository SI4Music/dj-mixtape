# Drill Bench 02 — agent evaluation

The mixing controller restored **61 of 62 supported holdout tasks** with an aligned guide. The creative planner edited 13 of 14 anonymous excerpts. On seven corresponding release passages, these edits had little effect on the overall vocal balance, low-end share or stereo width. The two results describe different capabilities. The first tests recovery of a known console setting. The second tests musical decisions whose value ultimately depends on listening. [Protocol and research](README.md) · [Coverage for all 131 original-to-drill pairs](results/coverage.csv) · [Numerical summary](results/summary.json)

![Held-out technical recall and per-song changes in release-reference error](results/agent-evaluation.png)

## What the agent could restore

Each of 112 songs supplied two real-audio tasks, giving 224 attempts across 77 development and 35 held-out songs. Nineteen catalogue songs lacked a local source render. A deterministic DSP agent received the altered stems and an aligned stereo or bandwidth-limited mono guide, with the fault and original fader settings concealed. The final stereo WAV was reopened for scoring. In the table, a pass requires both faders within 1 dB, timing within 5 ms and a full-file residual at or below −24 dB after matching common gain. The 27 unsupported vocal-filter tasks have a separate abstention outcome.

| Procedure | Development, 135 supported | Holdout, 62 supported | All, 197 supported |
| --- | ---: | ---: | ---: |
| Leave the input untouched | 19 | 9 | 28 |
| Allow one console commit | 73 | 38 | 111 |
| Inspect, apply, inspect again and allow a second commit | 133 | **61** | **194** |
| Apply the known inverse controls | 133 | 61 | 194 |

Against the one-commit control, the held-out improvement was **37.1 percentage points**, with an artist-cluster bootstrap 95% interval of **24.5–47.6 points** across 24 held-out artists. On 26 of 27 held-out songs with two supported challenges, both outputs passed. The agent correctly kept the audio untouched and flagged 26 of 27 unsupported tasks, including all eight in holdout. On “Kya Khoob Lagti Ho” the filtered vocal made so little difference in the mixture that the controller incorrectly certified the unchanged result. The 112 songs use the same source-derived multitrack and synthetic drum family as edition 01. These results apply to synchronized guide recall. [All 224 outcomes](results/recall.csv) · [Tool traces](results/recall-traces.jsonl)

**The old verification missed the start of the file.** On three clips, a concealed negative kick shift discarded the leading samples. Both the agent and the known inverse restored the control positions. The independent waveform grader still found errors above the threshold. The agent's interior diagnostic had marked all three verified. A subsequent full-duration guide check sent five outputs to review, including all three failures and two valid outputs. It also retained the low-impact unsupported false certification. This was a replay on the same data after inspecting failures. Eight separately repeated held-out episodes reproduced their decisions and decoded stereo samples exactly. WAV container hashes can differ on rerender because the floating-point WAV writer timestamps its PEAK chunk. [Full-duration replay](results/endpoint-replay.csv) · [Audio hashes](results/recall-audio-hashes.csv) · [Repeatability checks](results/checks.json)

## How reliable the music measurements were

On 24 known-stem masters, median SI-SDR was **17.29 dB for vocals, 15.26 dB for bass and 8.65 dB for reconstructed drums**. Re-estimating the weaker active vocal-to-bed margin introduced a median absolute error of **1.88 dB** and a signed median bias of **+1.64 dB**. Only 14 of 24 estimates were within 2 dB of the known margin. The smallest and largest errors were −5.71 and +3.74 dB. Individual 1–4 kHz readings deserve an uncertainty note. Errors in paired differences may partly cancel, so the single-estimate error is a calibration observation rather than a confidence interval on the change for a particular song. [Per-song separation and vocal errors](results/decomposition.csv)

The low-drum peak detector achieved median F1 **1.00** and minimum **0.962** against the renderer's isolated kick peaks at a 50 ms tolerance. The renderer uses a consistent kit, which makes this a favorable test. Its result cannot establish kick accuracy on commercial productions with different samples, distortion and routing.

The pitch-contour search localized **24 of 24** inserted phrases within 400 ms, with a median timestamp error of 14 ms. It found a valid occurrence on all six repeated-phrase fixtures. It also accepted **one of 24 unrelated recordings**, pairing an excerpt of “Cheap Thrills” with a “Set Fire to the Rain” distractor. That false match exceeded both existing correlation thresholds. The seven commercial cues remain proposals requiring confirmation of the lyric. [Alignment controls](results/alignment-controls.csv)

## What happened to the creative mixes

Codex chose edits from 14 anonymous source-only cards. It selected six local accompaniment rides, four kick-placement changes, three bass-tail edits and one keep. All 13 proposed edits passed real rendering and technical verification. The remaining case supplied an identical-audio listening control. The planner saw measured stem interactions and editable options. It did not listen to the audio. The evaluation designer had seen the earlier benchmark, and only one previously exposed holdout song had a release cue. [Planner inputs](results/planner-cards.json) · [Committed choices](planner-decisions.json) · [Actions and verified masters](results/creative-actions.csv)

| Published-reference metric | Closer | Further | Effect within 0.0001 units | Median change in absolute error |
| --- | ---: | ---: | ---: | ---: |
| 25–120 Hz energy share | 2 | 4 | 1 | +0.030 percentage points |
| 10th-percentile lead-to-bed margin, 1–4 kHz | 1 | 4 | 2 | +0.012 dB |
| Side-to-mid width, 300 Hz–5 kHz | 1 | 2 | 4 | 0.000 dB |

At the selected events, the 12 accompaniment rides reduced local presence-band bed power by a median 1.80 dB. Twelve relocated kicks fell under a median 11.19 dB less vocal energy. Six shortened bass tails reduced local low-band power by a median 19.07 dB. Those changes verify the editing mechanism on the selected windows. Their direction was part of the selection rule. The independent release metrics in the table reflect the whole passage.

- **Chúc Phúc Cho Em.** The bass-tail edits at **6.88 s and 9.33 s** lowered local bass power by 23.92 and 21.79 dB. Across the whole phrase, low-end share moved from 29.092% to 28.724%, against 35.868% on the release. The vocal-margin measure stayed at 10.999 dB. Listen for whether the singer's entrance gains room and whether the shortened bass still carries the following beat.
- **Thương Nhau Đến Thế.** A 1.8 dB accompaniment ride at **9.76 s** cleared space under the word. Across the phrase, vocal-margin error against the reference grew by **0.28 dB**. The evidence supports a localized level change. Whether the line sounds clearer needs a listener who understands the words.
- **LAVIEM.** Three secondary kicks moved by approximately 0.10 s. Near **8.41 s**, the new kick coincides with 18.17 dB less presence-band vocal energy. The normalized attack-position distance to the release changed from 0.08941 to 0.08896 of a phrase. The singer's timing, the 808 recovery and the restart can be compared in the listening pack. [Local edit measurements](results/local-edits.csv) · [All seven release comparisons](results/creative-published.csv)

The listening packet contains **14 agent-versus-stock trials and seven agent-versus-release trials**. The 63 audition files are 24-bit stereo FLAC at 48 kHz. Maximum measured spread within a trial is **0.02 LU** and the highest true peak is −1.50 dBTP. The original report was generated without listener-session exports. Whole-song form, lyrical intelligibility, preference for the revised pocket and parity with a professional release remain unmeasured in that run. [Listening procedure](README.md) · [Audition and replay checks](results/checks.json)

## Kick placement control

A follow-up tested what a technical commit establishes about a production decision. Each of the 14 existing songs supplied a secondary kick with two available positions one sixteenth note either side of its original beat. The brief specified the position with less 1–4 kHz vocal energy in the window from 20 ms before to 60 ms after the hit. Select the first eligible pair in time with at least 3 dB between its vocal windows. Both placements use the same kick, source vocal, arrangement and renderer settings.

The frozen creative verifier committed all 28 renders. An independent check of the isolated kick WAV resolved all 28 placements. Fourteen met the brief and fourteen placed the kick at the other position. The median vocal-energy difference was 6.50 dB. For “Lo Người Ướt Áo”, the two positions were 1.824 s and 2.027 s. The later hit coincided with 15.65 dB more lead energy, and both masters measured −1.50 dBTP. The requested slot is an answer key for this specific brief. A producer might deliberately accent the louder syllable. This diagnostic reused known excerpts and collected no new listening preferences. [Per-render results](results/kick-choice-control.csv)

To judge song-specific production, use the original lyric as the listening cue, compare the candidate separately with the stock beat and a published arrangement at matched loudness, and record a blind preference for pocket and word clarity. Judge development over a verse-to-hook transition and the return of the last hook or the corresponding landmarks in that song. Report whole-song preference only for full tracks that listeners actually rated. Assess generalization on fresh source artists after freezing these choices.
