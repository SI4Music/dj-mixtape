# Can a listener choose the better arrangement?

Drill Bench · Music, sound and choice · 12 December 2026

[Use the critic](../../references/taste.md) · [Replay the research](reproduce.md) · [Drill decisions](results/drill.csv)

## 1  An attractive excerpt can hide a weak song

**Start at 1:14 in Concrete Clock.** Two full-length rap performances follow the same 90 BPM brief. All three people in the published listening test gave S004 an overall 2/5 and S024 a 5/5. Both delivered all eight requested lines. S004 won the automated selection among seven candidates under the earlier two-family rule, a fitted mix ranker and the new short musicality model.

| Evidence | S004 | S024 |
|---|---:|---:|
| Human mean for structure, out of five | 1.00 | 4.33 |
| Human mean for sound, out of five | 2.33 | 5.00 |
| Audiobox content enjoyment, three crops | 7.835 | 7.395 |
| LAION musicality, three crops | 3.697 | 3.937 |
| Interior quiet span on the full stereo file | 80.7–85.3 s | None flagged |

The neural families disagree on this pair. The musicality estimate trained here also favors S004. Its largest positive term for S004 is short-term timbre change, contributing +0.470 in model units. That cue cannot tell whether a chorus develops. The longer scan singles out a 4.6-second pause that the agent can now question. A deliberate break may be right. We have no comments establishing why the listeners scored the performance that way.

