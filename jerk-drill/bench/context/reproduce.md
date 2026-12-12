# Reproduce the lead-in studies

Work from the installed skill root with Python 3.12, NumPy, SciPy, SoundFile with MP3 support, Mido and FFmpeg. Keep research inputs outside this directory. Review the license, informed use conditions and storage requirements of each source. The package contains code, aggregate results, source locators and digests. It omits the raw participant files, stimulus audio and rendered private masters.

## Offline checks

~~~sh
B=bench/context
python "$B/test_context.py"
python scripts/produce.py branches --help
python scripts/produce.py omit-reply --help
python scripts/produce.py context --help
mkdir -p replay/context
python "$B/responses.py" "$B/results/print.json" replay/context/status.json
cmp "$B/results/status.json" replay/context/status.json
~~~

The zero-response file is the expected state before any listening. The unit tests construct artificial values only in memory to check signs, missing cells and screening. They are never exported to the listening dataset.

## Published sources

- [Cassano-Coleman, Izen and Piazza](https://doi.org/10.1177/09567976251400331) with the [OSF project](https://osf.io/mej7a/) and [pinned research repository](https://github.com/riesacassano/Scramble_Music/tree/ef8764a2042b7356c13360583dba2024e809cc8f). Prediction uses primary reports reconciled against the processed CSV. Memory uses the single-block subset of the processed release. The 243 MP3s in [the stimulus manifest](stimuli.json) are the 81 analyzed prompts and their probes.
- [Popescu and Holman](https://doi.org/10.1177/10298649261419790) with [data and analysis script](https://osf.io/stevm/). The listener-centered comparison subtracts each person's unweighted mean across the six conditions. The matched stimulus analysis uses the filename portion after the first underscore.
- [You, Sun, Li and Yang](https://doi.org/10.1525/mp.2024.2329498) with the [behavioral ratings](https://osf.io/rzyat/). The custom contrasts are descriptive participant averages. The five windows overlap in participants and items.
- [Wang and colleagues](https://arxiv.org/abs/2008.07142) and [Dai, Zhang and Dannenberg](https://arxiv.org/abs/2010.07518) with [the pinned annotation repository](https://github.com/Dsqvival/hierarchical-structure-analysis/tree/3a8d0d096e8dd2f62e38e48500bf0b230eeca585).
- [Choi and Fujioka](https://doi.org/10.1525/mp.2025.2347984) provide interpretive background only. No participant data from this paper enter the results.

## Rebuild aggregate evidence

Run the source script with `--download` once to retrieve missing public inputs. It checks the tables and MP3s against stored SHA-256 digests. The individual reports use a pinned commit and are checked by matching counts, trial numbers, conditions, responses and response sides. Respect repository rate limits. A partial download can resume. For an existing input directory omit `--download`.

~~~sh
B=bench/context
dest=replay/context
mkdir -p "$dest/in"
python "$B/sources.py" "$dest/in" --download
curl --fail --location https://codeload.github.com/Dsqvival/hierarchical-structure-analysis/zip/3a8d0d096e8dd2f62e38e48500bf0b230eeca585 -o "$dest/in/pop.zip"
python "$B/audience.py" "$dest/in" "$dest"
cmp "$B/results/choices.json" "$dest/choices.json"
python "$B/continuation.py" "$dest/in" "$dest/hearing.json"
python "$B/variants.py" "$dest/in" "$dest/variants.json"
python "$B/branches_eval.py" "$dest/in" "$dest/branches.json"
for name in audience choices hearing variants branches
do
  cmp "$B/results/$name.json" "$dest/$name.json"
done
~~~

See [the pinned POP909 archive hash](../longform/common.py). The POP909 scripts create interval counts from songs 001–600 and keep the two segmentations separate. Mirrored choices use a ridge penalty of 10 on root-mean-square scaled pair differences without an intercept. A candidate swap reverses the sign. Each song carries equal weight. The real-alternative test compares the next observed note only after finding the first two-option opening. Section labels supply boundaries without restricting the choice to a known family. Distant cases require all matching starts to be at least 16 bars away.

The [audio comparison](continuation.py) reads the checked aggregate choices shipped with the skill and confirms identical values from the individual reports. The shorter window is one seventh of active frames. This is an approximation to a bar. The shifted control reorders chunks 3 through 6 as 4, 3, 6, 5. It preserves the first two and last chunk. Overall agreement averages the proportion of audience choices matching the model at each prompt. The per-prompt bootstrap uses 5,000 draws with seed 10017. The sensitivity check independently resamples listeners and prompts within stimulus set with seed 120912. Songs, prompts, people and exposure conditions are distinct sampling units. Results may vary slightly across decoders or numerical libraries.

## Reopen the controlled audio

Follow [the full listening procedure](../../references/context.md) to generate a new study with matched source prints. For the supplied private page place `drill-context.html` in the current directory.

~~~sh
B=bench/context
python "$B/playback.py" drill-context.html "$B/results/print.json" replay/context/playback.json
cmp "$B/results/playback.json" replay/context/playback.json
~~~

The playback check reconstructs the page edits and verifies audio digests, common waveforms, true peaks and loudness. A different decoder can produce different float hashes. Compare equality across conditions in that decoder. The order controls AA and BA share the same second cue. BB and AB share the other. The first edited window ends at 206.92381 seconds. All comparisons hold the backing fixed. The example has two earlier cues. For other cue counts only the two constant cue histories and Short are generated.

## Read voluntary first encounters

~~~sh
python bench/context/responses.py bench/context/results/print.json replay/context/observed.json responses/*.json
~~~

The first digit identifies AA, BB, Short, AB and BA as 0 through 4. The second identifies A, B and Space as 0 through 2. `change_minus_repeat` compares 01 and 10 with 00 and 11. `change_gain_over_short` also controls for the gap in each history. `latest_minus_first_once_each` compares 31 and 40 with 30 and 41. The two fixed-cue contrasts hold the other cue constant and average over its two values. All signs and weights are in [responses.py](responses.py).

The program reports exclusion reasons, cell means, minimum counts, missing cells and exploratory intervals. It requires a complete first listen, zero recorded interruptions and an elapsed duration within two seconds. It cannot authenticate people or establish attention. There is no public collection service. Separate participants, blind assignment, consent, sample size planning, new songs and a locked analysis plan are still needed before generalizing.
