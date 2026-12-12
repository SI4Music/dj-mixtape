# Develop the song from the singer

Use this route when a finished mix sounds repetitive, a hook needs an instrumental response or the artist asks for new drum, 808 and harmonic writing. It keeps a recorded song's duration and the previously selected drum sounds. The plan and the played events are separate files. For writing from an empty timeline use the [score renderer](render.md).

## Locate the hook by ear and in the recording

Start with the [producer workflow](producer.md), including the full `edit` print and `--print-stems`. Use the brief and the exact session that made that edit. The CLI expects Python 3.11 or later, NumPy, SciPy, SoundFile, Mido and FFmpeg. No external weights are needed for the composition tools.

```sh
W="$PWD/session"
B="$W/brief.json"
S="$W/mix"
python scripts/produce.py song-map --brief "$B" --session "$S" --out "$W/map.json"
python scripts/produce.py compose --brief "$B" --session "$S" --vocal-map "$W/map.json" --direction lift --out "$W/lift.json"
python scripts/produce.py compose --brief "$B" --session "$S" --vocal-map "$W/map.json" --direction drift --out "$W/drift.json"
```

The analysis estimates periodic pitch in short voiced windows. It compares four-bar calls at all twelve pitch-class shifts. Each matched call votes for a common melody in the anchor's key. Read `motif`, `instances`, `consensus`, `bar_pitches` and the alternative anchors. Position zero means the first complete bar in the brief. A pickup can start before the strongest chord change. Set `--anchor 48`, for example, to inspect four bars starting with bar 48. Recheck the octave, opening syllable and return by listening. Noisy separation, rap, harmonies, melismas, sparse notes and a wrong beat grid can mislead the search. A transposed four-bar match by itself does not establish a key change.

An uncertain map may produce a rhythm-only variation. Leave the gap empty, select a clearer call or supply a reviewed motif. Do not promote a low-confidence pitch track to a transcription. Write the music before consulting an external remix when the task is an original arrangement.

For an automatic section plan grounded in drum and bass stems, continue with [phrasing and expressive playing](expression.md). Use `articulate` when the notes and form should stay fixed. The roles `air` and `sustain` reserve the low end or carry a sparse root under the vocal, respectively.

## Turn a short idea into a complete performance

Listen to lift and drift over the same dry singer. The first changes displaced kick groups against a held snare pulse. The second changes kick placement and delays bass replies. They share the same kit, existing bed and effects. Use a brief referring to a real change on the timeline. For a delicate chorus, try removing a whole bar of drums as the singer enters. For a final return, bring the low line back under the same tune in its new key. Keep an earlier return sparse. Avoid copying every vocal pitch into an instrument.

For detailed direction, save a JSON design and supply it to `compose` using `--design "$W/design.json"`. Bind `brief` to the SHA-256 printed in the map. The [worked blueprint](../bench/composition/results/design.json) is tied to one clock. An abbreviated design for a song with at least 32 bars and a five-note motif follows.

```json
{
  "brief": "replace with map.brief",
  "sections": [[0,"rest"],[4,"space"],[8,"verse"],[16,"call"],[24,"answer"]],
  "cuts": [[15,11.5],[23,10]],
  "chords": [[4,4,3],[5,4,3]],
  "strings": [[4,6,0.55]],
  "statements": [
    {"bar":1,"order":[0,1,2,3,4],"slots":[2,7.5,10,13,17],"end":5,"gain":0.92,"reason":"Introduce the call across two bars"},
    {"bar":20,"order":[4,3,2],"slots":[5,7,9],"end":3,"gain":0.64,"reason":"Use only its falling tail"},
    {"bar":29,"lane":"sub","octave":-2,"order":[0,1,2,4],"slots":[1,5,8,11],"end":4,"land":2,"gain":0.88,"reason":"Pass the idea to the bass"}
  ]
}
```

- Each section begins at a listed zero-based bar and continues up to the next one. Use `rest` for no generated rhythm, `intro`, `space` or `coda` for light movement, `verse` and `drive` for different densities, `rise` for pickups and `call`, `answer` or `crest` for the main returns. A rest leaves the lead, bed and deliberately written lines in place. A cut is [bar, sixteenth slot] for the generated rhythm. Sample tails may continue across a boundary.
- A reviewed chord is [bar, root pitch class with C=0, third in semitones]. Use 3 for minor or 4 for major. The harmony writer chooses two pitches from each chord, minimizing leaps, parallel fifths and semitone friction against the voice. Strings entries are [first bar, exclusive end bar, gain]. Mark only regions with reliable harmony. The voicer does not infer extensions or rewrite the existing accompaniment.
- An order lists positions in `map.motif.notes`, starting at zero. A slot is a sixteenth relative to the specified bar and can cross a bar line. Fractional slots allow anticipations. The default lane is `pluck`. Use a negative octave for the low answer. Shift by semitones only after checking the singer and backing. The optional `land` index selects the final 808 glide destination. End controls the last note length in sixteenths. Gate limits every length. Avoid overlapping statements. An explicit 808 line replaces intersecting generated sub events. Each written line has its own strength and articulation.
- Pass a complete section list to override automatic form. A statements or strings list replaces the corresponding automatic list, including an empty list. The final renderer reads the actual events in the composition JSON. If changing form, regenerate those events from the design.

## Print and isolate changes

For the earlier producer edit without an effects pass, omit the three optional FX arguments. If the previous version used [the effect tools](effects.md), supply its unmuted score, matching source bank and exact previous mix as shown. Use `--kit` with both composition and printing when the original session used a custom kit.

```sh
C="$W/lift.json"
P="$W/shaped"
BANK="$PWD/assets/fx/stock"
python scripts/produce.py compose-print --brief "$B" --session "$S" --score "$C" --fx-score "$P/score.json" --bank "$BANK" --previous "$P/mix.flac" --out "$W/performance" --contrasts --print-stems
python scripts/produce.py compose-audit --brief "$B" --session "$S" --printed "$W/performance" --out "$W/performance-check.json"
python scripts/produce.py midi --brief "$B" --session "$S" --composition "$C" --fx-score "$P/score.json" --out "$W/performance.mid"
```

The earlier performance must reconstruct within −88 dB relative RMS after fitting its output gain. Revisit the inputs if this fails. The render holds the original vocal, previous answers, FX and processing settings fixed. New notes can change the response of the shared master. Compare before, rhythm, melody and mix at the same passage. Rhythm replaces the kit, kick and 808. Melody adds the pluck and two string voices over the previous rhythm. The full print combines both changes. A comparison against a different direction must use the same map and design.

Use the seven pre-master WAVs at unity with the same origin. Duplicate the mono kick and bass sum to both channels. The ordered sum is `lead + bed + kit + (kick + 808) + pluck + strings`. Use the receipt for the final gain after `producer.sound.master`. The processed dry vocal path is identical before mastering. Existing vocal sends remain in the bed. Set MIDI bass bend to ±24 semitones. The MIDI captures notes and controls, while the WAVs retain the timbres.

## Decide what survives

Listen for a recognizable gesture at two returns, enough time for the vocal pickup, a reason for the bridge, and a final cadence. Compare a held bar, a dense lyric and an instrumental opening. A sustained low note can carry several kicks. Check whether silence creates anticipation or simply interrupts the groove. A count of different patterns is not a target. Reopen the print, test mono, inspect slide destinations and use the [benchmark and failure cases](../bench/composition/README.md). Keep earlier attempts and separate an independent automatic pass from a manually directed design.
