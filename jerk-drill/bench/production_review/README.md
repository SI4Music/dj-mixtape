# Production review for a weak remix

[Listen to the five full prints and the automatic hook](https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/production/) · [Findings, measurements and research](study.md)

## Reusable workflow

Start with the exact version the listener rejected. Name one problem in musical time. A late bass emphasis under a syllable, a repeated snare doubling the kick and a missing answer after a line call for different edits. Keep the rejected print.

1. **Check the input to the arranger.** Preserve the direct drum estimate. Inspect the drum lane alongside the mix and bass at two repetitions. Listen for a high clap with little body, a kick with broadband attack, bleed and incorrectly collapsed rolls. Write down where your confidence changes. If a role is unclear, compare two interpretations in context. Inspect the phrase before deciding how many sounds to add.
2. **Verify the clock.** Mark the first downbeat and two distant returns. Compare the singer against the grid. Use the same meter, tempo, origin, source edit and level settings for a rhythm control. On the worked case the residual suggested a bar offset of 0.816 s even at 110 BPM. The direct drum proposal and a second tracker both supported zero. A BPM value alone leaves the bar placement unresolved.
3. **Write a playable part.** Mark the duration of each bass note and its relationship to the kick. Check whether the peak lands after the kick when the bassist changes root. Compare a short reply with a held note. Test the rest before the next consonant. Retain only pitched layers whose musical role you can describe and hear. A missing instrumental hook deserves its own score and solo print.
4. **Make a real A/B.** Hold lead, backing, kit family and bus settings constant. Print a different rhythm and a simple same-tempo control. Use two full phrases including a return. Run the check below on the pre-master stems. Each comparison needs one musical reason. Reject a purported rhythm option if there is no rhythm difference in that passage.
5. **Separate three decisions.** A technical check covers time, file integrity, peak, loudness and replay. A reconstruction test covers proximity to one particular recording. A blinded listener judges feel, lyric clarity and preference. Record uncertainty and a time code. A click, a missing syllable or a poor-sounding answer still warrants another pass when a metric improves.

Run this from the skill root on aligned dry or pre-master WAVs. It exits with status 2 if the lead prints differ, or if both rhythm stems are identical up to gain within the numerical tolerance. The −60 dB residual floor catches duplicates and gain changes. A phase shift or slight noise can pass it, so inspect the notes too.

```bash
python scripts/verify_arrangements.py --drums A/drums.wav B/drums.wav --bass A/bass.wav B/bass.wav --lead A/lead.wav B/lead.wav --start 17 --end 35 --out hook-check.json
```

## Reproduce the worked study

The reusable detector lives in `../reconstruction/drum_roles.py`. Inference uses the included JSON parameters with NumPy and SciPy. Use the existing reconstruction environment with SoundFile, soxr and praat-parselmouth. Training also needs mido and scikit-learn. Rendering uses 44.1 kHz audio, FFmpeg and Rubber Band with the R3 engine. Model runs used separate Python environments for Torch and TorchAudio 2.8 CPU and for ONNX Runtime 1.23.2. Export paths are explicit. No master recordings or model checkpoints are included in the skill.

Run these commands from this directory. Provide the original, the archived drill target MP3 and the earlier two lossless prints. The analytical reference is the level-matched release in the bench. The original edition digest in the archived source map predates that MP3 transcode. The [separation receipts](results/release-separation.json) identify the actual analytical input. Source and release stay distinct.

```bash
export OPENBLAS_NUM_THREADS=1
python ../reconstruction/research/groove_corpus.py --out "$GMD"
python audit.py --corpus "$GMD" --scores "$ARCHIVED_SCORES" --previous "$RESHAPE" --glass "$GLASS" --out "$WORK/results"
"$ORT_PYTHON" kit_bank.py --weights "$D1D" --out "$WORK/kits"
python calibrate.py --corpus "$GMD" --kits "$WORK/kits" --model "$WORK/drum_roles.json" --out "$WORK/results"
"$TORCH_PYTHON" separate.py --weights "$DEMUCS" --out "$WORK" --track original "$ORIGINAL" --track release "$TARGET" --track glass "$GLASS"
"$ORT_PYTHON" ../reconstruction/creative/analysis/mdx_vocals.py --model "$UVR" --input "$ORIGINAL" --output "$WORK/original-vocals.wav"
python source_edit.py --score source-map.json --vocal "$WORK/original-vocals.wav" --music "$WORK/original/other.wav" --out "$WORK/source"
python transfer.py --source "$WORK/source" --kits "$WORK/kits" --out "$WORK/overlay.wav"
"$TORCH_PYTHON" separate.py --weights "$DEMUCS" --out "$WORK" --track stress "$WORK/overlay.wav"
python transfer.py --drums "$WORK/stress/drums.wav" --kits "$WORK/kits" --out "$WORK/results"
python chart.py --out "$WORK/score.json"
python print_mix.py --score "$WORK/score.json" --source "$WORK/source" --kits "$WORK/kits" --out "$WORK/prints"
python verify.py --prints "$WORK/prints" --out "$WORK/results/verification.json"
"$TORCH_PYTHON" separate.py --weights "$DEMUCS" --out "$WORK" --track skip "$WORK/prints/skip.wav"
python measure.py --release "$TARGET" --glass "$GLASS" --prints "$WORK/prints" --out "$WORK/results" --separated "$WORK"
python test_revision.py
```

For the automatic ablation, use the [prepared folder structure](../reconstruction/README.md), using the same TorchAudio estimates as above in both separated folders. Decode the archived target MP3 to float WAV for `target/source.wav`. Put the reviewed 110 BPM clock and zero downbeat in `target/grid.json`. Only the diagnostic workflow gets the target. The worked print consumes a numeric source map, the original-derived voice and music, fresh kit material and an editable score.

```bash
python automatic.py --case "$CASE" --out "$WORK/results"
python harmony_control.py --case "$CASE" --out "$WORK/results"
python export_listening.py --release "$TARGET" --glass "$GLASS" --prints "$WORK/prints" --out "$ROOM" --results "$WORK/results"
python add_automatic.py --release "$TARGET" --glass "$GLASS" --prints "$WORK/prints" --case "$CASE" --out "$ROOM" --results "$WORK/results"
```

The calibrated detector was trained on the [Groove MIDI Dataset](https://magenta.withgoogle.com/datasets/groove) and generated electronic hits. The study uses [sixf0ur’s D1D-Turbo](https://huggingface.co/sixf0ur/D1D-Turbo/tree/71192682bafdaaa249c76a622f1729abef2a7eea) with seeds 37100–37171 for noncommercial research under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/). The training code checks the checkpoint digest. For commercial use, check every source licence and substitute appropriately cleared drum sources and parameters. See the [official HDemucs checkpoint](https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt) and [UVR model and setup notes](../reconstruction/creative/analysis/README.md). The original and published drill recordings retain their respective rights.

The case score is song-specific. It is a worked reference for phrase decisions. The generic renderer does not infer this arrangement by itself. The first-pass directory preserves the earlier chart and adverse findings. The final script includes further performance changes. Use the final chart for exact rerenders.

To package an existing listening room, run `python package.py --room "$ROOM" --downloads "$DOWNLOADS"` after verifying the meters. The room uses the existing parent-level `listen.css` and `recordings.js`. The skill archive contains the renderer, model parameters, chart, tests, English guides and results.
