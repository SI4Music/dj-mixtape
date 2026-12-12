# Reproduce the return study

Start at the root of the English skill in a clean Python 3.12 environment with NumPy, SciPy, SoundFile and Mido. Use FFmpeg and the [optional model setup](../../references/listener.md) for fresh audio generation and listening. The included reports and control tests work offline. Run the following before making a new selection.

~~~sh
L=bench/arc
python "$L/test_arc.py"
python "$L/verify.py"
~~~

The [table](results/decisions.csv) identifies current versions from the [previous comparison](../listener/results/decisions.csv). D is Kinetic, F is Build and G is Flow. A provisional leader can lose on stability. The table includes an explicit ineligible work. Silence in the results is never counted as a listener decision.

## Public data

Use the [DEAM resource](https://cvml.unige.ch/databases/DEAM/), including the original files named `DEAM_audio.zip`, `DEAM_Annotations.zip` and `metadata.zip`. Use the [Harmonix annotation ZIP](https://codeload.github.com/urinieto/harmonixset/zip/64abeb509429e73d74559fb98e621dac866efea1) and the [Groove MIDI ZIP](https://storage.googleapis.com/magentadata/datasets/groove/groove-v1.0.0-midionly.zip) without unpacking. Save outputs to a new working folder. The DEAM script verifies source digests and builds a local feature cache. Harmonix and Groove archive hashes are recorded in [the summary](results/form.json).

~~~sh
mkdir -p replay
python "$L/deam.py" /path/to/deam replay/cache replay
python "$L/form.py" /path/to/harmonix.zip /path/to/groove.zip replay/form.json
~~~

The analysis standardizes features after clipping each descriptor at its own 2nd and 98th within-song percentiles. Spectral frames use 2,048 samples at 16 kHz with a 1,000-sample hop. Short and broad Gaussian smoothing have standard deviations of 1.5 and 6 seconds. Regression uses both smooths and their difference, ridge coefficient 0.12 against mean track loss. Targets are standardized per song for descriptive within-song association. The [song table](results/deam.csv) uses artist group hashes. Intervals resample artists with replacement 5,000 times, averaging songs within the sampled set. Sparse and shifted predictions use the same held-out model.

The Groove analysis accepts 4/4 beat performances with nine or more complete bars, quantizes selected drum lanes to the nearest sixteenth and requires at least twelve preceding hits and three target hits. Scores average over 48 binary cells with a Beta(0.5, 0.5) prior. The exact repeat is a predictability control. The player study supplies no preference labels.

## Local compositions

Use [the return workflow](../../references/returns.md) for each parent. Replaying scores requires the authorized original stems, kit, session and prior effects plan. Keep the optional controls in a separate output folder. The first four development works were Thành Đô, Chúc Phúc Cho Em, Vết Thương and Viva La Vida. The other five eligible songs were reserved for the revised kick detector. This split only applies to that detector.

~~~sh
python "$L/probes.py" "$W/brief.json" "$W/mix" "$W/listening" replay/probes.json
python "$L/counterfactual.py" "$W/brief.json" "$W/mix" "$W/returns/lift" "$MODELS" replay/answer
~~~

The [answer result](results/reply.json) uses the last extended phrase in Thành Đô. In the song evidence the names replace hashes after evaluation for readability. The source audio hashes remain. The deployed listener uses [the original policy](../../scripts/producer/verdict.py). The additional directional checks were introduced during development. They never convert a hold into a preference or an automatic switch. Absolute estimates can vary with library versions.

## Attribution

The arousal coefficients are derived from DEAM 2015 by Mohammad Soleymani, Anna Aljanaki and Yi-Hsuan Yang. Credit [Developing a benchmark for emotional analysis of music](https://doi.org/10.1371/journal.pone.0173392). The [manual](https://cvml.unige.ch/databases/DEAM/manual.pdf) specifies Creative Commons BY-NC. Use this model and its derived results for noncommercial research with attribution. The features here are newly computed. The source audio and human annotation files remain outside this package.

Harmonix Set annotations are credited to Nieto et al. under [the repository terms](https://github.com/urinieto/harmonixset). Groove MIDI Dataset v1.0.0 is by Google LLC, CC BY 4.0, credited to [Gillick et al.](https://arxiv.org/abs/1905.06118). The aggregate control results use newly computed statistics. Respect the separate [listener model](../../references/listener.md) and [research kit](../../assets/research-kit/LICENSE.md) terms. No commercial clearance for the supplied recordings is implied.
