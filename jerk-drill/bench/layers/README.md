# Layers, depth and room for a vocal

Drill Bench · Production study · 12 December 2026

[Producer guide](../../references/layers.md) · [Reproduction](reproduce.md) · [Authored score](score.json) · [Decoded measurements](results/compare.json)

## What changed in Thành Đô

The previous Memory mix had a real lead and a full accompaniment, including a recurring pitched motif and fixed sends. Its composition receipt carried no separate FX score. The new instrumentation consisted of 42 short pluck notes and five string events concentrated in one passage. Two statements of the same vocal material each had 43 kicks, 35 snares and 28 bass notes. A listener could hear the same roles return even when individual hits were different.

The revision keeps that exact performance. It gives one statement to a chord and the next to a backbeat. A spectral hold, selected doubles, a filtered throw, a reverse vowel, a gated snare room, a flipped drum pickup and parallel 808 harmonics share the space. The 71 scored moves include 32 backing corrections and 39 return gestures. Seven return tracks do not play continuously.

| Listen from | Decision to test | What would justify removing it |
| --- | --- | --- |
| 0:35 | A throw at 0:37.67 and a reverse vowel before 0:46.58 | The repeat sounds like an extra syllable or the swell covers the attack. |
| 1:06 | From 1:10.60, lower kick by 20 dB and drums by 6 dB for four bars. Hold the first chord briefly. | The bass pulse disappears or the frozen chord outlasts the harmony. |
| 2:30 | Turn a later snare into a pickup at 2:33.26. Add short room. At 2:40.94 the matching line gets a firmer kick and 808 harmonics. | The backbeat blurs the singer or the bass obscures pitch. |
| 3:10 | Send part of the preceding word into the rest at 3:13.34. | The first consonant after the pause loses definition. |
| 4:13 | Reserve 4:16 for the pluck exchange. Wait until 4:17.79 for the fill. | The later fill still distracts from the two-part answer. |

**A useful failure.** The first automatic pass detected silence in the lead at 4:16. It proposed a throw while six pluck notes were already answering. The new policy checks each written pluck with a 90 ms lead and 110 ms tail. It withheld that throw. The isolated new effects measured −42.31 dBFS RMS across 4:16.00–4:16.94 in the early pass and digital silence in the final print. The underlying motif and original sends remain.

**Listening status.** The production choices are hypotheses. No listener has ranked these alternatives. The new session preserves the dry lead, the original pulse in the sidechain and the full 302.12-second clock. The lead comes from source separation. Treat leakage as a potential source of artefacts.

## Why a professional effect can disappear

