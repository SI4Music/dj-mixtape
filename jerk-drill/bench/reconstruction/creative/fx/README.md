# Sound sources for a drill turnaround

## Drum synthesis

We ran sixf0ur’s D1D-Turbo on CPU. The checkpoint is a class-conditioned rectified-flow network, distilled to three integration steps. A fresh noise vector and a drum class produce a 512 ms mono waveform at 32 kHz. We generated six hats and six snares, using the same six seeds for both classes. The generator received only the seed and class. The audio of the original song and drill release enters later, at placement and evaluation. [Author’s model card](https://huggingface.co/sixf0ur/D1D-Turbo) · [Author’s inference implementation](https://github.com/sixf0ur/D1D-Turbo) · [Checkpoint license, CC BY-NC 4.0](https://huggingface.co/sixf0ur/D1D-Turbo/blob/71192682bafdaaa249c76a622f1729abef2a7eea/License.txt)

This provides repeatable attacks with different envelopes. Each event still needs a musical role. The Python renderer uses the distribution of energy in time to choose contrasting sources without scoring against the target recording. It renders the following gestures at 44.1 kHz. All delivery WAVs are mono PCM24, peak-normalized to −6 dBFS for placement at the desired gain.

| Gesture | Dry source | Shape and placement |
| --- | --- | --- |
| Glass answer | Snare, seed 6141 | A short excitation rings three resonant modes. The strongest measured peak is 440.08 Hz. Transpose from A4 to answer a phrase. |
| Rim answer | Snare, seed 6143 | A bandpass and a 39 ms exponential decay leave a 137 ms high-mid punctuation. |
| Air pickup | Hat, seed 6146 | A reversed, stretched high-frequency decay lasts 296 ms. Place its loud end just before the arrival. |
| Shutter | Hat, seed 6143 | Repeat the short, filtered source at 0, 38 and 61 ms. Keep the 115 ms cluster clear of the next consonant. |

The ONNX download is 22,842,707 bytes. The author reports 4.87 million model parameters and approximately 19.5 MB of floating-point weights. The checksum and pinned revision travel with the audio receipt. Generated timbre and subsequent filtering, resonation, reversal, and sequencing are individually identified. [Exact seeds, checksums and postprocessing](one-shots.json)

### Reproduce the four one-shots

Use Python with NumPy, SciPy and ONNX Runtime. Exact installed versions are recorded in the JSON receipt. The first run fetches and checks the upstream checkpoint. The procedure reads no song or recorded one-shot. The hash covers the whole WAV, including its header.

```sh
python make_one_shots.py --weights work/d1d-turbo.onnx --output work/gestures
```

The `raw/` folder contains each neural print. Its file name encodes the supplied class and seed. The four postprocessed files sit beside `one-shots.json`. We independently ran the script a second time and obtained identical checksums for the twelve raw files and four finished gestures. The middle 80% of each hat’s energy occupied 12.84–214.81 ms. The six snares spanned 27.72–84.47 ms by the same measure. Those differences guided the split between a short answer and a pickup. Six draws per class provide a small audition pool.

## An orchestral timbre for the pitched reply

We ran IRCAM’s **RAVE v2 `sol_ordinario_fast`** on two original oscillators. Axel Chemla–Romeu-Santos trained this small model on ordinary playing techniques in the Studio On Line collection. RAVE compresses an incoming sound, then resynthesizes its learned timbre. Its internal representation permits local manipulation and the audio input supplies timing and pitch. This export exposes eight latent channels at one frame per 512 samples. Its declared audio rate is 44.1 kHz. The upstream catalogue reports that this model has no trained prior. Our prints use the encoder and decoder. [RAVE paper and demonstrations](https://acids-ircam.github.io/RAVE/) · [IRCAM model catalogue](https://acids-ircam.github.io/rave_models_download) · [Upstream implementation and software license](https://github.com/acids-ircam/RAVE/blob/1bdeb51f2a307dc027c599ca8d1f73d59f39f19c/LICENSE)

The bow control sweeps up to A4 with a slow attack, breath and slight vibrato. The reed control begins on A4 with a faster attack and stronger odd harmonics. Both controls were generated from sine partials and seeded noise. After calling the exported model on CPU, we measured its activity window, removed startup and trailing residuals, and trimmed each print individually. The output boundaries move with the timbre, so placing the printed note requires checking the actual onset. [Controls, audio parameters and SHA-256 receipts](rave-gestures.json)

| Source | Printed length | Time from trimmed onset to peak | Strongest spectral peak | Spectral energy centroid |
| --- | ---: | ---: | ---: | ---: |
| Bow oscillator | 733 ms | 372 ms | 440.08 Hz | 684.50 Hz |
| RAVE bow | 518 ms | 93 ms | 440.08 Hz | 638.97 Hz |
| Reed oscillator | 491 ms | 32 ms | 440.08 Hz | 787.63 Hz |
| RAVE reed | 507 ms | 39 ms | 440.08 Hz | 711.40 Hz |

On the original control timeline, the bow model print crossed the crop threshold 313 ms later than the dry bow. Its level then reached its peak sooner after trimming. This changes where the producer must place the entrance. The printed dry and model versions retain A4 as their strongest spectral peak. Pitch after transposition, audibility alongside the singer, and artistic preference require checking inside the mix.

```sh
python synthesize_rave.py --weights work/sol_ordinario_fast.ts --output work/gestures
python probe_latents.py --weights work/sol_ordinario_fast.ts --output work/gestures
```

The TorchScript model is fetched from the IRCAM server and checked before use. The release above used PyTorch 2.5.1 CPU. A second independent pass reproduced the four dry and resynthesized WAV checksums. The oscillator prints and model renders are available side by side in the output directory. Model files remain hosted by their authors.

### Audition a brighter or darker return

We encoded both control performances and varied one exposed latent channel at a time. Channel indices begin at zero. Every run starts from the same model seed, uses the same input waveform and measures the same 310 ms sustain passage before cropping. On the bow, moving channel 1 by +0.8 raised the spectral energy centroid from 618 to 912 Hz. Moving channel 3 by +1.2 lowered it to 454 Hz. The strongest band stayed at 441.43 Hz under both changes. This coarser sustain-window measurement has 5.38 Hz bin spacing. The full-print peak above uses a different window and resolution. [All eight latent comparisons](latent-ablation.csv)

The same channel-1 edit on the reed made its third harmonic the strongest band at 1,318.91 Hz. A producer can use the brighter bow to distinguish a returning motif, then verify each articulation against the vocal. These controls describe this export, patch and passage. Their direction and magnitude require retesting when the excitation changes.
