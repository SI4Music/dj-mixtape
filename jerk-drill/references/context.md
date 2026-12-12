# Does a variation earn its place?

Decide what the late phrase should do for this singer. It may settle an uneasy verse, make a familiar hook feel unfinished or leave room for a word. State the strongest rival explanation before looking at any model output. A brighter note may sound more resolved for purely local reasons.

## Look for natural alternatives

Use the [musical memory guide](memory.md) on a verified composition print. For each return, listen back from the opening before looping its landing. Record the preceding vocal line, rhythm, register, harmony, space and first changed attack. Then run the score check.

~~~sh
python scripts/produce.py branches --brief brief.json --printed selected --out alternatives.json
~~~

The tool looks for a common opening of 3 to 16 notes with two different continuations previously heard in the same print, allowing transposition. It compares each occurrence's lead-in to the current one. The default comparison uses eight earlier scored notes and their onsets. `by_depth` shows what changes with 1, 8, 32 and 128 earlier notes. It can retrieve a much older occurrence. These are written statements in the score. Inspect the vocal and backing separately.

- If `lead_match` differs from `repeat`, audition both. If it differs from `alternate`, ask what the earlier passage has in common with this one. Check the same rhythm over a different chord.
- Inspect `context_sensitive` when a wider window changes the suggestion. With `unseen`, the writer chose a third option. Save it. A tie, a missing pair or two equally plausible ideas should remain open.
- A score that has taught only one answer will often have no eligible pairs. Run a controlled comparison below. Never supply unseen notes from a reference release as history.

## Keep the recording constant

Use the [crossed plan](../bench/longform/example.json) as a structural example. Supply your own bar numbers, rests, contour and initial pluck statements. Select two earlier cues for the order test. Render all four prints using the [same settings](memory.md) and the original kit, FX, backing controls, and vocal. Keep the timing, pitch inventory, velocity and all unselected events fixed.

~~~sh
python scripts/produce.py memory --brief brief.json --printed selected --plan plan.json --out design
for take in cue0-reply0 cue0-reply1 cue1-reply0 cue1-reply1
do
  python scripts/produce.py compose-print --brief brief.json --session session \
    --score "design/$take.json" --out "prints/$take"
done
python scripts/produce.py omit-reply --brief brief.json \
  --printed prints/cue0-reply0 --out space.json
python scripts/produce.py compose-print --brief brief.json --session session \
  --score space.json --out prints/space
python scripts/produce.py context --brief brief.json --prints prints \
  --space prints/space --title "The late answer" --out first-listen
python bench/context/playback.py first-listen/index.html first-listen/manifest.json playback.json
~~~

Where applicable, include `--kit`, `--previous`, `--bank` and `--fx-score` on every render. Use a fresh output folder. Check the manifest, including the count of positive attack margins for each base print, and inspect lost attacks or exposed edit tails. The effects must survive the entire performance. Audition the result in the mix. The optional playback check needs FFmpeg, SoundFile with MP3 support and room for a temporary stereo float file.

The study uses an opening-to-answer excerpt plus a short tail, a shared decoded backing and short crossfades outside each intended change. `Space` keeps the call, effects and accompaniment. If a gap still contains a response from another instrument, describe that explicitly. For a release, render the chosen score continuously.

## Choose the appropriate listening pass

**Studio** lets an informed producer explore freely. All letters refer to the two note orders shown. Compare the same ending after AA and BA. Then compare the same ending after AB and BA. Next change the ending while keeping the setup fixed. Compare each to Space. Use Short to challenge a decision that might depend entirely on the last chord. Restart from the beginning after a cue change. Record a timestamp and one audible observation per comparison.

**First listen** randomly assigns one complete passage. Use separate first-time listeners before disclosing versions or the question behind the cue. One rating per person, no seeking, no prior exposure, no interruption. Collect fit first, then recognition, surprise, release and enjoyment. The export stays local. Use ordinary informed consent and retain only voluntarily provided records. Track assignment, attrition, prior familiarity, device and repeat participation separately for a formal study. The page cannot verify attention.

~~~sh
python bench/context/responses.py first-listen/manifest.json study-summary.json responses/*.json
~~~

Read [the study design](../bench/context/README.md) before interpreting a difference. An effect confined to recognition supports familiarity. An effect confined to Short suggests local color. If Space improves fit without a loss of intended tension, try leaving the call alone. If variation helps release but hurts the lyric, move the answer into the next gap and compare against the original. A surprise can be useful without release. Report uncertainty by question and song, then retest on another song. Keep the previous print until there is a musical reason to replace it.
