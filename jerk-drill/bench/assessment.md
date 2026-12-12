# Drill Bench 01 — assessment of the jerk-drill skill

The catalogue contains **131 different songs by 93 source artists across 19 source-genre labels**. Each song links its original recording to a published drill version with a documented audience. The current harness rendered 112 eight-bar arrangements. It repeatedly produced the same kick spacing under very different vocals. On seven provisionally corresponding phrases, the generated lead was already further forward in the presence band than the lead on the published mix. Human judgments of bounce, diction and overall preference are still open. [Catalogue](corpus.csv) · [Protocol and listening questions](README.md) · [Per-song render ledger](results/runs.csv)

## What the bench covers

| Observation | Count | What it establishes |
| --- | ---: | --- |
| Documented original and published drill version | 131 | Song identity, two recordings, credited uploader and recording-specific audience evidence |
| Local original and usable renderer input | 112 | A real stereo excerpt, separated stems, plan, master and technical audit |
| Published duration and measured original duration | 105 | How much of the original runtime the published upload occupies |
| Both complete recordings locally available | 10 | Audio-level comparison of the entire recordings' durations and three positions per recording |
| Corresponding phrases proposed | 7 | Five at the first source cue and two additional songs at a second source cue |
| Listener-confirmed phrases and preference votes | 0 | No published-versus-harness win rate or producer-quality verdict |

Of the 112 rendered songs, 102 had a published listening link and no corresponding local reference audio. In the ten remaining pairs, a pitch-contour search proposed five first cues and two later cues. The listening sets preserve the original phrasing and invite a listener to confirm the lyric before voting. For separately distributed video and audio editions, openings and endings may differ. [All 131 pairs with final coverage](results/coverage.csv) · [Local media edition credits](corpus.csv) · [Cue attempts](results/second-pass.csv)

For this edition, a popular release qualified at **100,000 views or plays on the drill upload**, or a place on NhacCuaTui's Vietnamese remix Top 50. There are 123 YouTube entries, five SoundCloud entries and three chart entries. Forty-eight uploads exceeded one million views or plays. The observations were collected on 1 December 2026. A credited artist release, a producer upload and a charting remix can all qualify. The catalogue records which one the listener is hearing. [Ed Sheeran, Tion Wayne and Central Cee, Fumez The Engineer remix](https://www.youtube.com/watch?v=z7DbZS6l6Vk) · [Maroon 5, Ewan Carter drill remix](https://www.youtube.com/watch?v=gQK2su_Z4Hk) · [Vietnamese remix chart](https://www.nhaccuatui.com/chart/1-7-d313-2026)

The artist-grouped split reserved 40 songs and used 91 for development. The split and release choices were locked before hearing tests and rendering. During intake, 13 original-recording links were corrected, recovering 12 inputs. Every song, published target and split stayed in its original group. Pop accounts for 45 rows. Two uploaders, ic Beats and Ewan Carter, account for 37. Nine releases explicitly identify jerk drill or a jerk-drill hybrid. Three of those have paired listening material. Popularity, genre labels and the uneven availability of audio all limit what can be inferred about top producers. [Corpus lock](corpus-lock.json) · [Source repairs](source-repairs.csv) · [Known target durations](reference-durations.csv)

| Source genre | Songs | Rendered | Both lengths | Both recordings | Proposed listening pairs |
| --- | ---: | ---: | ---: | ---: | ---: |
| Pop | 45 | 43 | 40 | 0 | 0 |
| Dance / electronic | 14 | 14 | 10 | 0 | 0 |
| R&B / soul / funk | 13 | 12 | 12 | 1 | 0 |
| V-pop | 13 | 7 | 7 | 5 | 5 |
| Indian film | 10 | 5 | 5 | 3 | 1 |
| Gospel / worship | 8 | 5 | 5 | 0 | 0 |
| Rap / hip-hop | 8 | 7 | 7 | 0 | 0 |
| Rock / alternative | 6 | 6 | 6 | 0 | 0 |
| Alternative / indie | 1 | 1 | 1 | 1 | 1 |
| Other ten labels | 13 | 12 | 12 | 0 | 0 |

## Arrangement and rhythm

