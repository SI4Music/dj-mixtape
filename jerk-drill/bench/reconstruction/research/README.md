# Research-backed low-end reconstruction

The study asks whether a kick carries the correct emphasis, whether the 808 leaves the right space after it, and whether an agent can reliably choose an audible improvement. [Research and source-to-method decisions](evidence.md) · [Study results](results/report.md)

## Production procedure

1. Identify the exact release and its matching original-derived reconstruction. Decode both at 44.1 kHz. Confirm a common timeline and align mastering gain on jointly active 300–3550 Hz material. Mark the onset, the body and the tail separately. Explain whether the discrepancy calls for a change to timing, low-band level, note length, or a genuinely absent attack.
2. Derive sparse release attacks and surplus candidate attacks from the 30–78 and 78–205 Hz bands. Compare the first 60 ms and the subsequent sustain. Write bounded per-event attack and body gain, estimated decay and, for an underrepresented attack near a transcribed kick, optional synthesized pulse parameters. Review the vocal pickup alongside the low-end score.
3. Audition the existing low end with revised envelopes before adding new oscillators. The repair modifies the center below approximately 205 Hz, using complementary linear-phase filters and smoothed gain. The optional voiced kick sweeps into its tail frequency. Both components use original-derived audio and numeric parameters at render time.
4. Choose the repair on several separated passages. Print it, reopen it and check other passages. Compare attack-to-tail balance, low-band spectrum, missed and extra kick-like events, relative accents, and any change to the vocal region. Keep track of the release-event denominator. A window with no detected reference kicks has an unknown event-relative result.
5. Level-match the delivery with constant gain and meter the encoded files. Switch at the same playback position with hidden candidate identities. Judge reference timing and vocal masking separately. Save the edition, timestamp, listening system and a musical reason before making a preference claim.

## Running the benchmark

Use the site reconstruction directory as `ROOM`. It contains the original-derived full MP3s, edition records and symbolic scores. An isolated workspace starts by unpacking the public English skill. Install NumPy, SciPy, SoXR, SoundFile, scikit-learn, requests, Mido, Markdown and Matplotlib in the project environment and make FFmpeg available. The existing audition exporter also requires the parent skill's renderer dependencies. The GMD subset needs about 200 MB. Each version of a full track is stored as a float WAV in the working directory.

```sh
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
python groove_corpus.py --out "$WORK/gmd"
python kick_meter.py --corpus "$WORK/gmd" --out results
python experiment.py --room "$ROOM" --work "$WORK/runs" --model results/kick-model.json --jobs 2
python controls.py --room "$ROOM" --out results/decision-controls.csv --jobs 2
python accent.py --room "$ROOM" --work "$WORK/runs" --model results/kick-model.json --corpus "$WORK/gmd" --out results
python ablation.py --room "$ROOM" --work "$WORK/runs" --model results/kick-model.json --out results/vpop-ablation.csv
python pulse_policy.py --room "$ROOM" --work "$WORK/runs" --model results/kick-model.json --jobs 2
python verify_inputs.py --room "$ROOM" --work "$WORK/runs" --out results/input-isolation.csv
python auditions.py --room "$ROOM" --work "$WORK/runs" --out "$ROOM/research" --jobs 2
python publish.py --room "$ROOM" --work "$WORK/runs" --results results --out "$ROOM/research"
python figure.py --results results --out "$ROOM/research/song-changes.png"
```

The frozen strength protocol and later component policy have separate SHA-256 receipts. A standalone render requires the exact earlier MP3 and its edit score. Run `python low_edit.py --baseline earlier.mp3 --score mix-score.json --out replay.wav`. The score checks the input file hash. Verification compares decoded float PCM because container metadata can change while samples match. The catalogue recordings are targets for diagnosis and assessment. The renderer accepts no release audio.

## Measurement notes

The primary error is the absolute difference between attack and tail levels in the summed 24–230 Hz assessment bands around each reference kick-like event. The assessor uses an independent short-time spectrum with a 10 ms hop and a MIDI-trained event locator. The attack spans 10–70 ms and the later window spans 100–200 ms after onset. Low-spectrum error measures time-aligned band power over active release frames. A separate high-band error at 350–3550 Hz guards against collateral changes. The historical low-peak F1 and the labelled probe use different event definitions. Their F1 values cannot be substituted for each other.

GMD is distributed by Google under CC BY 4.0. The acquisition script verifies archive ranges, records object generation and content hashes, and skips empty audio members. The study produces derived measurements and synthetic bass challenges. The dated source manifest identifies each performance, includes the original GMD split and specifies the separate performer-disjoint partition used here. [Google's source and attribution](https://magenta.withgoogle.com/datasets/groove)
