# Reproduce the listening experiments

Run from the English skill root using Python 3.12, NumPy, SciPy, SoundFile, Mido and FFmpeg. The bundled indicators are enough to refit both pair models with the published labels. No network is needed for routine checks. Use a new work directory.

~~~sh
T=bench/taste
mkdir -p replay
python "$T/test_taste.py"
python "$T/verify.py"
python bench/listener/verify.py
python bench/arc/verify.py
~~~

The fast checker reaggregates the Arena decisions, menu summaries, song diagnostics and intervention counts. Model fitting and direct audio checks are separate. Never approach these cross-study comparisons as a controlled trial of new drill music.

## Refit and replay

The [pinned sources](sources.json) give versions and audio shard hashes. Obtain the exact [MusicPrefs ratings](https://huggingface.co/datasets/i-need-sleep/musicprefs/blob/84b577959a31b2488dcf179c2f49d19ad41a32e5/human_preference.csv), [MED archive](https://raw.githubusercontent.com/rd-conx/med-web/7fe67aea18128d0b9beac79bb017ab1f0125192a/data.json) and [Same-Brief forms](https://huggingface.co/datasets/henry-raomusic/same-brief-text-to-music-eval/blob/c652c5b43ad13305ca4a4e293e2050a948c79a26/data/scores_raw.csv). They are checked by SHA-256. Run in order. Compare the resulting tables with [saved values](results/musicprefs.json). Use tolerance for floating point differences between libraries.

~~~sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python "$T/learn.py" "$T/features/prefs" human_preference.csv replay
cp "$T/results/arena.csv" replay/
python "$T/arena_eval.py" replay
python "$T/choice.py" med data.json "$T/features/med.json" replay
python "$T/choice.py" brief scores_raw.csv "$T/features/brief" replay
python "$T/personal.py" data.json "$T/features/med.json" replay/personal.json
~~~

**MusicPrefs.** Use mono 12 kHz, a five-second center crop, 100 ms Hann frames at 12.5 ms steps and the [documented features](../../scripts/producer/musicality.py). The design matrix consists of left minus right values. Each feature is scaled by its training RMS without centering. The three logits are half the signed linear margin, a fitted tie intercept and negative half the margin. Fit the mean negative log likelihood plus 0.05 times the squared coefficient norm. Fit musicality and fidelity separately. Use a zero side intercept. For the binary MED fit remove the tie outcome.

Assign prompts by the integer SHA-256 of the exact prompt modulo five. Cross this with worker ID, then additionally with the unordered pair of systems for the strict protocol. Exclude records with either held-out system, the same worker or the same prompt bucket from a strict training fold. All 832 occupied strict cells have 752–991 training pairs. One complete refit on all 2,515 pairs supplies the diagnostic model. Predictions in [oof.csv](results/oof.csv) come only from held-out fits. The older shard comparison uses saved features from the earlier experiment.

**Uncertainty.** Give each decisive comparison one unit for MusicPrefs and Arena. Split tied predictions equally. For menus, average equally within rater and work first. Use 4,000 fixed-seed resamples of prompt, pseudonym or artist blocks with all corresponding observations retained. Paired effects use the same block resamples. A secondary MusicPrefs interval resamples nine workers. Intervals omit re-fitting variation, dependence crossing blocks and multiple comparison adjustments. The participants and genres are convenience samples.

**Music Arena.** Use the twelve releases from July–August 2025 through July 2026. Filter both durations and reported listening times as described in the report. Keep entries present in the pinned public file tree. Sort by SHA-256 of the string `taste01:` followed by the battle UUID. Keep the first occurrence per trimmed casefolded prompt. Match whole words using [the exact expression](snapshots.py). Take all matching entries and the first 167 nonmatches per instrumental flag. Keep ties and both-bad rows. Score the 0–5, 2.5–7.5 and 5–10 second intervals and average signed margins. The file hashes in the table cover up to the first 411,000 bytes used for sequential decoding. The selection is stratified and does not model live traffic.

**Menus.** MED follows the [published cleaning procedure](../multimix/research.md). Within each artist and listener-code fold, hold out all songs by that artist and all listeners with the same fold. Use the earlier nine center-window estimates with the mean of new five-second features at 20%, 50% and 80%. No test rating is used to set scale or choose a take. The earlier rule uses only its two learned components. Winner quality uses actual ratings, top-set membership and the chosen mix's fraction of wins over other options. The secondary shortlist experiment was added after inspecting single-choice outcomes. For Same-Brief take three 30-second windows at these same relative centers, moving each inside the file. Average the neural outputs and independently calculate short features at the intended centers. Assess each rater within a brief. Keep the instrumental and vocal tests visible separately. Removing the lowest human mean is diagnostic only.

**Personal transfer.** Match the exact participant ID in a support work by a different artist. Pseudorandomly select a work and control rater with at least four common decisive pairs. Exclude control codes corresponding to the same underlying rater. Sort common source pairs by a deterministic hash. For each target pair, add 0.1 times the mean signed cosine similarity to source pairs, after RMS scaling on the support menu. Use the same pairs for the matched control. This retrospective pilot tests a particular adaptation rule. It assumes no access to the target listener's answers on the target song.

## Recompute indicators from audio

Use DuckDB for Parquet inputs. For neural features install the [optional models](../../references/listener.md). The MED directory should hold the [205 pinned MP3s](../multimix/README.md). For MusicPrefs replace the shard indices for files 0 through 11. The Arena option reads a local checkout of the pinned snapshot and the frozen manifest. Decode the Same-Brief audio directory to stereo 44.1 kHz FLAC using its sample IDs for the structural check.

~~~sh
mkdir -p replay/prefs replay/brief replay/stereo
python "$T/extract.py" train-00000-of-00012.parquet replay/prefs/shard0.csv
python "$T/outside.py" med med replay/med.json
python "$T/outside.py" brief samples.parquet replay/brief "$MODELS"
python "$T/snapshots.py" arena music-arena-dataset replay/arena
for f in same-brief/audio/S*.*; do
  name=$(basename "$f")
  ffmpeg -nostdin -v error -i "$f" -ar 44100 -ac 2 -sample_fmt s16 "replay/stereo/${name%.*}.flac"
done
python "$T/snapshots.py" structure replay/stereo replay/brief replay/structure.json
~~~

For drill sessions see [the operating guide](../../references/taste.md). For a local rewrite the original three centers are already shifted. Use their common center once. The comparison uses each named time plus offsets of −1.5, 0 and +1.5 s. Withhold the extra aggregate for any silent or identical comparison, a near-copy or a coherent filter. The filter test needs median magnitude-squared coherence of at least 0.98 and at least 8 dB between the fifth and 95th percentiles of spectral change. The complete stereo scan looks for spans at least two seconds long, more than two seconds from either end, at least 30 dB below the 85th percentile of 100 ms block power. Thresholds are engineering choices. [probes.py](probes.py) supplies the development and stress interventions. Each archived case stores the print digest, centers, raw views, flags and judgments. The original private performance files are required for audio regeneration.

To repeat the single-kick experiment on the corresponding local session, use the original Flow print, the printed Suspension, zero-based bar 168, the default kit and the exact backing and effects files. Use other bar numbers only for a matching score with an eligible, unoccupied downbeat.

~~~sh
python "$T/single.py" "$BRIEF" "$SESSION" "$FLOW" "$SUSPENSION" 168 \
  "$MODELS" replay/one "$FX_SCORE" "$BANK" "$PREVIOUS"
~~~

## Source credit

[MusicPrefs](https://arxiv.org/abs/2503.16669) by Huang and colleagues supplied derived instrumental features. The public [Music Arena data](https://huggingface.co/datasets/music-arena/music-arena-dataset) by Kim and colleagues and [Same-Brief v1.0](https://doi.org/10.5281/zenodo.24384754) by Henry Smith are under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Modifications include excerpt analysis, derived attributes, aggregated comparisons, and anonymized Arena grouping codes. The latter table retains the public decision category and battle ID, with no prompts, lyrics, written feedback or original pseudonyms. MED comes from the [recovered archive](https://rd-conx.github.io/med-web/). The skill archive contains no added source recordings or external neural checkpoints. Observe the original model, sound and song rights. This is a noncommercial research workflow.
