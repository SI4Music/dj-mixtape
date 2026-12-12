# Drill Bench · Effects and backing dynamics

**Development report · 12 December 2026.** The question is whether an agent can place expressive answers, protect a real singer and reduce specific production discrepancies. We tested three decisions separately. First, where can a return be heard without occupying the next word? Second, what musical material should it play? Third, does the backing move enough between phrases? None of the measurements establishes listener preference.

[Agent recipe](../../references/effects.md) · [Frozen results](results/summary.json) · [All same-song differences](results/balance.csv) · [First scores](results/proposals/) · [Revisions](results/plans/)

## Findings by intervention

**Local effects.** Nine existing original-only sessions cover six V-pop songs and one each from rock, alternative indie and Indian film music. Source stems, lead processing, beat plans, drum selections and clocks were held fixed for the effects experiment. These are reused development cases, including some from an older evaluation split. The multi-mix registry still contains 131 works. This audio test covers nine of them.

- The first plans contained 210 active events. A single retry moved eight and suppressed 29. Across the 181 remaining events, 32 were backing cuts. The rule flagged 37 initially and none on review. That is a check of the rule against its own criterion. It cannot establish that the edits sound better.
- With the voice protection already active, the median fraction of 1.5–4.5 kHz return energy coinciding with active vocal frames fell from 4.34% to 0.32% after moving or suppressing cues. All nine showed a decline. The median amount of time with audible-scale wet energy was only 6.76 s per song. Deleting everything would remove all spill and all answers. The harness labels a silent return separately.
- For the **same final cues**, the median change in overlap share from activating the guard was −9.29 dB. The median change in total wet energy was −0.56 dB. The median of per-song arrival changes was +0.62 dB. These changes include simultaneous music and vocal content.
- The masters were gain matched at −15 LUFS. The largest measured peak among the nine revised prints was −3.5 dBTP. Each baseline reconstructed from its buses to a relative error below −122 dB. The [song ledger](results/songs.csv) links individual readings to input, score and print hashes.

**Backing.** Adding effects alone changed median absolute 30–120 Hz balance by less than 0.001 dB. We therefore tested a second, editable pass that automates mono kick and sub, drums, high drum content and accompaniment. It carves only the accompaniment in the low mids and alternates darker and brighter bars. It leaves the singer and FX arrangement fixed. It is a joint intervention. Isolate each lane before attributing a result to an individual change.

We used all 13 available NhacCuaTui drill editions overlapping the nine sessions, covering five V-pop songs. The edition counts were 5 for Thương Nhau Đến Thế, 3 for Vết Thương, 2 for LAVIEM, 2 for Chúc Phúc Cho Em and 1 for Sự Thật Đã Bỏ Quên. Verify the [release credits](../multimix/results/editions.csv) before using a comparison. These local MP3s have their own hashes. They do not verify the audio of YouTube posts. The work match is metadata-based and the same vocal take is not guaranteed. The [audio retrieval test](../multimix/results/retrieval.csv) includes a failed first rank on Vết Thương. No audio from the releases entered the render. The discrepancy measurements informed the backing design, so this is an in-sample result.

For each work, take the median of its releases on each feature, measure absolute deviation from that median, then take the median of those deviations over the five songs. The authored example is excluded. Each song has equal weight. A single reference gives no estimate of the range of acceptable choices.

| Whole-record descriptor | FX only | With backing moves | Songs closer |
| --- | ---: | ---: | ---: |
| 30–120 Hz power share, dB | 2.721 | 0.930 | 5/5 |
| 180–420 Hz power share, dB | 2.981 | 1.757 | 5/5 |
| 1.5–4.5 kHz power share, dB | 1.473 | 2.170 | 4/5 |
| 6–10 kHz power share, dB | 1.502 | 1.235 | 4/5 |
| Stereo mid power, percentage points | 3.857 | 4.620 | 4/5 |
| Sample crest, dB | 0.615 | 0.107 | 5/5 |
| 400 ms energy range, dB | 2.645 | 2.528 | 4/5 |
| Low-band movement, dB | 0.572 | 0.632 | 3/5 |
| High-band movement, dB | 1.660 | 0.817 | 5/5 |

The presence and center errors rose at the median even though four individual songs moved closer. In Thương Nhau Đến Thế the center mismatch grew from 0.57 to 4.62 percentage points, crossing the middle of the distribution. Increasing a centered kick and bass also changes normalized power elsewhere. Preserve the first take, check the stereo image and test a lighter bass ride on this song. Bass movement remains unresolved. The measurements cannot distinguish creativity from a change in timbre, source duration, codec or mastering.

## The written answer

