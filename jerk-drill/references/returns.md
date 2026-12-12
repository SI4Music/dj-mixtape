# Write a return that changes the song

Begin with the best available printed composition from [the listening workflow](listener.md). Keep its singer, clock, previous edit, kit, effects plan and vocal pitch map. Work on the relationship between the early, middle and last entrances.

Read the [aesthetic review](taste.md) alongside every comparison. The extra pass checks whole-song pauses, opposing short-window estimates and sensitivity to a shifted excerpt. The original print decision remains available separately.

Follow the [musical memory guide](memory.md) when the entrance is plausible in isolation but the late reply still feels unearned. Compare the same recorded ending after two different earlier cues.

## Choose an audible objective

- **Lift.** Save some weight on the first visit, leave room in the lead-in and give the last return a clearer arrival. If the song should settle at the end, a measured decrease may be exactly right.
- **Suspension.** Let the singer start before the kick. Lengthen the wait on later visits and restore the familiar rhythm after the interruption. Resolve the bass onto a known root. Leave uncertain pitches out.
- **A melodic reply.** Find a gap outside active backing replies and effects. Start with two notes from the singer. A later answer can compress the rhythm, exchange the order, change register or resolve on another chord tone. Leave the gap open when the singer or another instrument already fills it.

The [research report](../bench/arc/README.md) gives measured limitations. A late entrance can be predictable. A brighter ending can be less convincing. Keep effect, intention and preference separate.

## Run the experiment

Install the optional local listener and its verified weights as in [the setup guide](listener.md). The extra trajectory model in this package uses DEAM under CC BY-NC. Run from the skill root. The parent is a folder containing the existing composition, receipt and lossless print.

~~~sh
W=/path/to/session
MODELS="$HOME/.cache/drill-listener"
python scripts/produce.py evolve --brief "$W/brief.json" --session "$W/mix" \
  --parent "$W/listening" --models "$MODELS" --aim balanced \
  --threads 2 --out "$W/returns"
~~~

For an effects session supply the corresponding `--fx-score`, `--bank` and `--previous`. Use the same `--kit` as the parent. If fewer than three sufficiently separated entries are available, the command copies the incumbent and reports a hold. This experiment covers full vocal arrangements with an existing drum chart.

1. Read `scores/plan.json` for the three sites and unfilled gaps. Bars start at zero. The command prefers entrances in the written form and can use the brief's recurring sections. It does not infer three separate lyrical choruses from the singer's words. It excludes protected bass statements. Each intervention is confined to four bars before and four bars from the entrance.
2. Compare `lift/mix.flac` and `suspension/mix.flac` against the parent. The first reduces or varies attacks under the early visit. The second delays the downbeat kick by up to two beats. The writer checks for a nearby snare or clap. A short pickup leads into each change where there is space. The rest of the score remains fixed. Master processing and tails can affect a wider interval.
3. Inspect `review.md`. Use the same lyric and include several seconds on either side. Check the strongest objection to each change. An unverified kick is a reason to inspect an entrance. The estimate uses the actual kit sample. A beat that is intentionally late is judged against its written time.
4. Read `summary.json` for the retained print and any ideas worth auditioning. The Lift check requires a positive final rise, a larger final rise than before and a stronger last-versus-first contrast. Suspension needs three verified, increasingly delayed kicks. These directional checks are exploratory. The listening rule still requires stable evidence against every eligible alternative and screens for a loss of local vocal exposure. Keep a hold as a hold.
5. The root contains the selected `mix.flac`, `composition.json` and `receipt.json`. Retain both alternative folders. The complete trajectory, individual musical estimates, onset checks and vote-free decision are stored separately in `evidence.json`, `identity.json` and `decision.json`. If playback preference matters, use the [blind comparison tools](producer.md) with matched levels.

## Question the melody

When Lift contains an extended reply, isolate that one decision. The following replay is for a session without an extra effects pass. For a shaped backing pass the same effect arguments to the Python function in [counterfactual.py](../bench/arc/counterfactual.py).

~~~sh
python bench/arc/counterfactual.py "$W/brief.json" "$W/mix" \
  "$W/returns/lift" "$MODELS" "$W/answer-test"
~~~

Listen once with the line, once with the first two pitches exchanged and once with it removed. The swapped control preserves pitch inventory, timing, dynamics and the final resolution. Disclose any reversal caused by moving the listening window. If a change improves only a numerical proxy, preserve it as an experiment.