**Evidence quality.** [Smith, Same-Brief, v1.0](https://doi.org/10.5281/zenodo.24384754) reports one submission per system and brief, 34 outputs for five briefs. Three lay raters in one shared session heard level-matched copies. Four briefs have sung or rapped words. The author discloses a commercial connection to a music generation platform. The group is small and judgments may be correlated. We used the published ratings, with no new panel.

**Transfer.** Within each rater and brief we excluded tied overall ratings and compared all remaining pairs. The earlier neural components averaged 57.7% agreement across briefs, the fitted mix model 49.1% and short instrumental musicality 24.8%. The short model ordered every decisive rap pair backwards. Removing the lowest mean-rated sample per brief reduces the earlier comparison to 40.8%. This is a diagnostic conditioned on human scores. The experiment omits the lead and grid checks used on our own sessions.

**Action.** Keep the established selector. Give the new estimator a narrower job. Find where the argument for a favorite breaks down, preserve a competing take and specify the next audible test. This research does not establish an improvement in listeners' enjoyment of drill arrangements.

## 2  Separate musicality from sound quality

[Huang et al., ICML 2025](https://arxiv.org/abs/2503.16669) asked for separate musicality and fidelity choices on pairs of generated instrumental clips. Participants did not see prompts. The authors used the data to compare systems. Our question concerns a single choice. We processed all twelve [MusicPrefs shards](https://huggingface.co/datasets/i-need-sleep/musicprefs) and matched both filenames, both systems and prompt hashes to 2,515 published rows. There are 120 prompts and nine worker codes. The release has five fewer labeled rows than the paper's design of 2,520.

**Audio.** The 5,040 files contain 1,440 clips lasting 5.11 seconds, 2,160 lasting 10.242 and 1,440 lasting 29.92. We use the central five seconds of every clip. This removes an explicit duration cue but sacrifices longer structure. We normalize mono RMS and measure twenty properties of attacks, recurrence, chroma, pitch concentration, spectral movement and balance. No model name, caption, absolute level, duration or voter ID enters the score.

**Decisions with ties.** We fit two independent regularized [Davidson models](https://doi.org/10.1080/01621459.1970.10481082) with a shared feature set. For each question the three possible results are A, tie and B. Training retains 466 musicality ties and 626 fidelity ties. Swapping sides reverses the preference margin and leaves tie probability unchanged. The two outputs can share biases. Neither estimates how a specific person feels.

| Musicality test | Decisions | Agreement | 95% prompt interval |
|---|---:|---:|---:|
| Hold out worker and prompt bucket | 2,049 | 64.6% | 62.2–66.9% |
| Also exclude both test systems | 2,049 | 63.1% | 60.6–65.5% |
| Strict split, human axes agree | 1,271 | 66.1% | 62.9–69.2% |
| Strict split, fidelity tied | 354 | 59.9% | 55.0–64.8% |
| Strict split, human axes conflict | 424 | 56.6% | 52.1–61.2% |

On the strict split, three-way log loss is 1.020 against 1.057 for a training-only tie-rate prior, with lower values better. The decisive fidelity test reaches 60.7% on 1,889 pairs. Rhythm and pitch alone yield 60.8% on musicality. Subtracting the predicted sound margin lowers overall musicality agreement to 54.1%. A disagreement between human axes cannot be known in advance.

**Comparison with the previous experiment.** On exactly 185 decisive pairs from the first shard, saved Audiobox enjoyment scores agree 65.9% of the time versus 58.4% for the strict new method. They heard different amounts of music. We corrected the previous replay helper so short inputs use their original unpadded duration. Six short clips then reproduced all four stored outputs to six decimals.

## 3  Does the result travel to new listeners?

[Kim et al., Music Arena](https://arxiv.org/abs/2507.20900) record live choices between systems for user requests. The question here is overall preference. Following the instrumental study, we froze its pair models and applied them to [public Arena recordings](https://huggingface.co/datasets/music-arena/music-arena-dataset). Each clip supplies three overlapping windows within its opening ten seconds. These are sensitivity checks on one performance.

**Sampling.** Across twelve public monthly releases we required both audio paths, durations of at least ten seconds, at least five logged seconds of listening per side and different system labels. We kept one record per case-insensitive trimmed prompt. From 2,425 eligible prompts we included all 334 with terms associated with rap, hip-hop, drill, trap, related styles or V-pop. We sampled 167 other vocal requests and 167 other instrumental requests in a fixed hash order. These are text strata. We did not verify the actual genre of each recording.

| Subset | Decisive choices | Agreement | 95% user interval |
|---|---:|---:|---:|
| All sampled requests | 502 | 53.4% | 48.7–57.7% |
| Related prompt terms | 269 | 58.0% | 52.0–63.1% |
| Remaining requests | 233 | 48.1% | 41.6–54.9% |
| At least ten seconds heard per side | 298 | 50.3% | 44.6–55.9% |
| Same direction in all three views | 367 | 53.4% | 47.0–59.3% |

The sample covers 376 pseudonyms. Of 668 responses, 63 were ties and 103 rejected both tracks. We keep these outcomes separate. The stricter listening-time subset changes the population. Playback logs cannot establish which precise seconds were heard. A user's intended prompt, language, lyrics and system identity can affect their choice. The estimator only receives sound.

**What confidence misses.** On the strict MusicPrefs split, a magnitude cutoff of 0.8 yields 72.9% agreement among 494 decisive calls. It makes 602 calls out of 2,515 including 108 human ties. On Arena, signed stability alone barely moves overall agreement. [Geifman and El-Yaniv](https://arxiv.org/abs/1705.08500) motivate reporting coverage with selective accuracy. [Guo et al.](https://arxiv.org/abs/1706.04599) distinguish confidence from correctness. Neither study establishes calibration for music. We make no claim of transferable confidence.

The musicality and fidelity predictors differ by just 0.6 percentage points on overall Arena agreement. The paired interval is −2.6 to +3.8 points. Restricting to related prompts gives +1.1 points with an interval of −3.7 to +5.9. Treat the two estimates as competing explanations of a passage.

## 4  Choose one mix or learn a person's taste

The [Mix Evaluation Dataset](https://rd-conx.github.io/med-web/) and [De Man and Reiss](https://www.brechtdeman.com/publications/pdf/DAFx-17.pdf) provide a closer test of choosing a mix of the same work. The recovered release has 205 mixes of 20 songs. We recovered 647 listener-by-song menus and 20,221 decisive comparisons derived from the ratings. A listener's choices within a menu are dependent. Each song receives equal weight after averaging its menus.

**A choice from a menu.** The earlier method combines the two neural families on a centered excerpt. The fitted mix ranker uses the nine neural outputs and twenty short descriptors. Each fit excludes the target artist and listener-code fold. A method's choice maximizes the sum of signed margins against all other available mixes. Human ties at the top count as hits. The random row averages all possible picks.

| Method | Pair agreement | Pick in human top set | Mean gap to best rating |
|---|---:|---:|---:|
| Uniform pick | 50.0% | 15.6% | 0.280 |
| Earlier neural comparison | 58.8% | 30.2% | 0.214 |
| Fitted mix ranker | 59.0% | 23.4% | 0.245 |
| Instrumental musicality | 56.7% | 18.5% | 0.247 |

A small pairwise advantage can coexist with a worse first choice. The estimated change in top hits for the fitted ranker is −6.8 percentage points. Its artist-block interval spans −19.0 to +0.9 points. The earlier model's two leading options contain a listener favorite in 43.9% of menus. Using the fitted mix ranker to suggest the second option gives 44.3%, versus 42.0% with a random second choice. Inclusion assumes an ideal final chooser. No automatic improvement is established.

**One person's earlier choices.** [Rentfrow et al.](https://doi.org/10.1037/a0022406) and [Greenberg et al.](https://doi.org/10.1371/journal.pone.0131151) study multiple dimensions of preference and differences within genres. We tested a narrower question. Can another ranking from a different artist by the same participant improve prediction? In 645 eligible target menus from 210 IDs, we transferred preference along acoustically similar pair differences. We also substituted another participant on the same source pairs.

| Information used | Target agreement | Other participant control |
|---|---:|---:|
| Earlier fixed method | 58.79% | — |
| One source comparison | 58.46% | 58.19% |
| Four comparisons | 58.66% | 58.56% |
| All common pairs in one source menu | 58.80% | 58.81% |

The source choice is simulated and need not predate the target. This simple adjustment gives little reason to request more unrelated feedback. Individual differences can still matter. A useful next test would ask which of two entrances serves the exact same lyric, then check a later occurrence within the same song.

## 5  Give the critic a way to be wrong

[Gao et al.](https://arxiv.org/abs/2210.10760) study overoptimization of imperfect reward models in a different domain. Here we can demonstrate the issue directly with sound. On 27 entries of nine existing vocal arrangements, looping the middle second five times or applying a 1.4 kHz low-pass raised both raw estimates every time. Neither manipulation rewrites a melody. Half gain changed neither estimate. Reversal raised the musicality score once.

**Challenge set.** We moved to 30 song excerpts over ten existing Flow performances. These development recordings share artists with the initial examples. The following checks vary the intervention. The review searches for waveform correlation of at least 0.96 at copy lags from 0.25 to 2.30 s, or high spectral coherence with a large change in frequency response. A positive result withholds the extra aesthetic comparison. This leaves the production decision intact.

| Changed excerpt | Cases | Higher raw musicality | Withheld |
|---|---:|---:|---:|
| Loops of 0.5, 1.25 or 2 seconds | 90 | 90 | 90 |
| Low-pass at 1, 2.4 or 3.6 kHz | 90 | 90 | 90 |
| Half gain | 30 | 0 | 30 as unchanged |
| Reversed audio | 30 | 0 | 0 |

No shortcut flags appeared in the 360 views of the 40 production contrasts. That is a small specificity check. An intentional stutter, a bandwidth-limited sound design or a deliberately empty verse can be valid. Reversal remains an unsolved control when it receives a high score.

**Back to the music.** We reopened 32 earlier prints across ten songs and 18 variations of nine of those songs. Of 40 comparisons against the selected print, 14 changed order with shifted windows and 15 put musicality and fidelity on opposite sides. These sets overlap. The 40 comparisons are model diagnostics. There are zero new drill listener votes.

- **Chúc Phúc Cho Em, 4:04.32.** The original neural comparison leans toward Suspension over Flow. At the last return the short musicality margin is −0.052 and the sound margin is +0.052. The pickup was intact. Test the missing downbeat separately.
- **Thành Đô, 2:40.24.** Lift leads Build on both short estimates around this return. Its average musicality direction survives a 1.5 s shift. The full-song activation still falls at the ending. Keep the option available.
- **Vết Thương, 1:15.55.** Check the first return in context. Lift versus Kinetic changes from −0.073 to +0.001 when shifting all three windows. The near-zero reversal gives no reliable lead.

**One real revision.** The score confirmed that the pickup remained. We restored only the kick at 4:03.600 in Suspension. All 2,176 earlier events remain intact. The 808 enters 729 ms later. Both masters measure −15.0 LUFS. The attack is detected at the intended sample time. The main estimate is −0.052 for restoration. The short musicality estimate is +0.031 and fidelity +0.034. These scales differ. Keep the earlier Suspension for this local test. The overall song decision remains Flow. See the [intervention](results/one/result.json).

The full stereo scan flags interior drops for inspection. The rule was added after examining Concrete Clock. It is a diagnostic, with no independent estimate of how often an artistic pause is mistaken for a fault.
