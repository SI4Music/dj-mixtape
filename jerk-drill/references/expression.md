# Compose and play against the singer

Use the original session from [the producer workflow](producer.md) with a full edit, its printed stems, the four original separation files and the [vocal map](composition.md). Start with one question the artist can hear. Should the first verse float above a single bass note, or should the kick wait until the hook? Which instrument should answer a repeated line? Decide whether a new note is needed before adding another effect.

## Keep the performance and the writing separable

Run from the skill directory with the session elsewhere. Change the locations to match the session. Use a new output directory on each run. The commands below assume an edit without an extra effects pass.

```sh
W=/path/to/session
B="$W/brief.json"
S="$W/mix"
T="$W/stems"
P=scripts/produce.py
python "$P" song-map --brief "$B" --session "$S" --out "$W/map.json"
python "$P" compose --brief "$B" --session "$S" --vocal-map "$W/map.json" --out "$W/earlier.json"
python "$P" articulate --brief "$B" --score "$W/earlier.json" --strength 1 --out "$W/feel.json"
python "$P" direct --brief "$B" --session "$S" --vocal-map "$W/map.json" --stems "$T" --intent kinetic --out "$W/kinetic"
python "$P" direct --brief "$B" --session "$S" --vocal-map "$W/map.json" --stems "$T" --intent build --bass-anchor 1 --out "$W/build"
python "$P" direct --brief "$B" --session "$S" --vocal-map "$W/map.json" --stems "$T" --intent flow --bass-anchor 1 --out "$W/flow"
python "$P" compose-print --brief "$B" --session "$S" --score "$W/flow/played.json" --print-stems --out "$W/flow-print"
python "$P" compose-audit --brief "$B" --session "$S" --printed "$W/flow-print" --out "$W/flow-audit.json"
python "$P" midi --brief "$B" --session "$S" --composition "$W/flow/played.json" --out "$W/flow.mid"
```

For an effects session pass the same `--fx-score` to direct, compose-print and midi. Also supply the corresponding `--bank` and `--previous` to compose-print. The planner reserves the earlier vocal and keys replies and active pitched, reverse, throw and rake cues. Check the actual return tails. The initial `before.flac` in a composition print is the input edit or effects mix. To test writing, render the earlier composition separately.

| Question | Compare matched prints |
|---|---|
| Does playing change the feel? | earlier.json and feel.json |
| Does the new writing work by itself? | earlier.json and kinetic/written.json |
| Does articulation help after rewriting? | kinetic/written.json and kinetic/played.json |
| Does the opening need an earlier kick? | kinetic and build with the same bass amount |
| Should the pulse continue under quiet singing? | build and flow with the same bass amount |

## Read the decisions

- `design.json` is an editable blueprint. `written.json` is the actual note list. `played.json` is a performance of that list. The processing order is expression followed by optional bass support. Retain the unmodified chart.
- `decisions.json` gives measured local evidence, viable actions, reasons, the winning path, runner-up and cost of forcing each alternative after optimizing the rest of the song. A margin below 0.05 flags a close decision under these rules. Zero can mean a tie. Weights are musical hypotheses. They are not calibrated probabilities. Treat the alternative as a proposal until it has been rendered.
- Inspect the opening, each vocal pickup, an unpitched passage, a close decision, the busiest hook and the last cut. Check whether a silent phrase feels intentional. Check a long sustained passage for an obvious repeated pattern. If necessary edit just those sections or statements in the design, rerun `compose --design`, then `articulate` on the new score and print again. The flow arrangement can sustain the same figure for too long.
- `kinetic` follows the original breaks closely. `intimate` gives the singer more space. `build` proposes an earlier pulse during long introductory breaks with active singing. `flow` can hold a root with sparse hits through quieter sections. Choose among them by the passage. Use `--direction drift` on both sides of a controlled comparison if changing the underlying rhythm.
- `--strength` ranges from 0 to 1. Zero bypasses the performance layer exactly. The written sixteenth slots remain intact. MIDI timing follows the played attacks. The WAVs also include hi-hat damping. Use the first score again to avoid applying the treatment twice. `--bass-anchor` on direct ranges from 0 to 1 and defaults to zero. It raises bass velocity and extends stationary roots into available time, leaving slides and written responses at their existing lengths. Keep it fixed when judging two different forms. Use zero to isolate playing.
- The planner needs no model download. It uses original stems and a small derived [Groove MIDI profile](../bench/expression/results/profile.json). The profile credits and test procedure are in [the report](../bench/expression/README.md). Skip a forced pitched reply when pitch evidence is weak. Check uncertain grid flags, pitch shifts, attacks over consonants, sample rights and the kit's noncommercial terms.

## Compare complete prints

Follow [automatic listening and selection](listener.md) after printing Flow, Kinetic and Build. Keep the baseline eligible and compare its strongest objection to the proposed change. Check the song decision and any local rewrite separately.

## Hear the chart

Use the blind tool first for a preference judgment. For inspection, encode the earlier, build and flow prints to aligned 44.1 kHz stereo MP3 files and run the following command. The output embeds local audio. Keep it private. It shows the Flow decisions during all three takes. Match the supplied audio to the corresponding prints by ear and receipt. The viewer checks duration, measured peak and level. It cannot identify an unrelated recording with the same duration.

```sh
python bench/expression/room.py --brief "$B" --folder "$W/flow" --earlier "$W/earlier.mp3" --build "$W/build.mp3" --flow "$W/flow.mp3" --title "Song and artist" --out "$W/studio.html"
```
