# Effect generation, phrase writing and backing automation

Start with a finished 44.1 kHz session from the [producer workflow](producer.md), printed with `--full 1 --print-stems` or more. Keep the singer's clock and the selected edit. Use this path for transition design, instrumental replies, delayed syllables or a backing pass. A static song may need a new groove, bass line or chord change. Try removing a layer before adding one. Keep a take without this pass.

If the selected print already has a composition score, use [the layer workflow](layers.md) to revise that exact performance. The following commands act on the original session.

## Hear the question first

Choose a pickup that must remain intelligible, a bar where a reply could land and a later return. Listen through the next line. Describe the intended moment in plain words. A useful brief might ask for a quick metal rattle before the first downbeat, the last vowel answering the second hook and a silent pickup before the last hook. Keep at least one opening empty. Observe the actual beat and key at every entry. Do not assume all returns have the same chord or the same vocal lead-in.

Start with the bundled procedural bank. All commands run from the skill root. Change the WORK path to the project created by the producer workflow.

```sh
WORK="$PWD/session"
S="$WORK/mix"
B="$WORK/brief.json"
BANK="$PWD/assets/fx/stock"
python scripts/produce.py fx-scout --brief "$B" --session "$S" --out "$WORK/scout.json"
python scripts/produce.py fx-plan --brief "$B" --session "$S" --bank "$BANK" --version edit --seed 401 --out "$WORK/first.json"
python scripts/produce.py fx-revise --brief "$B" --session "$S" --bank "$BANK" --score "$WORK/first.json" --out "$WORK/revised.json"
```

The scout lists periodic 120 ms voice excerpts and candidate rests, with local harmony, beat length and clock warnings. Periodicity can belong to leakage or a pitch octave error. Check a donor in solo and in its original context. The planner scans 10 ms voice levels, checks for recent activity, ranks openings, favors phrase endings and schedules the backing rides separately. A `pull` thins the accompaniment and recovers before the marked arrival. A `throw` uses the actual end of a word with progressively darker repeats. A `reverse` builds a diffuse swell from the incoming vowel. A `rake` plays three displaced attacks. A `chime` excites an interval using a short sampled attack. An `air` opens a noise texture into the return. The `phrase` voice is written explicitly.

The revision pass can move a suppressed reverse, rake or air up to eight sixteenths earlier. It requires over 3 dB recovery and no more than 7 dB suppression after the move. A missing source or over 9 dB attenuation without a qualifying position bypasses the cue. These are engineering heuristics. Inspect the `changes` array, including bypasses. A deliberately submerged answer may be musically right. Keep the initial file.

## Choose material by ear

