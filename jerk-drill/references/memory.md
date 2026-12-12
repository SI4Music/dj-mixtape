# Hear a phrase across the whole song

Start with a [printed composition](returns.md). Keep the original audio and the singer's timing. Make the first decision before seeing a score. Name the musical idea a listener might retain, the moment they might expect it back and the purpose of its return.

## Read the print

~~~sh
python scripts/produce.py memory --brief brief.json --printed selected --out trace
~~~

Use a directory containing the matching `composition.json`, `receipt.json` and `mix.flac`. Read `trace/memory.json`. The audit checks identities, length and note timing. It requires no additional weights. A single mixed recording needs a composition session first. The pitch trace describes the written parts and their relation to the earlier vocal transcription.

- **Sections.** Follow the clock from the first to the last bar. At a late chorus, check which role normally follows that visit in the training set. Read the original and mapped roles side by side. The brief uses coarse terms such as lift and strip. A mapping to prechorus or break may be wrong for this performance.
- **Audio returns.** Compare the suggested 4, 8 and 16 bar passages at the indicated seconds. Inspect the singer, the sub rhythm and the tone of the backing independently. A strong match can come from the unchanged original recording. A weak one can come from a key change.
- **Statements.** Read `against_vocal`, `nearest`, attack times and the distance in bars. Label the operation by ear. A reversed three-note response can keep the voice's identity even when its closest numerical match is another phrase. An absent match for a two-note fragment is expected.
- **Before each note.** `mode_step` is the predicted interval in semitones. `uncertainty_bits` describes the spread of possible continuations. `surprise_bits` is the cost of the observed interval after it arrives. The two edge bins include all leaps of at least an octave. Compare the adaptive reading with `population_bits` and `guarded`. If a new idea looks surprising only under the adaptive model, question its memory before editing the music. Preserve all readings in the report.
- **After the note.** Inspect the chord estimate and the following vocal or bass note. An extension over a triad may be exactly the right color. Check `print_check.margin` on each important pluck. A nonpositive value means a control template matched at least as well. Recheck the actual sound and stem before drawing a conclusion. The test only supports the built-in pick sound.

## Turn a diagnosis into a writing decision

Use the timed `prompts` as starting points. Keep the parent as a control. Try one change at a time.

| What you hear | Print and compare | What would favor the edit |
|---|---|---|
| A familiar answer goes stale | Retain its pickup. Remove the last pitch on one middle visit and give it back later. | The missing note can still be anticipated and the later return gains meaning. |
| A variation loses the vocal | Restore the first two intervals or the original rhythm. Vary the other dimension. | The identity comes back without covering a consonant. |
| The last phrase feels arbitrary | Keep the ending absolutely fixed. Teach its contour earlier in a vocal gap. | The return is easier to recognize and the desired tension survives. |
| An expected root feels flat | Keep the cue and rhythm fixed. Exchange the last two notes to leave an extension under the next line. | The color supports the lyric and the next downbeat still makes sense. |
| The drop sounds dramatic but leaves little impression | Compare the perceived rise from the setup with the enjoyment of the destination. | An improvement persists after hearing the whole passage and the following phrase. |

Do not optimize an average number of bits, reward every repeat or force a tonic. Compare the first and last minute as well as the strongest loop. Keep a take provisional if the musical argument depends on a listener response that has never been measured.

To test the effect of hearing the opening through the late return, continue with the [full lead-in and omission study](context.md). Reserve unseen listeners for that first pass.

## Cross an earlier cue with a later answer

For a controlled experiment, adapt [the example plan](../bench/longform/example.json). All bar numbers and source note indices start at zero. Slots are in sixteenths. Choose existing single pluck statements at the cue bars and at a later return. Check the local key, exposed vocal gaps and FX tails manually. The experiment rewrites the selected pluck lines and keeps all other events fixed across the four conditions. The parent can differ in both rhythm and notes.

Specify two orders of the same indices with different final pitches. Preserve the final call's original order and provide its slots. Leave at least twelve bars between the last cue and the answer in this experiment. Keep each line inside its bar. The example is specific to one clock.

~~~sh
python scripts/produce.py memory --brief brief.json --printed selected --plan plan.json --out design
for take in cue0-reply0 cue0-reply1 cue1-reply0 cue1-reply1
do
  python scripts/produce.py compose-print --brief brief.json --session session \
    --score "design/$take.json" --out "prints/$take"
done
python bench/longform/listen.py brief.json prints private-study "Return study"
~~~

Carry forward the parent's kit and any FX score, bank and previous master using the same `compose-print` options. Verify each new mix with the ordinary [review workflow](taste.md). The study builder checks chart and receipt identity, fixed timing, gains, pans, unchanged accompaniment and the pitch inventory. It creates a local `listening.html` and `session.json`.

**Listen in order.** Take one uninterrupted pass per randomly assigned letter. Rate recognition, surprise, release and enjoyment separately. Compare two letters with the same ending, then two with the same history. Use the reveal only after recording initial impressions. Notes can be downloaded locally. Repeated exposure, seeking and seeing the answer change the task. The file records them for interpretation. A single replay has no population interpretation.

**Deliver.** Include the parent, the alternate chart, the exact source times and the reason to prefer or retain either. Indicate whether a claim comes from the score, a signal check, the agent's musical interpretation or a human response. The controlled excerpts use a common decoded backing. Deliver an unspliced master separately. Read [the evidence and limitations](../bench/longform/README.md) before recommending a change.
