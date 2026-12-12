# Jerk Drill

A Codex skill for arranging recorded songs in jerk drill style. It covers vocal phrasing, drum and 808 programming, motif development, mix automation, sound design and level-matched listening tests.

## Install

Copy the `jerk-drill/` directory from this checkout into `$CODEX_HOME/skills/jerk-drill` or `~/.codex/skills/jerk-drill` and start a new Codex session. The entry point is [SKILL.md](SKILL.md).

For the core audio workflow, use Python 3.11 or newer and FFmpeg on your PATH. Run these commands from the directory containing this README in a virtual environment.

```sh
python -m pip install numpy scipy soundfile mido
python scripts/produce.py --help
python bench/validate.py
python bench/layers/test_layers.py
```

## Make a mix

1. [Prepare a session](references/producer.md) from aligned stems or a recording you can use. The guide lists the additional models required for source separation and beat tracking.
2. [Compose a performance](references/composition.md) around the singer and develop the [motif across returns](references/memory.md).
3. [Plan and print layers](references/layers.md) on the selected composition. Compare the original performance, backing edits, effects and combined mix at matched levels.
4. [Test the full lead-in](references/context.md) and check whether the last variation still works in context.

## Drill Bench

The [benchmark](bench/README.md) includes a locked catalogue of 131 song pairs, evaluation scripts and results from smaller experiments. The [layer study](bench/layers/README.md) describes the comparison of 23 release versions across 10 songs and the separate nine-song ducking experiment. See the [reproduction guide](bench/layers/reproduce.md) for required inputs and verification steps.

This skill includes research assets, scores and measurements. Source recordings, full song renders, model weights and DAW sessions are kept separately. The [bundled research drum kit](assets/research-kit/LICENSE.md) is for noncommercial use. Supply a cleared kit for commercial work and check the rights for each recording and model.
