# The YuE family in the transition study

Read the [model review](research.md) for the differences between score-conditioned song generation, transcription and one-shot generation. The executed neural analysis uses SheetSage2 and its MERT-v2-FullSong backbone. The [prepared YuE 2 generation request](answer-request.json) is a separate, validated score-conditioning experiment. The CPU runs also encoded and decoded a new, pitched effect through the actual YuE2-Vae checkpoint. The 3B song-generation request has a validated score and no audio result in this packet.

## What ran

The recordings were already aligned to the timeline of *Thương Nhau Đến Thế*. Decode each input at 24 kHz mono. The first pass spans [99.000, 124.000) s, giving 600,000 samples. The second spans [138.000, 162.000) s, giving 576,000 samples. Pass each excerpt to the default SheetSage2 transcription preset in FP32, using one outer analysis window. MERT2 internally right-pads the input and attends to its released 300-second context. The timed notes in the exported files start at zero for the crop. Add the receipt’s start time to put them on the session timeline. Use source-file and mono-PCM hashes in each inference receipt to identify the input. These notes, keys and chords are model predictions from a stereo master.

| Component | Pinned source revision | SHA-256 of model weights |
| --- | --- | --- |
| [SheetSage2 adapter](https://huggingface.co/m-a-p/SheetSage2/tree/b83c3d79a6d98bcffaf8f9ed112c90aa887887bc) | b83c3d79a6d98bcffaf8f9ed112c90aa887887bc | b235f68091a5f5b644000f2b5acb57d1e70432aca2b34ab1b9cf27236e1f4274 |
| [MERT-v2-FullSong, required by this adapter](https://huggingface.co/m-a-p/MERT-v2-FullSong/tree/d8ba1c745e733b3908ce6ad16ebeb17ac7600a42) | d8ba1c745e733b3908ce6ad16ebeb17ac7600a42 | e6dd2ab187d6dd62b6521cd7d8f932e237acf0c5757745a7232082e28391350d |

For reproduction use Python 3.11, FFmpeg, PyTorch and torchaudio 2.8.0 CPU, and Transformers 4.45.2. The upstream adapter provides the remaining pinned requirements. With the two inputs in the current directory, these commands produce fresh output folders. Run them from the directory containing this README. A machine with internet access may omit both directory arguments and let Transformers fetch the pinned model code and weights. The original model-card environment recommendations apply to other backends. [SheetSage2 setup](https://huggingface.co/m-a-p/SheetSage2/blob/b83c3d79a6d98bcffaf8f9ed112c90aa887887bc/README.md)

```bash
python3.11 -m venv ss-env
ss-env/bin/pip install 'torch==2.8.0' 'torchaudio==2.8.0' --index-url https://download.pytorch.org/whl/cpu
ss-env/bin/pip install 'huggingface-hub==0.36.0'
ss-env/bin/huggingface-cli download m-a-p/SheetSage2 --revision b83c3d79a6d98bcffaf8f9ed112c90aa887887bc --local-dir checkpoints/SheetSage2
ss-env/bin/huggingface-cli download m-a-p/MERT-v2-FullSong --revision d8ba1c745e733b3908ce6ad16ebeb17ac7600a42 --local-dir checkpoints/MERT-v2-FullSong
ss-env/bin/pip install -r checkpoints/SheetSage2/requirements.txt
ss-env/bin/python transcribe.py --model-dir checkpoints/SheetSage2 --base-dir checkpoints/MERT-v2-FullSong \
  --start 99 --duration 25 --window-seconds 25 \
  --input target.mp3 --output runs/release --input thuong-nhau-den-the-drill.flac --output runs/baseline
```

## What the first paired score changes in the arrangement

| Released time | Release and earlier mix | Arrangement implication |
| --- | --- | --- |
| 1:39–1:49 | The transcriber assigns no vocal notes to either version. It finds 36 instrumental note starts in the release and 20 in the earlier mix. Only two note starts match by pitch class within 50 ms. Median MIDI pitch is 87 in the release and 72 in the earlier mix. Pitch classes match for 1.36 of 8.65 jointly labelled seconds. Exact pitch including octave never matches. Reduced chord labels match for 6.47 of 9.74 comparable seconds. | The instrumental pickup warrants its own transcription. An extra kick would leave most of that melodic discrepancy unresolved. |
| 1:49–2:01 | The two predictions agree on vocal pitch class for 10.485 of 10.840 jointly annotated seconds and on reduced chord labels for 11.990 of 12 seconds. Vocal note starts number 40 in the release and 38 in the earlier mix. The release score places small rests at 1:56.16–1:56.44 and 1:57.30–1:57.80. | Bring the answer into a short vocal gap. Listen for words and breath before committing. Similar assigned pitch classes give no evidence that the words are equally clear. |

These comparisons describe one V-pop release. Each duration comparison intersects exact time intervals labelled on both prints. Per-part onset F1 matches notes one-to-one on pitch class and time within 50 ms. The denominator excludes unannotated spans. Reduced chord quality collapses major and minor extensions to their major/minor triads. Source and reconstruction agree on the crop's estimated 110 BPM and C-minor key. A model labelling a local opening “intro” describes the supplied crop. Use whole-song structure and manual listening before giving that local label a song-level meaning. [Release score](passages/target-99/score.abc) · [Previous score](passages/baseline-99/score.abc) · [Instrumental passage comparison](passages/paired-99-109.json) · [Vocal passage comparison](passages/paired-109-121.json) · [Interval scorer](compare.py)

A second paired crop covers 2:18–2:42. SheetSage2 assigns the release 57 vocal starts and the preceding mix 58. Predicted vocal pitches agree for 20.712 of 21.688 jointly labelled seconds. Both predictions leave a 275 ms rest at 2:26.710–2:26.985, following the estimated 2:23.99 chorus downbeat. This supplies a second possible placement for a brief effect. The model sees a lead note across most of the downbeat itself. [Late release score](passages/target-138/score.abc) · [Late preceding score](passages/baseline-138/score.abc) · [Paired late results](passages/paired-138-162.json)

The 36-note instrumental part from the first window was then performed on a new RAVE reed and rendered into a complete score-led candidate. Reopening that print and running SheetSage2 again recovered all 36 note starts within 50 ms with the matching pitch class, up from 2. The new part matches both the estimated pitch and octave for 9.70 of 9.74 jointly labelled seconds, up from 0 of 8.65. In the following vocal passage, onset F1 is 0.974 on both reconstructions. The percentage of jointly voiced time with the same pitch changes from 96.73% to 96.36%. The transcriber supplied both the intended notes and this score check. These numbers establish that the model can read its transcribed line back from the printed performance. Timbre, mix balance, clarity of words and artistic preference need other evidence. [Printed candidate transcription](passages/score-99/score.abc) · [Repaired instrumental comparison](passages/repaired-99-109.json) · [Repaired vocal comparison](passages/repaired-109-121.json) · [File and model receipt](passages/score-99/inference.json)

## An executed YuE 2 audio effect

The listening autoencoder accepts 48 kHz stereo. It encodes short waveforms as a sequence of 64-dimensional latent means, one per 40 ms. We lined up the attacks of two internally generated A4 sounds, a D1D-derived glass strike and an IRCAM RAVE bow. The source detector used five-millisecond RMS and the first crossing of 12% of the note’s own peak. A soft curve gradually moves the encoded glass toward the encoded bow, beginning 45 ms after the attack and reaching 85% at 185 ms. Decode that sequence and trim the silent margins. No song generator or commercial recording supplies the effect waveform. [VAE model](https://huggingface.co/m-a-p/YuE2-Vae/tree/152733a19ad43aa67e367f9b5503ef8075bb5126) · [Pinned encoder, posterior and decoder](https://github.com/multimodal-art-projection/YuE/blob/1116bea76032bee5668e5f097294d082fa0b84f0/src/yue2/modeling_vae.py) · [RAVE paper](https://arxiv.org/abs/2111.05011)

| Matched-level one-shot | Dominant pitch, Hz | Body spectral centroid, Hz | Tail relative to attack, dB |
| --- | ---: | ---: | ---: |
| Reconstructed glass, zero morph | 440.19 | 637 | −77.24 |
| 45% YuE 2 latent morph | 440.19 | 749 | −58.28 |
| 85% YuE 2 latent morph | 440.19 | 951 | −30.27 |
| 85% waveform blend of the two decoded endpoints | 440.19 | 1,230 | −23.63 |
| Reconstructed bow | 439.45 | 1,350 | −16.76 |

Changing morph depth extends the glass decay while retaining its dominant body frequency. The separate sample-domain control applies the same continuous envelope to two decoded endpoints. Compared with that control, the 85% latent edit has a darker body and a shorter tail. The printed waveforms still correlate at 0.993. The 0.545 s prints use matched active RMS. The tail measurement uses 350–480 ms and the pitch/centroid measurements use 65–235 ms. Whether this subtle difference helps the sung transition is a listening question. [Renderer and measurements](morph.py) · [Source and output SHA-256 hashes](morph-receipt.json)

Use the YuE 2 environment from the section below and add SciPy 1.15.3 for audio alignment. Generate the two upstream A4 sources with the sibling FX workflow. The downloader in the official VAE class can fetch the pinned checkpoint automatically. To use a local copy, pass its folder with `--model-dir`. A CPU render needs one inference thread. [One-shot sources](../fx/README.md)

```bash
yue-env/bin/pip install 'scipy==1.15.3'
yue-env/bin/python morph.py --glass fx-inputs/glass-a4.wav --bow fx-inputs/rave-bow-a4.wav --output runs/yue2-glass-to-bow
```

## A YuE 2 instrumental candidate

The [two-bar score](answer.abc) is an original proposal for an answering instrument. Its three short notes occupy vocal rests identified in the release around 1:56.2 and 1:57.4. Using a local downbeat of 113.48 s, the score places E-flat, G and C at approximately 116.21, 117.37 and 117.50 s. The source recording is kept on the session timeline. The native [ABC checker](validated-score.json) and [request validator](validated-request.json) accepted the score and the empty-lyrics, seed-1427 instrumental request. Each preserves a different fact. The first counts three notes and two complete measures in 4/4. The second checks the request schema and allowed sampling fields. Neither test involves acoustic inference.

The following commands reproduce those checks and run one optional song-generation take on the authors' standard 24 GB BF16 CUDA path. Start in this folder, use a fresh Python 3.12 environment for YuE 2, and choose the PyTorch build for that machine. This repair does not require a singer reference. Store the entire result including the truncation flags and the uncut FLAC before auditioning a short piece on an FX bus. A seed permits comparisons within one runtime. Sampling outcomes can change across machines. [Generation options](https://github.com/multimodal-art-projection/YuE/blob/1116bea76032bee5668e5f097294d082fa0b84f0/src/yue2/cli.py) · [Stage configuration](https://github.com/multimodal-art-projection/YuE/blob/1116bea76032bee5668e5f097294d082fa0b84f0/docs/generation.md)

```bash
drill_models=$(pwd -P)
git clone https://github.com/multimodal-art-projection/YuE.git YuE
git -C YuE checkout --detach 1116bea76032bee5668e5f097294d082fa0b84f0
python3.12 -m venv yue-env
yue-env/bin/pip install 'torch==2.10.0' --index-url https://download.pytorch.org/whl/cu128
yue-env/bin/pip install ./YuE
yue-env/bin/python YuE/skills/yue2-music/scripts/abc_tools.py inspect "$drill_models/answer.abc"
yue-env/bin/yue2 validate --request "$drill_models/answer-request.json"
yue-env/bin/yue2 generate --request "$drill_models/answer-request.json" --device cuda \
  --model m-a-p/YuE2-3B --revision 8f24312f187763b9854adeec87e437e2b03bbff1 \
  --vae m-a-p/YuE2-Vae --vae-revision 152733a19ad43aa67e367f9b5503ef8075bb5126 \
  --output "$drill_models/runs/glass-answer-seed-1427"
yue-env/bin/yue2 inspect "$drill_models/runs/glass-answer-seed-1427/two-bar-glass-answer"
```

For a second timbre candidate, rerun the same generation command with a fresh output directory and a different `--seed`. Match levels, preserve the trim position and audition against silence and a source-derived answer on the same beat. Record whether the generator followed the rests, whether a voice appeared, and which version supports the next lyric best. [YuE 2 checkpoint](https://huggingface.co/m-a-p/YuE2-3B/tree/8f24312f187763b9854adeec87e437e2b03bbff1) · [Listening VAE](https://huggingface.co/m-a-p/YuE2-Vae/tree/152733a19ad43aa67e367f9b5503ef8075bb5126)
