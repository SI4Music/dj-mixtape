# Why the previous mix still felt simple

[Play the first hook](https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/production/#hook/skip) and switch from **Auto draft** to **Skip**. The machine places many plausible events. The written arrangement groups three kicks, lets the bass fall away and answers the voice with a quieter note. The biggest measurable gain in the automatic pipeline came from recovering the changing level of each bass note. The remaining difference is a production problem that the current automatic renderer has yet to solve.

This review covers the earlier scores for 18 complete pairs in a 131-pair catalogue. The new end-to-end renders cover one repeatedly studied V-pop song, Gia Huy’s [Thương Nhau Đến Thế](https://www.nhaccuatui.com/song/ig9XfYA8riLc) and its [Jerk Drill x Synth Club edition](https://www.nhaccuatui.com/song/KUUziOWCX5m8). This is a development case. No new listener preference data or independent song-level validation is available.

## Where the earlier test failed

Comparing the actual lossless Glass print with its preceding mix revealed 142.577 seconds of exactly equal stereo frames across 201.551 seconds. That is 70.74% of the file, including 13.07 of the first 17.45 hook seconds. An earlier edit plan identified only the time outside its scheduled windows. This sample comparison also counts unchanged frames within them. The previous alternatives shared their drum and bass bed. They could answer a question about the placement of a melodic figure while leaving a disappointing groove intact.

The automatic transcriber counted new energy in three frequency ranges independently. The same transient could launch three instruments. Across all 18 saved scores the median share of kicks with both a snare and hat within 20 ms was 42.0%. This song had 205 such kicks out of 305, plus 1,099 inferred harmonic notes. Unison hits occur in real productions. High overlap is a reason to investigate, and the following labelled check tests whether the detector actually overfires.

The archived generic comparison also imposed 148 BPM. The release runs at 110 BPM. A generic pattern that drifts away from the vocal makes a weak control. All new rhythm comparisons use the same reviewed tempo and first downbeat.

## Can the detector tell the parts apart?

We compared the actual old transcription function against a small multi-label model using fourteen frequency bands and changes in those bands around each onset. The model permits simultaneous hits. We used 16 performances to fit it, five from other players for validation and twelve from three other players to test it. The split is by drummer. A second test uses randomly sequenced electronic hits from 24 separately generated D1D kits, split 12, 4 and 8. The last row mixes those same eight test kits under an original vocal and accompaniment, then runs HDemucs. It tests separation damage on known hits. It does not add eight independent kits.

| Test audio | Kick F1 before → after | Snare F1 before → after | Hat F1 before → after |
| --- | --- | --- | --- |
| 12 Groove MIDI performances | .908 → .987 | .500 → .896 | .612 → .855 |
| 8 electronic kits | .785 → .971 | .648 → .950 | .849 → .937 |
| Same 8 kits after mixing and separation | .790 → .984 | .627 → .900 | .847 → .913 |

Each score pools one-to-one event matches at ±20 ms. We exclude 100 ms at either file edge and also report ±50 ms in the data. Of 756 reference snares in the recorded test set, the old detector matched 472, missed 284 and proposed 661 extra events. The new one matched 626, missed 130 and proposed 16 extra events. In a separate inspection of the released song, the model proposed zero snares in bars 10 and 12 even though high accents recur at beat two and four. The identification of those accents as claps is a production interpretation. No studio MIDI exists in this study for the release.

## Which automatic change mattered?

The following runs use the same original and release files, HDemucs separation, alignment, reviewed 110 BPM clock, synthesizer and evaluation code. Each row changes one step relative to the preceding row. Older catalogue scores used a different separator. These are new controlled reruns. The numbers measure the full reopened masters.

| Automatic production step | Low attack F1 ↑ | Spectral error in dB ↓ |
| --- | --- | --- |
| Historical band triggers and tone layer | .515 | 5.393 |
| Classify separate kit roles | .525 | 5.498 |
| Remove unreviewed synthesized notes | .524 | 5.654 |
| Use the direct drum estimate | .519 | 5.638 |
| Retain a short amplitude curve per bass note | **.694** | 5.597 |
| Restore inferred tones for a separate check | .697 | 5.435 |

The earlier implementation threw away the direct drum estimate and inferred drums by subtracting the other stems. Feeding that residual to the new classifier produced 622 snare proposals. Reading the direct estimate gave 316. Neither count establishes the correct number. The direct drum change alone slightly reduced low attack agreement. The **bass contour** change made a much larger difference. A sustained note and a short note previously received the same generic exponential decay with different gates. Sampling attack and tail levels now preserves more of the original emphasis.

Restoring the automatic pitched layer reduced spectral error by 0.162 dB. Removing it unconditionally would lose useful information. The default draft leaves those candidates editable until their pitches and articulation are checked. Auto draft in the player is the fifth row. The last row is a diagnostic. A reviewed lead line is still needed when the release adds a new melody.

## What changed in the written arrangement?

We separated the original vocal with UVR Voc FT, took accompaniment from the original HDemucs estimate and retimed both with Rubber Band R3. Three source spans accommodate the repeated hook. We removed the original sung phrase during the instrumental and faded the extra phrase at the end. No release audio was mixed into either new arrangement. The reference supplied time, pitch, chord and arrangement information.

- **0:19.64** — Skip anchors sixteenth positions 0, 3 and 6. The sub drops away before a quiet reply. Turn sustains its opening note, answers late and slides into the next chord. Even plays regular quarters. All three use the same vocal, music, kit family and bus chain.
- **1:14.18** — A held C4 from 19.972–20.832 s of the time-edited original becomes a new vowel instrument. Short offbeat chords answer it. The high response later follows a SheetSage2 estimate with an added lower octave. This passage is intentionally different from the release. Skip and Turn share the featured solo, so this comparison is omitted in that passage.
- **1:49.09** — The part recedes for the singer. The next low notes test the same rhythm against a different vocal entrance.
- **2:41–2:57** — A moving low-pass filter thins the arrangement before the final roll. At 2:56.73 the full beat returns. The filtered bridge now has a steeper high-frequency cut than the release.

The first written Skip print scored .701 on low attacks. Inspection showed that the bass held near full level after the attack and partly cancelled the kick on certain roots. We shortened the high-energy portion, retuned the oscillator starting phase per root, varied reply strength and revised the solo bass and fill. We inspected the same song throughout. The final figures describe fitting this song.

| Full master | Low attack F1 ↑ | Spectral error in dB ↓ | First hook crest in dB |
| --- | --- | --- | --- |
| Published reference | 1.000 | 0.000 | 9.94 |
| Previous Glass | .857 | **5.087** | 17.12 |
| Skip | **.927** | 5.194 | 9.54 |
| Turn | .548 | 5.491 | 9.08 |
| Even | .281 | 5.549 | 9.11 |

Skip matches 203 of the release’s 218 measured low attacks, with 17 extra and 15 missed. The whole-song low-band envelope error still rose from 4.65 dB on Glass to 4.84 dB on Skip. In the isolated instrumental passage, the side-to-mid ratio is −8.0 dB versus −3.3 dB on the release. The new part remains narrower. In the re-separated estimates, the share of target voiced frames matched within a semitone changed from 88.18% to 89.31% for voice and from 88.14% to 87.12% for bass. Pitch agreement cannot tell us whether the listener can hear each word.

The main low attack metric detects peaks at 45–170 Hz and pairs them within 50 ms. Both kick and bass can trigger it. This is separate from the labelled kit F1 above. The spectral metric compares two time-aligned log-mel representations at matched RMS. Crest is sample peak relative to stereo RMS within the first hook at 19.63–37.09 s. The independent low-band curve uses 28–115 Hz energy in 10 ms frames, with a common active region for centering the curves. The five full MP3 files measure −20.04 to −20.02 LUFS integrated after decoding. Each excerpt is matched separately.

## What remains for listeners?

The blind player randomizes which print is A and which is B. It includes an identical pair, the earlier production, the same-tempo control and alternative rhythm where applicable. Only the first hook offers the automatic draft. Judge rhythmic movement, resemblance to the release and ease of following the words independently. Ties and uncertainty are valid. Responses stay in the listener’s browser. No quality ranking is inferred from a successful playback test.

## Research behind the checks

- [Huang et al., AI Song Contest](https://arxiv.org/abs/2010.05388) describe selection, reuse and arrangement within human–AI songwriting. We separated the unedited machine draft from work written for this performance.
- [Witek et al., Syncopation, Body-Movement and Pleasure](https://doi.org/10.1371/journal.pone.0094446) found a nonlinear relationship in controlled funk drum breaks. This motivates comparing different amounts of displacement under a constant pulse. It supplies no universal drill pattern.
- [Expanded Groove MIDI](https://research.google/pubs/improving-perceptual-quality-of-drum-transcription-with-the-expanded-groove-midi-dataset/) reports listening benefits from expressive dynamics at similar conventional scores. We used the smaller [Groove MIDI Dataset](https://magenta.withgoogle.com/datasets/groove) for the actual test and examined bass decay separately.
- [Défossez, Hybrid Demucs](https://arxiv.org/abs/2111.03600) and [Beat This!](https://arxiv.org/abs/2407.21658) motivate independent stem and grid checks. We explicitly tested known drum events after a separation pass.
- [Gui et al., Adapting Fréchet Audio Distance](https://arxiv.org/abs/2311.01616) examine sample-size, embedding and reference effects. A single repeatedly edited track is inadequate evidence for a general quality claim.
- [ITU-R BS.1534](https://www.itu.int/rec/R-REC-BS.1534/en) informs hidden-reference and controlled listening methods. The player here uses paired preferences and an identity check. It is not a formal MUSHRA experiment.
