# What the source performance leaves open

On *Thương Nhau Đến Thế*, the conventional beat grid already agrees closely across the original, the released drill edition and the older reconstruction. The eight-beat median is 81.91 BPM in the original and 110.09 in both drill mixes. Across the release and reconstruction, Beat This! matched all 362 release beats and all 91 release downbeats within 70 ms. It found three additional beats and one additional downbeat in the reconstruction. This makes the space between beats a more informative place to design an answer to the singer. [Timeline comparisons](results/comparison.json)

## What each model contributes

**Musical time.** Foscarin, Schlüter and Widmer trained a convolutional and transformer beat tracker with a shift-tolerant loss and light postprocessing. We ran the authors' 8.1 MiB `small0` weights at full CPU precision. The minimally processed beat and downbeat stream supplies a second opinion on the madmom grid. On both drill editions every event from one tracker matched the other at 70 ms. This agreement helps locate a sixteenth-note fill relative to the bar. A drummer can still articulate a note early or late inside that tolerance. [ISMIR paper](https://arxiv.org/abs/2407.21658) · [Authors' models and inference code](https://github.com/CPJKU/beat_this)

**Vocal space.** The MDX literature describes time-frequency demixing for sources such as vocals. Here we ran UVR's released, fine-tuned primary vocal estimator on the stereo masters. Its exact weights have a separate release and parameter table from the original KUIELab competition system. The adapter reconstructs overlapping stereo waveform chunks with a common gain across channels, preserving sample alignment. A residual computed as mixture minus the vocal estimate supports relative-level checks. Vocal bleed, doubles and shared reverb can affect both estimates. [MDX paper](https://arxiv.org/abs/2111.12203) · [UVR project](https://github.com/Anjok07/ultimatevocalremovergui) · [UVR weights](https://github.com/TRvlvr/model_repo/releases/tag/all_public_uvr_models) · [Parameter table](https://github.com/TRvlvr/application_data/blob/3826b05b570dbd4fbedbc807758803b35348ba1b/mdx_model_data/model_data_new.json)

**A motif that belongs to the song.** Bittner and colleagues developed Basic Pitch for instrument-agnostic, potentially polyphonic note inference. We ran Spotify's published ICASSP checkpoint on the separated voice and recorded the two most salient MIDI notes in 100 ms intervals. The active part of the older mix holds C4 from about 69.35 to 71.25 seconds. Near 115 seconds the strongest notes descend through D4, C4, B-flat3 and G3. The meter can assign a high note salience to an instrument leaking through a quiet vocal estimate. Consult the separate activity track before borrowing a motif. These notes are approximate musical cues. [ICASSP paper](https://research.atspotify.com/publications/a-lightweight-instrument-agnostic-model-for-polyphonic-note-transcription-and-multipitch-estimation) · [Spotify implementation](https://github.com/spotify/basic-pitch) · [Twelve controlled notes](results/pitch-control.json)

**Other models reviewed.** All-In-One predicts beats, downbeats, structural boundaries and functional section labels from demixed audio. Its section hypotheses could help compare where two releases place a bridge or chorus. Our score uses the existing timeline and two measured vocal-activity estimates for the 71–109 s break. A model's named functional section would need a musician's annotation on this edition before scoring section-label accuracy. MERT uses acoustic and musical teachers to learn transferable representations. A trained and evaluated head could retrieve similar textures from a library. Whole-song embedding distance alone gives a producer little guidance on the onset, decay or pan of a particular reply. We reviewed both models for these uses. The measured results here come from Beat This!, UVR and Basic Pitch. [All-In-One model](https://github.com/mir-aidj/all-in-one) · [MERT paper](https://proceedings.iclr.cc/paper_files/paper/2024/hash/33dffa2e3d2ab74a783d1a8c292f66d9-Abstract-Conference.html)

## Source time, release time and listening decisions

The complete original recording is 333.54 seconds after audio decoding. Both drill mixes are 201.55 seconds. We used the existing three-span edit map to locate corresponding material in the original. The estimated source starts are 35.1, 36.6 and 203.2 seconds. The second span returns to an earlier part of the performance. The map interpolates the original offset anchors within each span. Excluding 0.4 seconds around each cut, all 358 eligible release beats and all 90 downbeats have a corresponding original event within 70 ms. Additional mapped source events reduce the F1 to 0.990 and 0.989 respectively. The model, the earlier reconstruction and the alignment all have access to this song. These are single-song comparisons.

We also ran both vocal models on the complete original, separately from the reconstruction. On the three matched spans, the original and release vocal-level curves correlated at 0.681. Their most salient semitone agreed in 87.8% of 1,141 admitted samples out of 1,992 time points. Under the same conditions the previous mix and release correlated at 0.948, with pitch agreement in 97.9% of 1,115 admitted samples. Eligibility requires active estimated singing in both tracks and pitch salience of at least 0.4. A C4 sung around 61.95–63.03 seconds of the original appears at 109.45–110.25 in the release. All eleven strong 100 ms original note estimates and all nine release estimates at those two intervals were C4. The name of a sung note identifies a starting point for an instrumental answer, but says little about its attack, timbre or placement. [Original pitch on native time](results/original-pitch.csv) · [Mapped comparisons](results/comparison.json)

For a possible reply to a sung note, average estimated vocal and residual power in 220–5,500 Hz with 50 ms windows and a 25 ms step. Compare vocal level with its own recording's 90th percentile and with the contemporaneous residual. A candidate gap must be at least 15 dB below the vocal anchor and 8 dB below the residual for 250 ms. Leave 50 ms at either edge before placing an audible answer. The estimated lower-vocal spaces in the older mix include 116.185–116.435, 117.509–117.759 and 124.831–125.431 seconds. The same separator placed equivalent release gaps at 116.060–116.485 and 117.459–117.784 seconds. The later gap begins at 125.031 seconds in the release and 124.781 in the reconstruction. A reply intended for both versions can start around 125.08. The 71.355–109.138 reconstruction interval and 71.655–109.113 release interval have much lower estimated vocal levels over multiple bars. Changes of density inside that passage are an arrangement decision. Quiet estimates can contain breaths, trailing notes or intelligible words. Use a level-matched human comparison before claiming clearer diction.

For reconstruction, a release estimate may guide timing or comparison. For a new recording, take trainable fragments or delay sends from the source side. Audition the effect alone, in mono and with the held syllable. Compare a deliberately empty phrase against a filled phrase on the same bar.

## Can a second model hear the missing high line?

Basic Pitch estimated simultaneous notes directly from the released and printed stereo mixes, with both channels equally summed to mono and the same 99–124 s context. The scored phrase is 99.26–109.00 s in MIDI 79–96 (G5–C7). The 25 s crops share the release's RMS level in the primary analysis. A second run uses native gains. This test uses the commercial audio itself. SheetSage2 notes play no role in grading. The framewise salience comparison covers every pitch in all 843 aligned frames. The pitch-class count admits 156 frames on which the release's strongest high note reaches the fixed 0.40 salience criterion. A candidate with under-threshold salience on an admitted frame earns zero credit for that frame.

| RMS-matched printed audio | Matches the top pitch class / 156 | Top note in the same octave / 156 | Extra active frames while release falls below 0.40 | All-frame soft Jaccard | All-bin mean absolute salience error |
| --- | ---: | ---: | ---: | ---: | ---: |
| Previous | 23 | 23 | 9 | 0.872 | 0.0150 |
| Score reconstruction | 140 | 62 | 592 | 0.765 | 0.0328 |
| Glass creative treatment | 82 | 15 | 434 | 0.780 | 0.0295 |

The Score line makes the reference pitch class much easier for this estimator to recover on the 156 release-active frames. In 78 of its matches the estimated note is one octave above the reference. All 67 octave-shifted Glass matches are also high. The broader salience error increases in both prints. A strongly audible or harmonically bright note in a gap can count against agreement with the released audio, even if a listener likes the reply. Higher harmonic emphasis can influence the octave readout. Frames that fall below a model threshold can still contain audible music. Repeating with native gains produces the same pitch-class counts, and changing the threshold to 0.25 or 0.55 retains the ordering on that measure. Evaluation covers one clip with correlated frames. A high-line preference or a source-level transcription would require a different judgment. [Complete measurements and two map controls](results/high-register.json) · [Per-frame salience for 18 pitches, gzip CSV](results/high-register-frames.csv.gz)

## What transferred after changing the reed articulation?

We tried shorter notes at 55% of their earlier duration and 4 dB less gain, a fundamental-reinforced reed, and both changes together. The first 18 note windows (99.260–104.170 s) determined the choice. Reference and candidate audio from the last 18 were zeroed before the scouting model ran, and every scouting gain was measured on the first half alone. We required at least half the original Score print's scouting pitch-class hits and preferred an option that improved its exact top-note count while reducing surplus frames. The exact note-bin F1 resolved tradeoffs. The combined edit won on the scout, with 18 exact hits against the original Score print's one, and 109 surplus high-register frames against 317.

We then opened the disjoint last 18 windows (104.170–109.066 s). The first half was zeroed for every holdout inference. One hundred of 424 holdout frames had a release-active high note. Score tracked the exact note on 61 and the pitch class on 91, with 276 surplus frames. The combined edit tracked the exact note on 37 and the pitch class on 46, with 49 surplus frames. Exact note-bin F1 improved from 0.272 to 0.394 and all-bin soft Jaccard improved from 0.789 to 0.855. The shorter, quieter sound recovers more of the gaps. It misses some intended note attacks or tails. The absolute gain in exact top-note hits seen on the scout reversed on the held-out half. These checks score what the transcription model hears in the mix. Comparing the printed versions reveals which articulation works musically. [Frozen decision and all four scout scores](results/articulation-scout.json) · [Independent holdout and earlier Score baseline](results/articulation-holdout.json)

## What changed in the final Glass passage

Across 109.1–121.0 seconds, the final print supplied 405 jointly active foreground-vocal frames out of 476, based on the reference and earlier mix. The 220–5,500 Hz vocal-over-backing estimate moved by a paired median of +0.332 dB relative to the earlier mix, with a lower decile of −0.297 dB. Median absolute change of the estimated vocal level itself was 0.033 dB. All 754 earlier high-salience pitch frames retained their strongest pitch in the final print. The median discrepancy in relative vocal-envelope shape against the commercial release moved from 1.045 to 1.072 dB. A control that subtracts half the earlier vocal estimate moved the paired vocal balance by −6.440 dB. The balance check responds to a deliberately weakened vocal. The creative print needs listeners to establish sung-word clarity and musical preference. [Final PCM hashes and listening-passage results](results/glass-passage.json)

## Known vocal controls

On six excerpts from the public MUSDB18 sample, we mixed the decoded vocals, bass, drums and other sources. The same software analyzed that mixture and an instrumental control with the real vocals removed. The six-item median SI-SDR improvement over the mixture was 15.88 dB. Every one of the 1,512 scored instrumental-only frames met the quiet rule when calibrated against the corresponding vocal-present mix. In vocal-present audio the meter flagged 232 truly quiet frames and 41 false quiet frames, missing two quiet frames. Precision was 0.850 and recall was 0.992. The 25 ms analysis frames overlap. Training overlap between the released UVR weights and these public MUSDB test excerpts is unknown. Identifying a Vietnamese consonant, an ad-lib or a dub in these commercial masters still needs an appropriate annotation. [Per-excerpt controls](results/stem-controls.csv) · [Scoring totals](results/stem-controls.json) · [MUSDB sample and component definitions](https://github.com/sigsep/sigsep-mus-db) · [SI-SDR and its interpretation](https://research.google/pubs/sdr-half-baked-or-well-done/)

## Reproduce the measurements

Use Python 3.12, FFmpeg, NumPy, SciPy, CPU ONNX Runtime and the authors' Beat This! package. The run used NumPy 2.3.5, SciPy 1.17.0, ONNX Runtime 1.23.2, Torch and Torchaudio 2.8.0 CPU and beat-this 1.1.0. Set the two shell variables below to directories for the model files and working data. Set `MIX` to a stereo input file and `LABEL` to its edition. Run these snippets from this analysis directory.

```sh
python -m pip install numpy scipy onnxruntime==1.23.2
python -m pip install --index-url https://download.pytorch.org/whl/cpu torch==2.8.0 torchaudio==2.8.0
python -m pip install beat-this==1.1.0
mkdir -p "$MODELS" "$DATA"
curl -fL -o "$MODELS/UVR-MDX-NET-Voc_FT.onnx" https://github.com/TRvlvr/model_repo/releases/download/all_public_uvr_models/UVR-MDX-NET-Voc_FT.onnx
curl -fL -o "$MODELS/small0.ckpt" https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/small0.ckpt
curl -fL -o "$MODELS/nmp.onnx" https://raw.githubusercontent.com/spotify/basic-pitch/fa5997af0a8210982619003269994a1be25eddf3/basic_pitch/saved_models/icassp_2022/nmp.onnx
python mdx_vocals.py --model "$MODELS/UVR-MDX-NET-Voc_FT.onnx" --input "$MIX" --output "$DATA/$LABEL-vocals.wav"
python vocal_activity.py --mixture "$MIX" --vocal "$DATA/$LABEL-vocals.wav" --out "$DATA" --label "$LABEL"
python note_salience.py --model "$MODELS/nmp.onnx" --input "$DATA/$LABEL-vocals.wav" --out "$DATA/$LABEL-pitch.csv"
```

Run the three editions on their native timelines. Supply the full original, the archived release and the v8 mix before the new creative FX. The original and the release have different durations. For the cross-model comparison, supply the JSONs from the parent `meter.py` command beside the beat tables. With the earlier reconstruction's `arrangement.json`, regenerate the numerical comparisons below.

```sh
python beat_grid.py --model "$MODELS/small0.ckpt" --out "$DATA" --recording release "$RELEASE" --recording revised "$PREVIOUS"
python beat_grid.py --model "$MODELS/small0.ckpt" --out "$DATA/source" --recording original "$ORIGINAL"
python compare.py --data "$DATA" --arrangement "$ARRANGEMENT" --out "$DATA/comparison.json"
python check_pitch.py --model "$MODELS/nmp.onnx" --out "$DATA/pitch-control.json"
curl -fL -o "$MODELS/musdb7.zip" https://github.com/sigsep/sigsep-mus-db/releases/download/v0.4.0/MUSDB18-7-STEMS.zip
python check_stems.py --model "$MODELS/UVR-MDX-NET-Voc_FT.onnx" --archive "$MODELS/musdb7.zip" --out "$DATA/stem-controls.csv"
```

To compare a creative print with the previous mix, prepare the same 2.5 seconds of context on either side of a fixed passage for all editions. A quieted-vocal control subtracts half the earlier model estimate from the earlier mixture, and all candidates use a fixed input gain. The 25 ms vocal check estimates relative vocal balance on frames admitted by the reference and earlier mix. The Basic Pitch check reports pitch retention separately. A listener can judge lyrical clarity at matched loudness.

```sh
python audition_vocal.py --models "$MODELS" --previous "$PREVIOUS" --reference "$RELEASE" --print "$PRINT" --start 109.1 --end 121 --margin 2.5 --cache "$DATA/passage-cache" --out "$DATA/glass-passage.json"
```

The high-register test takes the full, unseparated commercial release and each print. Its fixed crop, register and three thresholds are in the script.

```sh
python high_register.py --model "$MODELS/nmp.onnx" --release "$RELEASE" --previous "$PREVIOUS" --score "$SCORE" --glass "$GLASS" --out "$DATA"
```

For the split articulation trial, run the scout command first. Run it again with the `holdout` argument after it saves the chosen condition. The holdout evaluates that choice and the earlier Score print.

```sh
python articulation.py scout --model "$MODELS/nmp.onnx" --arrangement "$CREATIVE_SCORE_JSON" --release "$RELEASE" --score "$SCORE" --short "$SHORT" --fundamental "$FUNDAMENTAL" --combined "$COMBINED" --out "$DATA"
python articulation.py holdout --model "$MODELS/nmp.onnx" --arrangement "$CREATIVE_SCORE_JSON" --release "$RELEASE" --score "$SCORE" --short "$SHORT" --fundamental "$FUNDAMENTAL" --combined "$COMBINED" --out "$DATA"
```

The numerical receipts retain the exact model and input hashes. The comparative results bundle contains measurement tables, time codes and candidate pitches. The original performance can be recovered with the existing benchmark downloader from the public catalogue recording. [Original edition](https://www.nhaccuatui.com/song/ig9XfYA8riLc) · [Released drill edition](https://www.nhaccuatui.com/song/KUUziOWCX5m8)
