# Producer workflow

Run from the skill root with Python 3.11 or newer and FFmpeg on PATH. The new engine expects aligned 44.1 kHz audio and an approximately four-beat meter. It keeps the original singer's duration and pitch. Use the separate score-based renderer for a different timeline. The current CLI accepts a user-supplied beat CSV or manual clock, and optional model tools can derive stems and a clock from one recording.

After printing stems, follow the [effect generation and dynamics guide](effects.md) to create a bank, develop a pitched answer, test a transition or try backing automation. Check its [controlled comparisons](../bench/effects/README.md) before accepting a new version. Use `midi --fx-score` to include cue markers and written answer notes.

For a new performance over a finished edit, use the [composition tools](composition.md). Compare both rhythmic directions on the original singer, then print only the musical parts under test. Preserve the chosen FX score and recheck each export.

## Set up a project

```sh
python -m pip install numpy scipy soundfile mido
export OPENBLAS_NUM_THREADS=1
export OMP_NUM_THREADS=1
WORK="$PWD/session"
mkdir -p "$WORK"
python scripts/produce.py --help
```

For a stereo song, use the official checkpoints and the CPU TorchAudio and Beat This! environment in the [analysis setup](../bench/reconstruction/creative/analysis/README.md). Set INPUT to the original music file. MODEL_PYTHON can point to a second interpreter with the model packages. The processor checks the checkpoint hashes before inference. Do not pass a named remix as the original.

```sh
mkdir -p "$WORK/models"
curl -fL -o "$WORK/models/hdemucs_high_trained.pt" https://download.pytorch.org/torchaudio/models/hdemucs_high_trained.pt
curl -fL -o "$WORK/models/small0.ckpt" https://cloud.cp.jku.at/public.php/dav/files/7ik4RrBKTS273gp/small0.ckpt
python scripts/produce.py prepare --input "$INPUT" --out "$WORK" \
  --demucs "$WORK/models/hdemucs_high_trained.pt" --beat-model "$WORK/models/small0.ckpt" \
  --model-python "$MODEL_PYTHON"
```

For supplied stems, put vocals.wav, other.wav, bass.wav and drums.wav in the stems directory. Check equal length, sample rate, start alignment, and extraction artifacts. Other is the retained accompaniment. The original rhythm stems inform the brief. New rhythm parts replace them in the print. Use a clock containing seconds and downbeat columns, with downbeat set to 1 or 0. Alternatively, pass a reviewed BPM and downbeat time in seconds. The following commands are alternatives.

```sh
python scripts/produce.py analyze --stems "$WORK/stems" --beats "$WORK/source-beats.csv" --out "$WORK/brief.json"
python scripts/produce.py analyze --stems "$WORK/stems" --bpm 146 --origin 0.38 --hook 48 --out "$WORK/brief.json"
```

The automatic clock uses the prevailing downbeat phase and doubles slow pulses below 95 BPM. It retains local tempo variation. If phase agreement falls below 70%, the alternate fit needs at least 16 downbeats, at least 94% inliers near a common line and a 95th percentile error at most 40 ms. Review the pickup and possible meter changes even after repair. A person should mark a new grid for free time or changing meter.

## Direct the music

Open brief.json. The hook is a zero-based bar index. Each bar has start and end in seconds, a root pitch class from C = 0 through B = 11, a third of 3 or 4 semitones, a role in section, phrase position from 0 through 7, a visit count and 16 vocal-activity values. A null root suppresses pitched events. The root estimate is a spectral vote across the entire bar. Check inversions, borrowed chords and two changes within a bar by hand. Use the note score for faster changes. Keep the stem hashes intact.

The section values intro, verse, hook, break, strip, lift and tail control density and backing rides. Moving the hook index alone changes the audition passage. Update the actual bar roles, phrase position and visit count when moving a structural boundary. An explicit --hook in seconds on analyze regenerates the plan. Review the automatically selected loud, recurring phrase against the actual chorus.

```sh
python scripts/produce.py produce --brief "$WORK/brief.json" --stems "$WORK/stems" --out "$WORK/drafts" --full 0
python scripts/produce.py produce --brief "$WORK/brief.json" --stems "$WORK/stems" --out "$WORK/mix" --full 3 --print-stems
python scripts/produce.py review --brief "$WORK/brief.json" --session "$WORK/mix" --out "$WORK/review.json"
python scripts/produce.py midi --brief "$WORK/brief.json" --session "$WORK/mix" --out "$WORK/edit.mid"
```

