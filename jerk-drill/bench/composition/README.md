# Five notes, three registers

**Composition study · 12 December 2026** · [Agent guide](../../references/composition.md) · [Nine automatic performances](results/songs.csv) · [Directed project](results/design.json) · [Event audit](results/session.json)

How can a producer develop an idea across a full arrangement while keeping an earlier mix recognizable? We changed the playing and the form over a fixed lead, existing bed, recorded responses, drum sample family and processing settings. The singer and the music grid come from the original-only session. Source-separated vocals can contain backing leakage. A doubled tempo or a wrong chord can affect every part of the answer.

## The worked song

The performance is [Chúc Phúc Cho Em by Minh Vương M4U](https://www.nhaccuatui.com/song/JZsz0Q3XRCjh). It lasts 277.562 seconds. The previous version is the [effects study](../effects/README.md) with its six written vowel-synth replies and backing automation. The new arrangement retains them.

The automatically selected vocal anchor begins at zero-based bar 72. Eleven candidate four-bar calls include the anchor. Eight clear the stricter 0.67 writing threshold. The consensus includes B3–D4–E4–F#4–G4. The two late calls at bars 160 and 168 appear two semitones higher. The [voice map](results/maps/db-6bbc63b179.json) preserves missing pitches, lower-confidence matches, alternatives and clock warnings.

The [automatic score](results/scores/db-6bbc63b179.json) proposed seven short replies. For the delivered interpretation, the [arranger's blueprint](author.py) selects the form, changes several uncertain chord readings and assigns 20 phrases to pluck and six to 808. The voicing search chooses two upper lines. Register changes, omissions and deliberately placed silences are authored decisions. These edits are excluded from the automatic nine-song summary.

| Time | Musical decision |
| --- | --- |
| 0:02.38 | Introduce the full ascending shape on a picked-string sound. Delay the first new kick until bar 9. |
| 1:08.79 | Hand the shape to the bass. Leave the next sung pickup without generated rhythm. |
| 1:34.72 | Open the next return with a fuller kit, then withhold the downbeat at an answer. |
| 3:30.34 | Remove eight bars of new percussion and bass. Keep the old bed and let two upper voices move around the vocal. |
| 3:53.50 | Re-enter in the lifted key. The transposed 808 phrase follows at 4:13.7. |
| 4:16.6 | Stop the principal rhythm. A light coda and the existing vowel-synth ending complete the form. |

The previous score had 361 of 374 bass attacks within 35 ms of a kick. The directed version has 174 of 340. The new print includes 74 plucked notes and 89 string notes. Bass gates total 139.78 s, up from 106.12 s. Distinct rhythm patterns increased from 22 to 55 as the number of bars with a kick, snare or bass event declined from 180 to 156. These figures describe differences in writing. They do not grade the groove.

## Earlier attempts and remaining issues

The [first draft](results/first.json) punctuated the intro with isolated low hits, then dropped the bass completely. Its 90th-percentile low-band movement reached 12.20 dB. The final score keeps the opening light and writes a more sustained entry. The same measurement fell to 5.82 dB. The two available [H2O Drill](https://www.nhaccuatui.com/song/eKRyC8JYZzdd) and [SUNRED](https://www.nhaccuatui.com/song/d1POkzzXOg3W) editions span 2.68–5.47 dB. The new value is still above that range. We kept the exposed bridge for its musical purpose. [All measured differences](results/references.csv) include the earlier print and the alternative with later bass responses.

The high-band movement measurement is 4.10 dB against a 4.09 dB release median, while total 6–10 kHz share remains about 1.48 dB lower. The 180–420 Hz share is 1.82 dB higher. The reference editions have different arrangements, durations and mastering. A close result on one dimension provides no listener ranking. The earlier reference measurements informed the revision, so these are development cases.

## Automatic controls

Nine prior original-only sessions were reprinted using the lift direction and no song-specific design files. Five used the earlier automated backing moves. The other four used their effects pass. Each earlier print was reconstructed below −121 dB relative RMS before writing a comparison. All paired FLACs were matched at the meter's 0.1 LU resolution. The highest revised peak was −3.6 dBTP.

| Median across nine works | Earlier | Automatic |
| --- | ---: | ---: |
| Distinct bar patterns | 23 | 48 |
| Bass gate time in seconds | 106.12 | 151.86 |
| 808 glides | 80 | 31 |
| Slides wider than an octave | 6 | 0 |
| Snare attacks within 40 ms of a kick | 4 | 0 |
| Low-band movement in dB | 3.78 | 3.15 |
| High-band movement in dB | 3.86 | 3.93 |

The generic policy wrote 55 instrumental replies. The longer bass gates reduced low-band movement in eight of nine cases. Audition a shorter bass phrase if the sub feels continuous. More distinct patterns can weaken a memorable groove. Test the original loop as a competing choice.

The [first timing check](results/initial-check.csv) caught 12 close snare and kick pairs in Lo Người Ướt Áo and nine in Sự Thật Đã Bỏ Quên. In fast bars the ghost now comes before the late kick. The [next check](results/before-gate.csv) preserved that change. We then corrected the pitch analysis to retain raw frame energy before normalizing autocorrelation. The final run rejects near-silent pitched bleed. A deliberate kick and snare unison can still be written. A proximity notice is a prompt for review.

## Measurement and replay

- The detector estimates normalized autocorrelation on a 60 ms tapered window every 20 ms at 11,025 Hz. It pools voiced pitch-class evidence over eight cells per bar. Four-bar comparisons search twelve transpositions and suppress overlapping window hits. Candidate threshold is 0.57 cosine similarity. A 0.67 threshold restricts automatic writing. No labeled hook-retrieval accuracy was established.
- The initial motif is a short sequence chosen for movement, distinct pitches and a possible held ending. The score can quote it in a different register, compress its rhythm or end on a different degree. The two-part voicing search balances register, smooth motion, the current chord third, semitone friction and parallel fifths. This is a symbolic and signal-processing implementation with direct note controls.
- Rhythm diversity counts unique sets of quantized bar-relative kick, snare and sub positions. It ignores pitch and velocity. Bass gate time sums note lengths. Movement follows [the earlier two-second spectral protocol](../effects/README.md). The comparisons cover whole recordings, without aligning lyrics across releases.
- The directed FLAC and all three controls measure −15 LUFS. The directed peak is −4.6 dBTP. Seven pre-master stems rebuild the print within −132 dB relative RMS. The dry lead stem matches the prior samples exactly. Gain reduction downstream may respond differently to different music. The ten-track MIDI includes two independent string lines and 808 bend data. All 503 bass, string and pluck onsets match the event list within 0.3 ms.
- The private [blind manifest](results/listening.json) includes 11 real contrasts and an identical-audio control. The largest measured spread after encoding is 0.02 LU. No listener votes were collected. Browser playback and signal checks do not establish intelligibility, subjective originality or parity with a professional record.

Run from the skill root. No third-party audio or checkpoints are needed for these controls.

```sh
python bench/composition/verify.py
python bench/composition/test_composition.py
```

For a fresh print, follow [the composition workflow](../../references/composition.md). For the authored project, use the original session's brief and the archived map to run `author.py BRIEF MAP DESIGN`. Use that design once with lift and once with drift. The [directed events](results/directed.json), [late alternative](results/late.json), [all automatic scores](results/scores/) and map hashes identify the archived performances. The standalone DAW project has the exact replay commands. Earlier backing, clip and kit rights still apply. Use the supplied music only for private noncommercial review.

For full evaluation, provide local source sessions and printed baselines as in the [effects pilot](../effects/README.md). Under WORK place maps/CASE.json, prints/CASE, return, late and lift. Return holds the directed print with contrasts, late holds the alternate groove and lift holds the rejected first draft. Preserve the earlier version in return/before.flac. Use a fresh output folder.

```sh
python bench/composition/evaluate.py "$WORK" "$SESSIONS" "$BASELINES" "$WORK/metrics"
python bench/composition/audition.py "$WORK" "$WORK/private-deck"
```
