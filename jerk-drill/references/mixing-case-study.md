# Mixing case study

The study used Nick Chen's published UK drill bounce and stems, Mike Senior's before-and-after audio for Preslin Davis' “Side Effects,” and the skill's original 16-bar instrumental. All energy shares below are percentages of stereo power measured between 25 Hz and 16 kHz. Excerpt loudness and peaks were measured after decoding to 48 kHz. See the [review method](mix-review.md).

## Nick Chen's UK drill production

The released exercise supplies a stereo master plus aligned source tracks. The first eight-bar passage after the initial drop, 13.714–27.429 s, and the following passage contain different distributions of low-end and upper-band energy.

| Master window | 25–120 Hz | 120–350 Hz | 2–5 kHz | LUFS-I | Peak-to-loudness |
| --- | ---: | ---: | ---: | ---: | ---: |
| 13.714–27.429 s | 81.0% | 9.8% | 3.6% | −13.26 | 13.03 dB |
| 27.429–41.143 s | 75.4% | 12.0% | 5.5% | −14.08 | 13.81 dB |

In the first drop, the published 808 stem has 95.2% of its measured energy below 120 Hz. The drums stem has 17.7% between 120 and 350 Hz and 8.0% between 2 and 5 kHz. The finished mix loses under 0.05 dB to mono folding in both measured bands below 120 Hz, while its 2–5 kHz band drops about 1.94 dB. The downloadable drums file combines percussion, so its numbers describe the drum stem as a whole.

This mix demonstrates how centered sub and upper percussion can coexist with substantially more width higher up. The section shift also shows why a single spectral target would miss the arrangement change. Solo the actual kick and 808 to decide which supplies the impact or sustain in the new song. [Splice production walkthrough and downloadable stems](https://splice.com/blog/uk-drill-with-drill/).

## Preslin Davis, “Side Effects”

The original and remix were matched to corresponding material using their short-time midrange envelopes. In the two windows below, the remix is approximately 0.26 s later. Each row compares the same 12-second passage.

| Original start | Mix | 25–120 Hz | 120–350 Hz | LUFS-I | True peak | Peak-to-loudness |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| 12 s | Original | 24.9% | 36.4% | −17.14 | −1.86 dBTP | 15.28 dB |
| 12 s | Remix | 63.5% | 12.4% | −9.59 | +0.81 dBTP | 10.40 dB |
| 24 s | Original | 23.7% | 39.5% | −16.37 | −1.65 dBTP | 14.72 dB |
| 24 s | Remix | 62.4% | 14.9% | −9.12 | +0.72 dBTP | 9.84 dB |

The first remix excerpt is 7.55 LU louder at the supplied level. Attenuate it by about 7.55 dB for a matched first comparison. Its exported peak and crest are characteristics of the published file.

The original bass and processed upper bass examples keep substantial energy in the 120–350 Hz band, 40.2% and 42.9% respectively. The added sub sample has 99.7% of its measured energy below 120 Hz. This illustrates the two controls in Senior's account. The added layer sets deep weight, while the upper part can be shaped for note definition and space around the kick. Senior also varied kick sample length with rhythmic emphasis. [Mix Rescue account](https://www.soundonsound.com/techniques/mix-rescue-preslin-davis), [downloadable WAV examples](https://www.soundonsound.com/techniques/mix-rescue-preslin-davis-media).

The same source supplies beat-gap and continuous-beat versions of a vocal passage. Both measure −9.91 LUFS-I across the 3.15 s preview. At 1.20–1.30 s, the gap version's broadband RMS is 7.2 dB lower. Check phrase-sized arrangement edits in context. The whole excerpt's loudness can stay the same while space opens around one word.

## Revision trials on the jerk drill demo

The first hook runs from 9.474 to 15.789 s. At the original highest sample, 12.65085 s, the aligned motif, kick, and 808 contribute roughly +0.256, +0.178, and +0.186 in full-scale sample units. Their coincidence is the immediate cause of the peak. The second hook repeats the pattern near 20.546 s.

A polarity check also shows why a global flip would move the problem. At 14.216 s the original kick-plus-808 power is 2.24 dB below the sum of their independent powers in the measured band. A flip would take it 1.47 dB above. At 12.636 s the same flip changes a 2.00 dB reinforcement to a 3.80 dB cancellation.

1. Lower the 808 fader by 2.5 dB. This reduces the first hook's 25–120 Hz share from 68.6% to 57.1%. The same transient still sets the sample peak and hook peak-to-loudness rises from 13.01 to 13.33 dB. Use this move when the balance calls for more kick and address the local peak separately.
2. Add a filtered parallel harmonic return at −11 dB on the generated 808. The bass stem's 160–5,000 Hz mono band rises from −20.37 to −18.98 dB relative to its full measured power in the hook. The composite peak still needs attention. Check the return against the lead and keep it lower if it masks important syllables or notes.
3. Ride the motif gain around the two recurring hook peaks. Start at 12.632 and 20.526 s, apply −4.5 dB over 100 ms, and taper each edge over 8 ms. Preserve the kick and 808 levels from the preceding pass. This moves the first hook from 13.46 to 11.84 dB peak-to-loudness. The first matched hook pair is 0.01 LU apart and the revised true peak is 1.17 dB lower.
4. Check the verse separately. The first hook correction leaves a similar collision around 6.329 s. A separate −3 dB, 90 ms motif ride starting at 6.316 s brings the verse peak-to-loudness from 13.19 to 12.55 dB while preserving the hook measurements.

| Premaster window | Original peak-to-loudness | Final peak-to-loudness |
| --- | ---: | ---: |
| Verse, 3.158–9.474 s | 12.73 dB | 12.55 dB |
| Hook, 9.474–15.789 s | 13.01 dB | 11.84 dB |
| Hook reprise, 17.368–23.684 s | 12.82 dB | 11.77 dB |

The final 25-second WAV measures −14.65 LUFS-I at −1.35 dBTP. The original is −15.80 LUFS-I at the same true peak. The renderer used linear master gain for both. For the A/B hook excerpts the original is −17.00 LUFS-I and −3.99 dBTP, and the revision is −16.99 LUFS-I and −5.16 dBTP.

The motif is an instrument in this demo. Use the published vocal comparison to guide future phrase edits, and use aligned vocals and backing when applying the lead-versus-bed analysis to a new recording. The trials establish changes in balance, spectral translation proxies, and crest. The matched audio supports a separate listening decision about bounce, timbre, and diction.