- **Synthesis.** Use the included modal and noise bank or vary the six seeds in [synthesis.json](../assets/fx/synthesis.json). Regenerate with `python scripts/produce.py fx-generate --spec assets/fx/synthesis.json --out "$WORK/synth"`.
- **Samples.** Put a spec beside cleared recordings. A minimal spec is `{"engine":"files","rights":"Original field recording","sounds":[{"id":"lock","role":"tick","file":"lock.wav"}]}`. Use the same generation command with that spec. Accepted roles are tick, ring and air. Use 0.12–12 second sources at 16–192 kHz. Supply each role used in an existing score when swapping banks. Model and recording rights still apply. Earlier [sound models](../bench/reconstruction/creative/fx/README.md) can feed this path after checking the cut.
- **Text to sound.** [foley.json](../assets/fx/foley.json) requests six short nonverbal textures. The optional [AudioLDM checkpoint](https://huggingface.co/cvssp/audioldm-s-full-v2/tree/feeb3d14203495a4b6ac0893cbdedb2159b4819c) is marked [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Use for noncommercial research. The stock drum kit has its own [terms](../assets/research-kit/LICENSE.md). A cleared synth bank cannot clear a recording, a performer or a drum kit.

The model is optional and runs in a separate Python environment. This pilot used Python 3.12, CPU Torch 2.8.0, NumPy 2.5.3, SciPy 1.18.1 and SoundFile 0.13.1. Diffusers marked AudioLDMPipeline deprecated. Keep the tested stack isolated. Generation runs offline after the explicit download. No checkpoint is bundled.

```sh
python -m venv "$WORK/ldm"
LDM="$WORK/ldm/bin/python"
"$LDM" -m pip install torch==2.8.0 --index-url https://download.pytorch.org/whl/cpu
"$LDM" -m pip install numpy scipy soundfile mido diffusers==0.34.0 transformers==4.53.3 accelerate==1.9.0 tokenizers==0.21.4 huggingface-hub==0.34.4 safetensors==0.6.2
"$LDM" scripts/produce.py fx-fetch --out "$WORK/model"
"$LDM" scripts/produce.py fx-generate --spec assets/fx/foley.json --model "$WORK/model" --out "$WORK/foley"
python scripts/produce.py fx-swap --score "$WORK/revised.json" --bank "$BANK" --replacement "$WORK/foley" --out "$WORK/foley-score.json"
```

Verify the model against [the file lock](../assets/fx/model-lock.json). Each bank preserves the raw signal, normalized 24-bit cut and prompt, seed, crop times and checksums. File headers and inference can vary across runs. Reuse the actual bank with its matching ledger for an exact print. A swap preserves positions and other controls and maps the sample by index within its role. When rendering a swapped score, pass the replacement path as `--bank`. Audition both in context. Listen for accidental voices, unrelated music, harsh attacks, clipping after pitch changes, or a cue with no audible purpose. Reject these even when the requested object name seems right.

## Write a response and vary its return

Copy the revised score. Insert an event in its events array with a unique ID. Replace the example times, F0, bar and pitches with values from the current song. Set any competing old cue to `"bypass": true`. Bar numbers are zero-based. Event times are absolute seconds. Each note is [beat offset, MIDI pitch, length in beats, linear accent]. Keep every note within the event. The level in dB is relative to a local scale derived from voiced frames. It is not a final fader reading.

```json
{
  "id":"first-reply","kind":"phrase","at":205.18,"seconds":0.42,
  "beat_s":0.36,"bar":141,"db":-9,"pan":-0.30,
  "source_s":199.25,"source_hz":391.2,
  "notes":[[0,76,0.39,1],[0.51,74,0.46,0.74]],
  "reason":"Answer the sung descent, then leave the next onset clear"
}
```

The renderer uses amplitudes and phases of up to twelve harmonics from a stable donor, with a new pitch contour, decay and stereo reply. It does not transcribe lyrics. The six [written answers](../bench/effects/write_answer.py) are specific to one vocal clock. Use melodic direction, rests and the local key to write another song's answer. Keep new sends brief. Review the residual tail against the next consonant. Adjust `guard_db` (0–24) and `old_send_db` (−18 to 0) when the blend calls for it. The central channel ducks more strongly than the sides.

## Change the groove's dynamics independently

Print the accepted score first. The optional shape command writes six editable values per bar in `shape.rows`. Use the same FX score while comparing the backing. Music and drums are broad gains. Low_mid adjusts only 180–420 Hz of the music bed. Top adjusts the drum content above 4.25 kHz. Kick and sub affect separate mono stems. All values are in dB. The default is a development candidate that opens high drums on returns and increases low-end weight. Check if this particular song already has enough weight. To isolate one lane set the other five control values to zero. To localize a change, also zero every row outside the passage.

```sh
CUE="$WORK/revised.json"
python scripts/produce.py fx-print --brief "$B" --session "$S" --bank "$BANK" --score "$CUE" --out "$WORK/fx" --print-stems
python scripts/produce.py fx-shape --brief "$B" --score "$CUE" --out "$WORK/performance.json"
python scripts/produce.py fx-print --brief "$B" --session "$S" --bank "$BANK" --score "$WORK/performance.json" --out "$WORK/shaped" --print-stems
python scripts/produce.py fx-audit --brief "$B" --session "$S" --bank "$BANK" --printed "$WORK/shaped" --out "$WORK/inspection.json"
python scripts/produce.py midi --brief "$B" --session "$S" --version edit --fx-score "$WORK/performance.json" --out "$WORK/arrangement.mid"
```

For a phrase-only comparison, use a score containing written phrases. Reprint to a fresh folder with `--mute phrase --keep-rides`. Repeat `--mute` for more families. Omitting keep-rides removes the associated reduction of the old vocal sends as well. Muting pull removes its backing ride. MIDI captures markers, notes and the tempo map. Use the WAV files for sound design.

Sum the float stems before the final mastering pass as `before-bus + ((returns + backing-delta) + performance-delta)`. Omit performance-delta when absent. To mix individual returns, replace returns with the sum of the active effect families. Apply `producer.sound.master` once and the mix gain in print.json. Never sum a family twice. The FLAC files are already mastered. A fresh comparison uses the exported levels, since a shared peak ceiling can force a lower target.

## Check against other versions after the print is frozen

Use one or more independently identified releases. Keep these files separate during original-only composition. A short version or a different vocal take can change whole-record results. Document edition and timeline differences.

```sh
python scripts/produce.py fx-compare --before "$WORK/fx/mix.flac" --candidate "$WORK/shaped/mix.flac" --reference release-a.flac --reference release-b.flac --out "$WORK/comparison.json"
```

A negative error change means a smaller absolute distance to the median of those editions on that measure. Read the minimum, maximum and both signed differences. Check which changes narrow the stereo picture or reduce bass movement. Do not sum the columns. Reject decisions based on a single marker. The [research and benchmark](../bench/effects/README.md) explain observed failures, MED controls and matched hidden-label tests. Prioritize the original musical question and try a different passage before promoting a revision. No listening score is inferred.