**Form changes before the mix.** Of 105 pairs with both runtimes, 93 drill uploads were shorter. The median published-to-original duration was **73.7%**, with the middle half spanning 63.0–90.0%. Twelve uploads were as long as or longer than their originals. A video can contain titles, speech or an outro, so its runtime is a coarse measure of arrangement. In the ten pairs with both complete audio recordings the median was **58.2%** and the range was 31.6–70.3%. For a new song, map the first hook, repeated lines and last sustained word before choosing cuts or stretching the performance. [Release lengths and provenance](results/release-lengths.csv) · [Complete audio comparisons](results/full-pairs.csv)

**The kick pattern hardly responds to the singer.** All seven generated phrases produced 27 detectable low drum attacks over 12.97 seconds at the primary sensitivity. The published phrases yielded 2–29 attacks across 7.38–13.35 seconds. Tightening the detector gave 25–27 for the candidates and 2–20 for the references. On “Chúc Phúc Cho Em,” the median gap was 0.495 s in the candidate and 0.24 s in the release. On “Lo Người Ướt Áo,” the published version left a 1.34 s gap and the generated version's longest gap was 0.91 s. These are events in a separated low-drum signal. The entry with two detected attacks cannot support a reliable gap or bass-recovery estimate. Every detected time is available for audition. [Primary attack times](results/groove.csv) · [Later attack times](results/later-groove.csv)

