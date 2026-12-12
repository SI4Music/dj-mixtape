# Shaping layers around an existing performance

Use this path when the rhythm and notes are worth keeping but the record feels flat, the second hook copies the first, each transition uses the same fill, or effects obscure the next word. Start from the actual composition print the listener heard. Keep all edits on its sample clock. The [case study](../bench/layers/README.md) contains instrument examples and measured counterexamples.

## Decide what should change

Listen from the previous line through the next downbeat and again across both hooks. Mark the nearest clear vowel, the first syllable that must stay in front, the backbeat, the bass entrance and any written answer. Ask what a new layer will do and when it should stop. A second pass can lose a part. Try changing the scale of a sound, its distance, its register or the player carrying the answer.

| Problem | First audition | Test that could rule it out |
| --- | --- | --- |
| Hooks differ only in level | Let the first kick recede for a few bars. Keep the later backbeat forward and give it a short gated room. | Compare the bass pulse and the kick entrance at equal loudness. Drop the edit if the first hook drags. |
| Vocal feels isolated | Use an artificial double for one stressed line. End it before the pluck. | Switch to mono. Shorten or remove it if the vowel thins, flams or loses the centre. |
| Drop feels pasted on | Feed a stable part of the incoming vowel to a reversed tail. Leave the downbeat dry. | Compare with a short reversed snare pickup and with silence. Keep only a gesture that sets up the downbeat. |
| The singer never gets a rest | Lower the backing in the presence band under active words, then write one filtered delay in a genuine opening. | Check the next consonant with the delay muted. A pluck or ad-lib may already fill the rest. |
| The bed has no internal movement | Freeze a short stable chord. Pulse it with the local beat. Fade before the next change. | Compare the chord and its bass at both ends. Remove unintended dissonance or cymbal wash. |
| The bass disappears on a small speaker | Try the filtered harmonic return on one line. Keep the original sub mono. | Check on a small speaker and full range. Reduce the return if the glide or kick loses definition. |

## Run the parallel pass

Use the same Python environment, original full stem session, brief and kit as [compose-print](composition.md). Replace the paths with the active project. The printed folder contains `composition.json`, `receipt.json` and `mix.flac`. If only a stereo master is available, document the listening diagnosis and use the [producer workflow](producer.md) to prepare a session before claiming isolated control.

```sh
B=session/brief.json
S=session/mix
P=session/composition
python scripts/produce.py layer-plan --brief "$B" --session "$S" --printed "$P" --out layers-draft.json
cp layers-draft.json layers-take1.json
# Edit layers-take1.json for this performance.
python scripts/produce.py layer-print --brief "$B" --session "$S" --printed "$P" --score layers-take1.json --controls --pack-stems --out take1
python bench/layers/verify.py take1/tracks.zip take1/mix.flac
```

Try `--protect-vocal` on `layer-plan` in a second draft when the room or echo obscures the line. This changes four return depths and preserves event placement. The [nine-song check](../bench/layers/README.md) quantifies the trade-off.

When the composition already contains an earlier effect pass, give `layer-print` the same `--fx-score`, `--bank` and `--previous` as `compose-print`. Use the same `--kit` for planning and printing if it was custom. Keep the earlier returns in mind. The automatic reservation checks composed pluck notes. Review existing vocal chops, strings, backing and earlier FX by hand. If the parent fails reconstruction, find its exact assets before judging the changes. Never substitute the original edit for the selected composition.

## Edit the score

The automatic pass is a sketch. Read `withheld`, then inspect the donor in the original phrase and solo. Remove an event to leave a rest. Keep the timing in seconds, start inclusive and end exclusive. Move both ends of a return to change its placement. Move `source_at` and `take` independently to change the donor. Keep `inputs` intact. Give every cue a short musical reason.

```json
{
  "bus": "echo", "source": "lead", "start": 152.468, "end": 152.998,
  "db": -6, "seed": 6028, "source_at": 152.245, "take": 0.204,
  "pan": 0.56, "why": "A short answer in the rest, clear of the pickup."
}
```

| Bus | Source and action |
| --- | --- |
| `motion` | Ride `kick`, `sub`, `drums`, `top`, `bed` or `sides`. `image` acts on side-heavy passages. `air` applies a high shelf to the bed and backs off under vocal activity. `body` rides 185–410 Hz on the bed. |
| `focus` | Dip 1.34–4.37 kHz on `bed` using a filtered vocal key. The dry singer stays fixed. |
| `double` | Two modulated read heads use `lead` during the event. This simulates doubling. Prefer a real second take when available. |
| `echo` | Use `lead`, a donor and `pan`. The first tap starts at the cue. Further taps alternate at three quarters of a local beat, with progressive filtering and saturation. |
| `bloom` | A reversed diffuse tail from a `lead` donor with early reflections. Place the end before the entrance. |
| `glass` | Hold the spectrum of a `bed` donor with changing phase, an octave component and beat modulation. |
| `room` | A short gated stereo field from the played snare and clap, excluding open hats. Set source to `snare`. |
| `brush` | A backwards scrape and offset pitched hits from a `snare` donor. |
| `grit` | Add filtered, oversampled parallel saturation to `sub`. The return stays mono. |

For the four sampled returns use 0.08–0.48 s of clean source. Their tails can run up to six seconds. Other returns follow the live section under the cue. The renderer bounds donor normalization, uses smooth fades and records weak inputs. `db` sets the requested edit or relative wet level before ducking. `duck_db` controls maximum reduction per return. `trim_db` scales the signed change for each bus. Very negative trims on correction buses reduce the correction. Use repeated `--mute room --mute brush` to omit entire buses in a fresh output folder. Ride changes retain the original kick-triggered bass envelope. Rewrite events with `compose-print` when that envelope must also change.

## Decide with four prints

1. Compare `before.flac` with `space.flac` at the same loudness. The latter includes `motion` and `focus`. Check whether the arrangement already solves the problem.
2. Compare `before.flac` with `returns.flac`. That print adds only the new effects to the previous performance. Use `wet.flac` for isolated diagnosis at a safe monitor level.
3. Compare `space.flac` with `mix.flac`. Check the weakest consonant, the next downbeat and the later return in stereo and mono. Remove the least useful layer and replay. Cross-check headphones and a small speaker when available.
4. Inspect `receipt.json` for silent donors, level and peak, parent residual, fold-down and timestamps with strong returns. Margin arrays are 10th, 50th and 90th percentiles on the full set of active lead frames and on the subset with active returns. Details are in the study. These checks guide listening. Keep listener status unrated without an actual response.
5. For a DAW, use `--pack-stems` to zip aligned float WAV files or `--print-stems` for an unpacked folder. Import at sample zero with unity faders and monitor gain reduced. `parent` contains the old pre-master. Add `motion` and `focus` as signed corrections, then the seven independent returns. Master once. Deliver the level-matched mix, an audition around a decision, the score and the remaining uncertainties.