**Distance has more than one control.** [De Man, McNally and Reiss, JAES 2017](https://doi.org/10.17743/jaes.2016.0062) examined 80 mixes of ten recordings. Relative reverb loudness and early decay time helped explain perceived reverberation. A long tail can still feel small when it is quiet. In this session a gated short room belongs to the backbeat, while the reverse vowel grows towards an entrance and stops just before it. The vocal overlap check is our own engineering test. It does not estimate the study's impulse-response features.

**Reserve a foreground.** [Paul White on depth](https://www.soundonsound.com/techniques/creating-sense-depth-your-mix) describes filtered repeats, relative level and contrast between spaces. The first tap here lands at the chosen rest. Each later tap crosses the stereo field, loses top end and saturates slightly. A filtered vocal key pulls the return down as articulation resumes. The lead itself never enters the correction bus.

**Two copies can damage the centre.** [White on vocal doubles](https://www.soundonsound.com/techniques/double-tracking-vocals) discusses real takes, time and pitch differences and mono compatibility. The simulated double uses two moving read heads around 17 and 26 ms, on twelve line fragments. A real second performance could add phrasing differences this processor cannot produce. Check for comb filtering in mono and remove a double when it weakens a held vowel.

**Generate material from the record.** The [Live 12 audio effects manual](https://www.ableton.com/en/live-manual/12/live-audio-effect-reference/) describes alternating echo, spectral processing, reverb and drum colour. Here a short spectrum from the accompaniment becomes a pulsed pad with an octave component. A real snare event supplies both a gated room and pitched pickup. The bass path uses asymmetric saturation at three times sample rate and rejects deep fundamentals. These are original DSP implementations. The production used no inferred commercial presets.

**Gain should follow the singer.** The [Pro-R 2 controls](https://www.fabfilter.com/help/pro-r/using/maincontrols) and [Pro-Q 4 dynamic EQ](https://www.fabfilter.com/help/pro-q/using/dynamic-eq) describe ducking and frequency-selective triggering. This implementation combines a 1.25–4.90 kHz vocal key with an independent dip in the 1.34–4.37 kHz backing. Those ranges are session choices. Too much reduction can make a chorus feel hollow.

**Make the decisions inspectable.** [Steinmetz, Bryan and Reiss](https://arxiv.org/abs/2207.08759) predict interpretable effect parameters with differentiable processing. [Martínez-Ramírez and colleagues](https://arxiv.org/abs/2208.11428) study mixing with already processed sources. We retained editable controls and tested the same layer system on eight previously processed performances and one without a separate FX score. No neural effects model was trained or evaluated here.

## What commercial versions reveal

We reopened 23 complete [catalogued editions](../multimix/results/editions.csv) of ten songs. Six also had an eligible Lift draft with the same song ID. Each song contributed one median across its release versions. These drafts are distinct from the Memory performance used in the listening experiment. Arrangements, vocal speed, codecs and mastering vary. An observed difference cannot identify the number of layers or the producer's plug-ins.

| Across the six paired songs | Released | Lift drafts | Direction across songs |
| --- | ---: | ---: | --- |
| 4–10 kHz relative to 160–420 Hz | −10.16 dB | −14.14 dB | Releases higher in 5 of 6 |
| 1.4–4 kHz relative to 160–420 Hz | −7.44 dB | −9.06 dB | Releases higher in 4 of 6 |
| Side relative to mid, 260 Hz–7 kHz | −8.14 dB | −6.38 dB | Releases higher in 2 of 6 |
| Large change in side-to-mid ratio | 2.53 dB | 4.03 dB | Drafts higher in 6 of 6 |

The last row gives the 90th percentile of the absolute change between adjacent active two-second windows. The first and last row directions held at one and four seconds. The middle bands were less consistent. The [source measurements](results/survey.json) retain all windows' aggregate statistics per recording.

**Implication for the next mix.** A second wide pad can make an already unstable image move even more. We first controlled unusually strong side energy, then brought forward upper detail from the backing and hats in selected sections. No global high shelf was applied to the singer. The earlier [effect study](../effects/README.md) also found that persistence after a peak barely distinguished higher vocal reverb settings on its 81 pairs. Stereo cues alone cannot label a reverb return.

| Whole recording | Previous | Combined | GUrbane |
| --- | ---: | ---: | ---: |
| Large stereo change | 4.69 | 3.41 | 3.17 |
| Side relative to mid | −4.85 | −7.60 | −9.59 |
| Upper detail relative to low mids | −15.24 | −13.96 | −8.12 |
| Bass relative to low mids | 0.69 | 2.18 | 6.40 |
| Large bass change | 9.39 | 10.21 | 7.66 |

All cells are in dB. The [GUrbane release](https://www.nhaccuatui.com/song/5ktqK6lp3AUY) is the available comparison edition. Identity with the [YouTube master](https://www.youtube.com/watch?v=DBWkxJt9HSo) remains unverified. Its roughly 130-second edit is much shorter than our performance. The stereo movement came closer, but the high-band gap is still 5.84 dB and the bass changes became larger. Raising the entire top end or bass by those gaps would ignore the arrangement.

## What survived the controls

All four full mixes use the same dry singer, same notes, same original sends and same master algorithm. The player compares five passages at −19 LUFS-I, with no more than 0.01 LU between mixes in any passage after encoding. The separate FX solo targets −25 LUFS-I for inspection. The following levels come from the decoded full FLAC files.

| Condition | LUFS-I | dBTP | Vocal margin | Mono fold |
| --- | ---: | ---: | ---: | ---: |
| A · Previous Memory | −15.01 | −4.50 | +1.56 dB | −0.87 dB |
| B · Backing edits | −15.04 | −3.86 | +4.52 dB | −0.42 dB |
| C · New returns | −15.07 | −4.61 | +1.31 dB | −0.87 dB |
| D · Combined | −15.01 | −3.88 | +4.11 dB | −0.43 dB |

**The strongest vocal margin belongs to B.** Adding effects alone cost about 0.25 dB. Combining them with the backing changes gained 2.55 dB over A, while yielding 0.41 dB to B. An open listening question is whether the changed backbeat and chord are worth that small loss. The mono figure describes the whole pre-master. Local cancellation can still occur.

The margin is the median ratio of known dry vocal to all other pre-master audio in 1.5–4.5 kHz, over the same 39.52 seconds in all conditions. We used 40 ms frames with active voice and new returns above −50 dBFS. A flag means the new returns come within about 6 dB of the vocal or exceed it in that band. It measures potential competition only. It cannot determine intelligibility, emotional impact or preference.

**Revisions.** A first hand-edited [pilot](results/pilot.json) had 4.84 flagged seconds over 64.76 seconds of active returns. The [final pass](results/receipt.json) had 1.80 over 63.32 seconds. This involved multiple edits. Check 1:19.48, 2:34.96 and 4:20.88 where transients still compete.

**Controlled test on nine songs.** Keeping event times and all other gains fixed, stronger ducking of four returns reduced flags in nine of nine drafts. Median flagged time went from 2.04 to 1.04 seconds. Median return activity went from 35.52 to 34.92 seconds. The planner withheld seven clashing gestures in three songs and retained 272 moves overall. Sources were reused during development. These are engineering checks on a small sample.

**Next listening decision.** Play B and D in random order after the full lead-in. Ask which one makes the second entry feel earned and have the listener repeat the next line. If D loses, remove the snare room first and test again. To evaluate the lower register separately, match the same sung bars and compare the kick and 808 envelope before changing master EQ.