**The 808 also enters in a different relationship to the kick.** At the detected low-drum peaks, the isolated candidate bass rose by a median 12.8–18.7 dB across the seven excerpts when comparing the short windows before and after each peak. The six usable published excerpts ranged from −0.3 to +3.4 dB. Simultaneous attacks, sustained sub, ducking and separation leakage can all move this measure. Listen to the kick leading edge and the bass release separately. Sean D describes establishing the kick's place in the drill balance and receiving wet production alongside a dry vocal on Central Cee's “Straight Back to It.” [Sean D in Sound On Sound](https://www.soundonsound.com/techniques/inside-track-central-cee-straight-back-it)

## Vocal and low-end results by song

Each candidate lasts 12.97 seconds. The published phrase retains its own tempo. Low-end error is candidate minus published share of stereo spectral energy in 25–120 Hz, in percentage points. Vocal margin is the candidate-minus-published difference in the 10th percentile of separated lead-to-bed power in active 1–4 kHz frames. Positive values place the generated lead further forward on this measure.

| Song | Split and source cue | Published phrase | Low-end error | Vocal margin |
| --- | --- | ---: | ---: | ---: |
| The Perfect Pair | Development, first | 12.11 s | −16.9 pp | +6.4 dB |
| Chúc Phúc Cho Em | Development, first | 7.53 s | −6.8 pp | +14.5 dB |
| Lo Người Ướt Áo | Development, first | 7.38 s | −21.6 pp | +8.6 dB |
| LAVIEM | Development, first | 13.24 s | −37.1 pp | +17.5 dB |
| Thương Nhau Đến Thế | Holdout, first | 8.85 s | +3.1 pp | +9.3 dB |
| Silsila Ye Chahat Ka | Development, later | 13.35 s | −4.4 pp | +17.0 dB |
| Có Công Mài “Sắc” | Development, later | 13.06 s | −21.1 pp | +9.7 dB |

The median vocal margin difference was **+9.7 dB across seven songs**. This statistic measures relative presence in part of the spectrum. It cannot tell whether a listener understood a consonant or whether the singer sits naturally in the beat. For “Chúc Phúc Cho Em,” compare the same words over the 12.97 s candidate and the 7.53 s published cue before touching the vocal fader. For “LAVIEM,” the phrase lengths are close, yet the low-end share differs by 37.1 points. Those cases call for different revisions. The three unresolved pairs are “Zeehale Muskin,” “Kya Khoob Lagti Ho” and “Bad Habit.” Their measurements remain outside the paired comparisons. [First-pass results](results/runs.csv) · [Second cue attempts](results/second-pass.csv) · [Later phrase measurements](results/late-sections.csv) · [First vocal pass](results/vocal.csv) · [Later vocal pass](results/later-vocal.csv)

## Revisions tested after the baseline

1. **Move only the 808 fader.** The four first-cue development songs had a median low-end deficit of 19.23 points. Raising the 808 by 2 dB reduced absolute error on all four by 4.82–8.91 points. On the single paired holdout, “Thương Nhau Đến Thế,” absolute error rose from **3.09 to 12.76 points**. The stock 808 gain remains the starting setting. The listening room includes all five versions for comparing pitch, weight and the bass release at equal loudness. [Decision rule](results/decision.json) · [Per-song experiment](results/bass-experiment.csv)
2. **Give the vocal a different kick pocket.** On “Chúc Phúc Cho Em” and “Thương Nhau Đến Thế,” move at most one secondary kick per bar from a simultaneous 808 attack to an adjacent sixteenth with lower vocal energy. Three kicks moved on each song. On “Chúc Phúc Cho Em,” switch around **3.95–4.05 s**. On “Thương Nhau Đến Thế,” try **0.71–0.81 s**. The rendered vocal stem was sample-identical in both experiments. The six selected hits moved to windows with 3.3–13.2 dB less 1–4 kHz vocal energy, as the selection rule intended. The bass notes, snares and vocal rides stayed in place. Kick-triggered bass ducking followed the moved hits. This is an exploratory revision on two known cases. Whether it gives the vocal room and improves bounce is a blind listening question. [Six edits with timestamps](results/kick-experiment.csv)
3. **Repair the evaluation and renderer.** The earlier one-gain audition export missed the desired spread on the quiet “Có Em” outro by delivering a 0.32 LU difference between the loudest and quietest versions. The exporter now remeasures the encoded PCM and adjusts a constant gain iteratively. That outro measures 0.01 LU after correction. Across all 19 listening sets the maximum spread is **0.02 LU** and the highest true peak is **−1.35 dBTP**. A separate contract test found that explicit 3/4 and a tempo map silently produced the same 4/4 master as the control. The renderer now rejects unsupported grids and section tempo changes. Three supported control plans still produce the same audio checksum. [Audition meter readings](results/audition-levels.csv) · [Renderer before](results/renderer-before.json) · [Renderer after](results/renderer-after.json)

## Current production capability

The excerpt runner supplies a source-only pulse estimate, separated roles and estimated bass roots to the plan-based renderer. It completed 77 of 91 development songs and 35 of 40 held-out songs. The other 19 lacked an available original audio file. The relative stretch factor ranged from 0.775 to 1.489, with 68 of 112 exceeding a 15% change in either direction. The meter and tempo estimate, local beat phase and root progression need a producer's check for each song. A wrong downbeat or half-time interpretation can survive a technically successful render. [Input fingerprints](results/run-inputs.json) · [Per-song audit](results/runs.csv)

A seven-song rerender set the destination tempo from the source pulse within 134–156 BPM. All seven required less stretching. Five moved closer to the released phrase duration and two moved further away. On “Chúc Phúc Cho Em,” the gap still measured 4.78 s. On “Có Công Mài ‘Sắc’,” it grew from 0.09 to 1.27 s. This exposes a practical distinction between protecting the original vocal performance and choosing how fast the new arrangement tells that line. [Tempo experiment](results/tempo-experiment.csv)

The 112 WAVs measured −19.05 to −13.99 LUFS-I, with a median of −14.59. Forty-two fell within 0.2 LU of the requested −14 target. The peak ceiling constrained gain on 78. Every measured WAV was at or below −1.50 dBTP. The dry-peak protection, synchronized stems, controlled rerenders and level-matched auditions work as intended. Reaching a master level says little about how the groove translates or the words carry. The stock renderer accepts a reviewed constant-tempo 4/4 plan. Form editing, vocal rides, gain staging and effect automation can be authored with the skill. A raw recording alone does not trigger those musical decisions.

The independent “Có Em” V-pop project demonstrates a complete, producer-directed arrangement with a real sung and rapped vocal. The source is 218.51 s and the revised mix is 197.84 s across 122 bars. The listening room includes the full performance, sung hook, rap, bridge transition and outro, each with the original and two in-house revisions. This pilot sits outside the 131 releases and has no same-song published drill target in this edition.

The listening room contains **seven published-versus-harness pairs, five 808 trials, two kick-placement trials and five “Có Em” trials**. Confirm the words first, then score pocket, vocal integration and the whole phrase with identities hidden. Report uncertain matches, ties and recognition. The seven proposed pairs cover five V-pop songs, one Indian film song and one alternative/indie song. A claim about other genres, the two remaining explicit jerk-drill renders, or parity with a top producer still needs paired listening evidence. [Listening protocol](README.md) · [Submitted results](results/listening-results.json)
