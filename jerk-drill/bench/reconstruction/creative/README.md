# Model-assisted arrangement and effects

Compare an identified instrumental line with a composed response using the same vocal performance. This case follows Gia Huy's published drill edition of *Thương Nhau Đến Thế*. The previous input is the original-derived kick/808 revision. The two new full prints run 201.551 seconds on the release timeline. [Public player](https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/creative/) · [Study results](study.md)

## Apply the method to another song

1. Pin the exact original, released drill edition and earlier reconstruction. Keep their separate clocks and record the mapping. Run independent beat trackers and compare the matched beats, downbeats and local tempo. Gross grid agreement makes a weak explanation for a mismatch that occurs entirely inside a well-aligned bar.
2. Choose a phrase where the arrangement diverges and a contrasting return. Run a line-and-chord transcriber on both editions with identical context. Measure pitch class, octave, note starts and which instrument carries the line. Report agreement only over frames on which both models or recordings yield estimates, along with total coverage. Cross-check the vocal occupancy with a trained separator and a second pitch model. A quietness estimate can include breath, consonants or separation bleed.
3. Write two playable intentions. One can restore the named release’s missing register and phrasing. In the other, take a short contour from the source performance, change its rhythm or ending, bring back a different timbre later, and write deliberate rests. Keep the score, interventions and rendered waves for each.
4. Generate a few isolated sounds and test their envelopes. This study uses D1D-Turbo for percussion, IRCAM RAVE for bowed and reed colours, and the released YuE2 VAE for a glass-to-bow effect. Compare latent interpolation with both decoded endpoints and an ordinary waveform crossfade. For a new score-conditioned performance, the optional YuE2 generator recipe accepts an instrumental ABC plan. Select the path suited to the intended edit. [Model review](models/research.md) · [YuE recipes](models/README.md) · [Sound origins and licenses](fx/README.md)
5. Keep a common edition and A/B gain. Compare the release-led print, creative print, previous print, backing edit by itself and the same FX placed on fixed subdivisions. A blind block asks about invention that suits the song, reference resemblance and clarity of the sung words. The identity trial measures response behaviour. Human consensus needs actual listeners with relevant musical experience. [Hickey on consensual assessment of music](https://journals.sagepub.com/doi/10.2307/3345709)

## Reproduce this case

The all-English packet contains matched scores and recipes, analysis outputs, the generated one-shots, fixed decision data and checksums. The base recording for exact replay is the unnormalized earlier float PCM file named `reshape.wav` in the previous study's current V-pop suite. `results/print.json` identifies it by SHA-256. The listening MP3 and FLAC were gain-matched for audition. Use the previous research workflow to print the numerical baseline again when the starting PCM is unavailable. The model weights and source recordings are available separately. [Previous workflow](../research/README.md) · [Analysis setup and full original provenance](analysis/README.md)

From this directory, assign the previous mix and the release paths in the shell. The following commands use the stored musical score. The renderer reads the previous mix, its own vocal estimate and the isolated assets. The published release is used during analysis and evaluation.

```sh
python render.py --previous "$previous_mix" --vocal "$previous_vocal" \
  --instruments instruments --score results/score.json --out prints
python evaluate.py --release "$release_mix" --previous "$previous_mix" \
  --prints prints --analysis analysis/results --score results/score.json --out numerical-results
```

For fresh estimates, follow the executed model recipes in the analysis and YuE folders. `meter.py` uses the official madmom tool and model revisions in `model-lock.json`. Install the pinned repository with its `madmom/models` submodule, NumPy, SciPy, mido, Cython, setuptools and a C compiler. The eight downbeat models run jointly with a 3/4 or 4/4 state model. The chord decoder has major/minor vocabulary. For reuse supply a new song's own transcriptions and write its own musical score. The cue list in `arrange.py` and the named motif are authored for this edition.

```sh
OPENBLAS_NUM_THREADS=1 python meter.py --release "$release_mix" --previous "$previous_mix" \
  --original "$full_original" --out analysis-run
python phrases.py --release "$release_mix" --previous "$previous_mix" \
  --analysis analysis-run --out transition-map.csv
python arrange.py --release "$release_mix" --previous "$previous_mix" \
  --release-vocal "$release_vocal" --previous-vocal "$previous_vocal" \
  --analysis analysis-run --passages models/passages --out new-score.json
```

Place both MDX gap JSON files from the analysis step alongside the meter outputs in `analysis-run`. The packet includes these files in `analysis/results`. The stored madmom music files are in `results`. The final score includes target-guided envelopes and a 36-note score on the target clock. All audio for those notes comes from the generated instruments.

`publish_audio.py` reuses the benchmark's common audition exporter. It verifies decoded loudness and true peak before writing the web manifest. `verify_prints.py` checks a fresh source-only replay, unchanged samples outside the written score, and the absence of added effect energy in the exposed sung run. [File and window checks](results/print-verification.json) · [Decoded levels](results/playback-levels.json)

Use `articulation.py` to print the three reed alternatives and `analysis/articulation.py` for the independent scouting and withheld comparison. The shortened, fundamental-reinforced variant and the first reed are both auditionable. `add_articulation.py` adds the selected alternative to the line, return and full-song comparisons at the existing audition levels. `export_session.py` creates four aligned FLAC stems for the authored Glass answer.
