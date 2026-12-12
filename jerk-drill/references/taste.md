# Challenge a musical decision

Use this check after rendering two or more ideas on the same performance. The listener considers three passages and a dry lead. This additional pass tries to find a reason to question that decision. The [evidence](../bench/taste/README.md) supports using it for review. The models have little evidence for choosing a finished vocal arrangement on their own.

## Make one claim before playing the results

Choose an audible intention. For example, delaying the root should let the singer finish a line while the earlier drum pattern still implies the pulse. Mark the word, expected attack and following bar. Save which musical element can move, what must stay fixed and what would disprove the idea. Keep a copy of every take.

Run [listen](listener.md) or [evolve](returns.md). Each nonidentical comparison adds `taste.md` and `taste.json` beside the existing `decision.json`. For listen, look inside `first/` and, when present, `second/`. For evolve, look in the run folder. A hold for an ineligible song has no comparison.

Recheck a saved run without loading neural weights. Supply the exact original print folders. When the output folder contains the retained master it can stand in for that identical file.

~~~sh
python scripts/produce.py taste --audit "$W/returns" \
  --print-dir "$W/listening" --print-dir "$W/returns/lift" \
  --print-dir "$W/returns/suspension"
~~~

The command checks file digests against saved evidence, reopens the stereo prints, and refreshes the two taste files in the audit folder. It leaves the score, selected audio and listener decision intact. Use the directory with all the original evidence. For local rewrites give all three printed paths. The short-window model is bundled. It runs locally using NumPy, SciPy and SoundFile.

## Review the objections

1. **Start with the long view.** The complete scan finds interior quiet spans at least two seconds long. Listen across both sides. Keep an intentional rest. If a word or reverb tail is cut, restore that tail before moving any drums. Compare a second section after every repair.
2. **Listen to the disagreement.** Positive margins favor the alternative on that axis. The two axes estimate short-term musicality and fidelity from the same underlying descriptors. They are correlated. A direction change under a 1.5 s shift, a tiny margin or opposing estimates calls for another listening position. A stable sign can still be wrong.
3. **Check the cause by changing one thing.** A rhythm objection suggests undoing only one changed kick attack, a pitch objection suggests muting a reply if present, and a timbre objection suggests bypassing the changed processing. The named feature family is the largest signed model contribution. It cannot identify the instrument responsible. Check the chart first. Keep the singer and all other parts fixed. For note order use the [melody intervention](returns.md).
4. **Watch for shortcuts.** Nearly copied waveforms, an unchanged passage, a common performance under a strong fixed filter or silence trigger withholding. Review the raw flags. A deliberate stutter can be artistically right. Never award composition credit for a filtered copy, a jump in level or an analysis artifact. Do not optimize a generator against these margins.
5. **Decide within the musical brief.** The primary judgment stays in `decision.json`. A conflicting diagnosis requests an audition. It supplies no votes and cannot overturn a technical veto. When a verified fault contradicts the plan, repair and render a fresh comparison. When an artistic decision remains unresolved, keep the selected print and one contrasting interpretation. Describe the most audible decision, its timestamp and the strongest reason to reverse it.

## Report responsibly

Distinguish neural estimates, observational labels from earlier public studies, deliberate counterfactuals, and new feedback from actual listeners. Report separate counts for each. Do not infer a person's taste, identity, emotional state or linguistic understanding from these features. Never turn these margins into a percentage of listeners. Use the [replay notes](../bench/taste/reproduce.md) before comparing releases.