The full count ranges from 0 to 5, in order edit, first, other, control and prior. The default is one. Each pass prints all short controls. The edit alternates the two ideas at selected phrase endings and thins bright hits around vocal onsets. The fixed-priority prior is an internal ablation. It is separate from the earlier published skill. The first and other takes keep a shared kit. Try the second take when the top technical choice feels predictable. A score penalty has no listener units.

Use a different output folder for each revision. Edit a copy of edit-score.json, then add --custom path/to/score.json to produce to print it alongside the defaults. Keep bar, time in seconds, duration, lane, gain, pan, slot in sixteenths, and sub key and glide as MIDI notes consistent. For sample-accurate changes, time and duration govern playback. The shared motif and swells live on the common bus. Edit those stems separately in the DAW. Bring the seven float stems in at unity from zero. Lead, music, motif and sends are stereo. Kick and sub are mono, routed to both channels equally. The drums track holds the other percussion. The stereo bus compression, saturation and limiter are in the master. The MIDI file contains a tempo map, section markers, GM drum pitches, bass and answer tracks. Set bend range to 24 semitones. The printed waveform carries the timbre, swells and exact envelope.

The [bundled kit](../assets/research-kit/LICENSE.md) is for noncommercial research. To substitute cleared sounds, provide --kit with at least three WAV or FLAC files per role, named kick-*, snare-* and hat-*, plus LICENSE.md documenting rights. Measure it with `python scripts/produce.py index --kit "$KIT" --out "$WORK/index.json"`. Store the selected palette and file hashes with the session.

## Compare, revise and learn

Use the revision command only for a named target and a complete print already edited to the same sample timeline. It reads band power from the release and changes the existing print using slow automation. It cannot create missing notes, restore the singer or align a wrong edit. Inspect the float revision.wav for headroom before conversion. For production examples see the [benchmark report](../bench/producer/README.md).

```sh
python scripts/produce.py revise --mix "$ALIGNED_PRINT" --reference "$TARGET" --out "$WORK/revision"
python scripts/produce.py blind --spec "$WORK/pairs.json" --out "$WORK/listen.html"
python scripts/produce.py feedback --manifest "$WORK/listen.json" --out "$WORK/preferences.json" "$WORK"/votes/*.json
```

The listening deck embeds matched MP3 excerpts, requires at least three seconds on both sides and reveals take identities after the last answer. Paths are relative to the specification. Each side needs a label and path. Use offset for an already trimmed file, with start retaining the position on the song clock. The following example assumes at least eight seconds in both hook files. Include extra contrasts for other songs before estimating preference.

```json
{
  "title": "Hook review",
  "pairs": [
    {
      "song": "Song one", "artist": "Artist one", "start": 0, "seconds": 8,
      "sides": [
        {"label": "Phrase edit", "path": "mix/edit-hook.wav"},
        {"label": "Alternate", "path": "mix/other-hook.wav"}
      ]
    },
    {
      "song": "Song one", "artist": "Artist one", "start": 0, "seconds": 8,
      "sides": [
        {"label": "Straight", "path": "mix/control-hook.wav"},
        {"label": "Straight", "path": "mix/control-hook.wav"}
      ]
    }
  ]
}
```

To make a pair eligible for preference fitting, copy each side's matching stats object from receipt.json into the side definition. Only do this when the stats describe the auditioned passage. Keep the study manifest and export files together. The receiver checks completeness, study digest, take hashes, timestamps, exposures, duplicate session IDs and directional choices on identical audio. It cannot establish listener identity or prevent a deliberately forged export. A model is optional. Pass --preference only for a validated model and a separate new song. The ranking influence is bounded. Retain the unassisted control and collect fresh ratings.

The generic review examines the printed length, digest, peak ceiling, gain-only control, mono loss, two-bar RMS changes and upper drum energy under the vocal. Reopen the cited times. A timing match, pitch agreement or reduced masking proxy cannot establish natural diction, groove, emotional impact or release readiness.
