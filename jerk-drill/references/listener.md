# Listen to several finished ideas

Use this procedure for automatic selection between alternative arrangements of one singer. Compare whole performances before revising a specific phrase. The [research notes](../bench/listener/README.md) explain how much trust to put in the results.

Read the [aesthetic review](taste.md) alongside every comparison. The extra pass checks whole-song pauses, opposing short-window estimates and sensitivity to a shifted excerpt. The original print decision remains available separately.

## Make a musical choice testable

Decide on one audible question before rendering. For instance, keep the bass under a quiet line in Flow, delay it in Kinetic and reintroduce the groove in Build. State which lyric, pickup or return should benefit. Use the same original song, recorded lead, edit, pitch map, kit and FX plan. Preserve the most recently heard take. Run [the composition and performance commands](expression.md) through the three `direct` calls. Use the same `--bass-anchor` on every variant if bass support should stay constant. Make genuinely different arrangements. Seed changes alone give a poor test of ideas.

Choose a priority in advance. Use `balanced` for an open comparison, `vocal` when lyric exposure matters most or `movement` for a more pronounced rhythmic preference. Each run shows how the other two choices would change the decision. Changing the priority after examining a winner makes the result exploratory.

## Install the optional listener

Run from the skill root with Python 3.12 and FFmpeg. The other production commands still work without model packages. These are the CPU versions used for the study. The network step retrieves public model files, approximately 1.4 GiB, into a separate folder. Verify the applicable terms first. The listener works locally after setup.

~~~sh
python -m pip install numpy scipy soundfile mido einops
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchaudio==2.8.0
python -m pip install audiobox-aesthetics==0.0.4 transformers==4.53.3 safetensors==0.6.2
MODELS="$HOME/.cache/drill-listener"
python bench/listener/fetch.py "$MODELS"
python bench/listener/fetch.py "$MODELS" --check
~~~

The [manifest](../bench/listener/weights.json) pins all ten files by SHA-256. A mirror or manual installation must reproduce these bytes. Leave this stage unscored when a model or its license is unavailable. Never replace a missing estimate with a made-up preference.

## Render, compare and try a revision

The example assumes a session without a separate effects pass. For effects sessions add the original `--fx-score`, `--bank` and `--previous` to each print and to `listen --revise`. Use a fresh output directory and the same kit each time.

~~~sh
W=/path/to/session
B="$W/brief.json"
S="$W/mix"
P=scripts/produce.py
for name in kinetic build flow
do
  python "$P" compose-print --brief "$B" --session "$S" \
    --score "$W/$name/played.json" --out "$W/$name-listen"
done
python "$P" listen --brief "$B" --session "$S" --models "$MODELS" \
  --take Flow "$W/flow-listen" --take Build "$W/build-listen" \
  --take Kinetic "$W/kinetic-listen" --retain Flow --aim balanced \
  --revise --threads 2 --out "$W/listening"
~~~

The command verifies receipts against the audio, chart, source and kit. It collapses byte-identical files, evaluates anonymous hashes and then restores names. It decodes the entire stereo master for the signal checks. The neural models hear three aligned excerpts per take. Global overlap prevents a decisive song choice. A song shorter than 30 seconds or without a measurable lead needs another method.

1. Read `summary.json` and `first/review.md`. A switch requires a clear win against every eligible rival. Retain means the incumbent won. Hold preserves the incumbent because evidence was insufficient. Identical means there was just one distinct audio file.
2. Find the strongest and weakest excerpt for the proposed change. Inspect `first/decision.json` for opposing estimates, which changes survive dropping a passage, and how a different priority changes the decision. The timestamps in the notes mark 30-second excerpt starts. The short Audiobox estimate covers the center ten seconds. A prompt to check words or phrasing is a hypothesis. Check key consonants and shared effects in the actual audio.
3. If `--revise` finds a suitable repetitive eight-bar passage, it writes two alternatives in `drafts/`. Push changes drum placement and then varies density according to the lead. Withdraw leaves air, reduces the accompaniment and builds to a cut. Both replace rhythm and bass events, preserve melodic notes and leave all outside events intact. Explicit sub statements and existing cuts are protected. Mastering and release tails can still affect the surrounding waveform. Keep these printed charts for MIDI or further editing.
4. Read `second/review.md` when available. It compares the untouched passage and both rewrites at the same position and at two shifted boundaries. These are three views of one phrase. Avoid repeatedly searching for a way to please a model. When neither edit works, keep the original and revisit the underlying writing question.
5. Deliver `mix.flac`, `composition.json` and `receipt.json` from the output root. Retain the source candidate directories for further stem exports. Include the strongest objection and a matched listening example. Keep `listener_votes` at zero in model reports. Use the separate [blind comparison](producer.md) for actual human responses.

## When a local edit is too narrow

For three related entrances across a full performance, use [the return experiment](returns.md). The `evolve` command takes the existing listening folder as its parent and compares new edits at their actual entrances.

## Rights and limits

[Meta Audiobox Aesthetics](https://huggingface.co/facebook/audiobox-aesthetics) is marked CC BY 4.0. [LAION Music Whisper](https://huggingface.co/laion/music-whisper) is marked Apache 2.0. [LAION Music Aesthetics](https://huggingface.co/laion/music-aesthetics) is marked CC BY-NC-SA 4.0. This setup is for noncommercial research. The package excludes neural weights, reference songs and private listener reports. The [public research supplement](../bench/taste/reproduce.md) includes fitted linear coefficients and derived public Music Arena decisions. Honor the [research kit terms](../assets/research-kit/LICENSE.md) and the separate rights to the input recordings.

The listener can rank ideas involving form, melody or harmony if they are already rendered. Its own automatic rewrites currently target repetitive rhythm and bass. It cannot establish whether a Vietnamese lyric feels sincere, a particular hook will last, or the arrangement meets professional release standards.