The [original recording](https://www.nhaccuatui.com/song/JZsz0Q3XRCjh) is Chúc Phúc Cho Em by Minh Vương M4U. The comparison editions are [H2O Drill](https://www.nhaccuatui.com/song/eKRyC8JYZzdd) and [SUNRED](https://www.nhaccuatui.com/song/d1POkzzXOg3W). The singer's original duration is 277.562 s. The grid has possible missed beats and an extrapolated tail. All printed variants share those risks.

An automatic pass moved the swell at 159.228 s to 158.784 s and bypassed five cues. For the authored take we replaced three more sends with six short scored events. Eighteen notes draw on a stable vowel centered at 199.25 s, estimated at 391.2 Hz. Its first twelve harmonic coefficients drive new oscillators. The E–D gesture at 205.18 s grows to G–E–D at 216.57 s, rises to F#–E at 251.47 s, then resolves and expands in the space after 271.24 s. This interpretation of the modulation and the notes are [written for this song](write_answer.py). The tool supplies the instrument and timing information. It has not learned to compose equivalent answers for arbitrary songs.

The [session check](results/session.json) verifies additive stems, a phrase mute preserving old send automation and an alternative using procedural sounds for the same seven sample-dependent events. The first answer differs from its mute by −16.29 dB relative to the passage. The final echo differs by −1.31 dB against a sparse outro, making it worth checking for excessive prominence. The backing pass reduces eight of nine [whole-song discrepancies](results/worked-comparison.json). Bass-movement error increases by 0.42 dB. The resulting 24-bit stereo mix measures −15 LUFS and −4.4 dBTP. Its decoded samples agree with the rebuilt master to −132.22 dB relative RMS. Numerical fidelity here refers only to rebuilding our own session.

## Can a meter infer a listener's reverb judgment?

[De Man and Reiss, DAFx 2017](https://www.brechtdeman.com/publications/pdf/DAFx-17.pdf) used multiple engineers working with common musical material. We used the larger [recovered Mix Evaluation Dataset](https://rd-conx.github.io/med-web/) of 205 mixes across 20 works, already pinned in [the multi-mix research](../multimix/research.md). We separately tested directional tags, which indicate perceived excess or shortage. The archive contains other genres and people. It cannot label our V-pop mixes.

A comparison requires the same participant ID and song, a high tag on one mix and a low tag on another. We discard apparent self-annotations by normalized mix code and conflicting tags. Missing tags are missing data. Ties count one half. We average comparisons within a listener and work, then listeners within work, then works. The 95% intervals resample artist groups 5,000 times with seed 1209. Work and artist counts are small. These are exploratory comparisons with dependent pairs and no multiple-testing correction.

| Human annotation | Feature used to identify the high side | Pairs | Works | Directional agreement | Artist interval |
| --- | --- | ---: | ---: | ---: | ---: |
| Vocal reverb | Post-peak persistence | 81 | 11 | 49.7% | 30.3–70.3% |
| Vocal reverb | Side energy | 81 | 11 | 69.9% | 47.8–85.7% |
| Overall reverb | Post-peak persistence | 122 | 10 | 65.1% | 51.0–78.3% |
| Overall reverb | Side energy | 122 | 10 | 76.5% | 63.0–89.1% |
| Vocal level | Presence-band power | 176 | 15 | 67.3% | 47.8–82.5% |
| Vocal level | Mid energy | 176 | 15 | 54.9% | 39.5–70.3% |

Persistence measures 800–6,200 Hz energy 90–210 ms after strong peaks relative to the peak. Drums and held notes can produce the same reading. Side energy also reflects panning and stereo instruments. The agent should solo a return, mark the next consonant and try an actual mute. It should never set the vocal reverb time or level from these correlations alone.

## Research translated into controls

- [AudioLDM, Liu et al.](https://arxiv.org/abs/2301.12503) motivates text-conditioned sound proposals. We actually ran [AudioLDM small v2](https://huggingface.co/cvssp/audioldm-s-full-v2/tree/feeb3d14203495a4b6ac0893cbdedb2159b4819c) on CPU with six prompts, seeds 2471–2476, 24 steps, guidance 3 and three-second requests. Native 16 kHz audio is converted to 44.1 kHz for the project. Upsampling cannot recover absent high frequencies. The [bank receipt](results/bank.json) preserves prompts, crops, hashes and settings. Labels describe requested objects, unverified by a listening panel.
- [AudioGen](https://arxiv.org/abs/2209.15352), [AudioLDM 2](https://arxiv.org/abs/2308.05734) and [TangoFlux](https://arxiv.org/abs/2412.21037) offer other approaches to acoustic generation and prompt alignment. They were reviewed only. A prompt match cannot decide if an attack should follow a word. The sample swap holds the arrangement constant. The [earlier YuE analysis](../reconstruction/creative/models/README.md) remains relevant for longer structure and continuation.
- [DDSP, Engel et al.](https://arxiv.org/abs/2001.04643) motivates separate control of harmonic content and pitch. Here a direct spectral projection and oscillator bank give editable notes. There is no DDSP training run or cloned singing model.
- [Steinmetz, Bryan and Reiss](https://arxiv.org/abs/2207.08759) motivate explicit effect controls. [Martínez-Ramírez et al.](https://arxiv.org/abs/2208.11428) study effect normalization and expert evaluation for automatic mixing. Our implementation preserves intermediate audio, level matches alternative prints and isolates changes with mutes. It does not reproduce those trained systems.
- Following the [agent evaluation protocol](../agent_eval/README.md), source hashes and an initial proposal precede revision. The revision budget is one search over up to eight earlier positions per eligible cue. An independent measurement window, intentionally shifted energy, synthetic silence, anti-phase signals, changed audio, mismatched clocks and a matched-source mute challenge different parts of the workflow. A next release test needs unseen works, a frozen policy and real judgments.

## Definitions and listening controls

The guard uses 10 ms lead frames. The evaluation mask uses non-overlapping 40 ms center-vocal frames above 0.045 RMS. It is a different detector on the same stem and can share separation errors. Divide active-frame return power by all return power in 1.5–4.5 kHz. Circularly shifting this energy by half the median bar increased overlap in all nine cases. That is a timing sanity check. It is neither a newly rendered alternative nor a perceptual test. Guard change uses ten times the log ratio of guarded to unguarded shares. Arrival contrast compares 300 ms after the marked downbeat against the preceding cut window, then subtracts the earlier print's contrast. The true-peak gate is −1.2 dBTP and maximum delivery spread is 0.2 LU.

Whole-song band shares are relative to 30 Hz–10 kHz. Range is the 90th minus 10th percentile of 400 ms blocks above the peak block minus 40 dB. For motion, compute relative power in 35–120 Hz or 4–10 kHz over adjacent two-second blocks using 50 ms Hann spectra. Exclude transitions touching a block below median power minus 14 dB. Take the 90th percentile of absolute changes. Seconds avoid assuming identical tempos but do not align the same lyric.

The private deck has 14 pairs on four songs, including one identical control. MP3s were remeasured after encoding. The largest pair spread was 0.01 LU. Hidden labels, synchronized looping and local-only response export support review. The manifest is [archived separately](results/listening.json). No participant votes have been recorded. Browser decoding checks establish playback functionality only. There is no calibrated monitor, phone-speaker, expert panel or professional equivalence claim. Collect the same phrase judgments from listeners on a fresh set before changing defaults.

## Reproduce

Use the Python and FFmpeg setup in [the producer guide](../../references/producer.md). From the skill root, check frozen aggregates and run the synthetic controls without any downloads.

```sh
python bench/effects/verify.py
python bench/effects/test_effects.py
python bench/producer/test_producer.py
python bench/validate.py
```

For MED attribute replay use the pinned data.json described in the [multi-mix instructions](../multimix/README.md). The first command reads saved features. The optional second command checks all source hashes and recomputes features from local audio.

```sh
python bench/effects/attributes.py med-data.json --out replay
python bench/effects/attributes.py med-data.json --audio med --out recomputed
```

For an audio replay prepare a fresh WORK directory. Place each original-only brief under SESSIONS/CASE/brief.json, a complete printed edit under WORK/baselines/CASE and the exact supplied model bank under WORK/generated. Use the nine case IDs in results/songs.csv. MEDIA holds the matching edition MP3s named by their pinned ID. The skill archive excludes third-party recordings, private stems, responses and weights. The separate private Chúc Phúc Cho Em session can be reprinted on its own using its included instructions.

```sh
python bench/effects/replay.py "$SESSIONS" "$WORK"
python bench/effects/evaluate.py --sessions "$SESSIONS" --work "$WORK" --bank "$WORK/generated" --out "$WORK/results"
python bench/effects/reference.py "$WORK" "$MEDIA" "$WORK/results"
python bench/effects/balance.py "$WORK" "$WORK/results"
python bench/effects/check_session.py "$WORK" "$WORK/results/session.json"
python bench/effects/listening.py "$WORK" "$WORK/deck"
```

The pilot expects the archived timelines. For different material, use the general CLI and a new score. Keep local audio and output rights separate. The optional AudioLDM checkpoint is marked CC BY-NC-SA 4.0. The included research drums have separate noncommercial terms.

To rebuild the offline comparison of the twelve cuts and inspect the individual song differences, install the Python Markdown package and run the report builder with the archived generated bank.

```sh
python -m pip install Markdown
python bench/effects/report.py "$WORK/generated" "$WORK/study.html"
```
