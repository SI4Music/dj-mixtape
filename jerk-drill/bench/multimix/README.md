# Drill Bench · One song, many mixes

[Open the interactive report](report.html) · [Research PDF](research.pdf) · [Research and design decisions](research.md) · [Coverage for every work](results/coverage.csv) · [All pair decisions](results/pairs.csv) · [Possible reposts](results/reposts.csv)

**Question.** When two producers reinterpret one song, which differences can we measure reliably without collecting new listener preferences? Compare the response to the uploads, identify the underlying music independently and challenge automatic judges against a separate, labelled listening archive. No single score combines these outcomes.

## Snapshot of 12 December 2026

| Level of evidence | Works | Interpretation |
| --- | ---: | --- |
| Original registry | 131 | One source work per row. Artist splits preserved. |
| At least two candidate video hits | 110 | Title matches include false positives. |
| At least two retained posts | 101 | 376 video IDs in total. Artist clues or manual metadata screening. |
| At least two provisional groups | 81 | Includes uncertain channel-only attributions. |
| At least two explicit credits or editions | 47 | 11 source genres. Separate mixes remain provisional until audio is checked. |
| At least two such groups with usable counts | 42 | 129 descriptive pairs, including different styles and release periods. |
| At least one matched comparison | 3 | Four pairs. Two are labelled jerk drill and both belong to one song. |
| Same displayed channel among matched pairs | 1 | One pair. A displayed name alone cannot authenticate the channel ID. |
| YouTube editions verified on audio | 0 | No audio scores assigned to YouTube posts. |

The original catalogue was selected for reach or chart placement. This extension has a discovery target of over 100 works. It does not establish 100 independent or verified remix comparisons. Thresholds, subgroup rules and manual labels were developed during this pilot. Treat it as exploratory. A confirmatory evaluation needs a new locked sample.

### Start with three uploads of Thương Nhau Đến Thế

| Version | Posted | Duration | Reported views | Reported likes | Likes per 1,000 views |
| --- | --- | ---: | ---: | ---: | ---: |
| [Vuz2K6](https://www.youtube.com/watch?v=tBH7qO1Vzag) | 3 Oct 2026 | 183 s | 75,487 | 194 | 2.57 |
| [Neyun](https://www.youtube.com/watch?v=GlvtethYmlE) | 9 Oct 2026 | 149 s | 26,938 | 62 | 2.30 |
| [Young Tachi](https://www.youtube.com/watch?v=vHLNMs9G-j8) | 25 Sep 2026 | 202 s | 10,625,660 | 20,465 | 1.93 |

Counts via [Return YouTube Dislike](https://returnyoutubedislike.com/). The two Gia Huy Topic posts are six days apart. Their reach differs by 2.80 times and their response rates by 1.12 times. Young Tachi has much greater reach on another channel. The labels are evidence about different production credits. A difference in editing, audience selection or distribution can also affect the numbers. Never declare an artistic winner from this table.

The negative control uses possible reuploads. [Hoàng Khang Topic](https://www.youtube.com/watch?v=ft4XPmY8Wac) and [DJ AM OFFICIAL](https://www.youtube.com/watch?v=0kj8pJ8q7dg) both name Lil Bị and last 193 seconds. They were uploaded on consecutive days and had 1.80 and 6.97 likes per thousand views at capture. Their audio equivalence is unverified. Across eight matched possible reuploads, median within-pair reach differed by 31.26 times. That large difference makes reach unsafe as an automatic music reward.

## How to read a pair

1. Use the work ID for the composition. Keep the vocal take unverified until aligned recordings establish the same performance. A reused performance with a new beat is a different arrangement. A mastering change, video edit, reupload or lyric version may retain the same underlying arrangement.
2. Resolve producer and version credits before comparing statistics. Use the exact title, an indexed distribution line, first-person production credit, original catalogue or explicit edition label. A channel-only clue is exploratory. Similar lengths and credits justify a potential repost flag only. The pilot used one metadata pass with access to some counts. A future blind audit should use two independent annotators and adjudicate disagreements before counts are opened.
3. Choose one upload per work, credit and style group, preferring explicit evidence, then Topic, then known and earlier publication dates, then video ID. A group may contain edits and possible repeats. Never choose its most popular post by inspection. Compute every unordered combination of representatives within each work. Exclude unresolved credits from pair outputs. Put all comparisons within a group in a separate control table.
4. Retain raw views and likes in the snapshot. The rate is 1,000 × likes / views. Mark failed, deleted, nonpositive or inconsistent counts unavailable. The provider returned zero likes on 38 posts, including seven with zero views. A genuine zero may be discarded by this conservative policy. This is a ratio of two third-party counts. Replays, hidden counts, caching and platform rules invalidate binomial interpretations. Do not compute an individual preference probability or confidence interval from it.
5. Matching here requires two credited editions, the same style label without conflicting style tags, positive rates, at least 1,000 views each, known dates, both at least 28 days old, publication dates within 30 days, age ratio at most 1.5 and longer-to-shorter duration ratio at most 1.30. Compare the same display name separately. The repost control instead requires the same credit group, different channel names and durations within two seconds. These cutoffs are design decisions. Broad drill can hide substyles, release clocks are approximate and exposure remains uncontrolled.
6. In the results table, a reversal means higher reach and lower response or vice versa. Ignore ties and missing directions. Average reversal indicators within each song, then across songs. For magnitude use larger over smaller, then the median per song and median across songs with directional pairs. See [sensitivity results](results/summary.json) for minimum 20 likes, no anchor, same display name and jerk-only restrictions. Avoid pooling all pairs as independent trials. Comparisons may share uploads, songs and producers.

## Files and reproduction

The offline report needs only a browser and JavaScript. Outbound links open the original services. Playback there is neither blind nor level matched. The scripts operate from this directory with Python 3.11 or newer. Replaying the public counts and the tests uses only the standard library.

~~~sh
python compare.py --out replay
python -m unittest -v test_bench
~~~

The registry in [data/work.csv](data/work.csv) projects the original catalogue with SHA-256 `0eceed9a4178aac3883a90c37150c212bb18ca458fa8958a46acb5f1f265b5d2`. [Query log](data/queries.csv) records 274 video-index searches, their URLs and exclusions. For 131 works the first search used song, primary artist and “drill remix”, omitting the artist on V-pop. For 65 non-V-pop cases with fewer than three initial artist-token matches the follow-up used song and “drill remix”, plus a separate song, artist and “drill” query. The last query also ran on 13 V-pop works without the artist. Broad exploratory queries outside these rounds are excluded. The index returned 5,169 YouTube hits before filtering and deduplication. They are search occurrences, including repeats.

[Discovery](data/discovery.csv) contains the candidate metadata, index rank, original displayed date, source round and selection. Normalize accents and punctuation, check song and drill tokens, prefer artist evidence and exclude short clips, tutorials, covers, sped edits, type beats and obvious format collisions. Indexed candidates run from 90 to 480 seconds. Merge the original YouTube anchor if eligible, keeping unknown duration explicitly missing. Use the anchor first, then artist clues and round order, capping at six per work or twelve for V-pop. [Credit notes](data/credits.csv) disambiguate selected candidates using titles and indexed metadata. They include weaker channel clues to audit errors. Reviewed song-only matches can supplement an abbreviated artist credit. A snippet can contain unrelated video suggestions. Never infer exact recording identity from search results. Reproduction starts with frozen metadata because the search index changes.

[Count observations](data/snapshot.csv) retain source URL, video ID and collection time from [Return YouTube Dislike](https://returnyoutubedislike.com/), used under its [attribution and request limits](https://returnyoutubedislike.com/docs/usage-rights). The capture timestamp is when the service was queried. It does not indicate the provider's cache age. The Japanese video index supplied the displayed upload dates. Relative dates and catalogue-only dates remain unknown. YouTube watch pages, official owner analytics, impression data and audience retention were not available in this run. No dislikes, individual accounts or comments enter the benchmark.

A prospective replay can use the following commands. Each fetch makes one request per retained ID and stops on access denial or throttling. Use a new output path. Recollect 28 days after the first capture for a common future window. The interval tool abstains outside 28 ± 0.5 days, for insufficient growth or inconsistent counters. A net like change may include responses to earlier views. This measures changes over a shared calendar interval. Initial 28-day performance would need measurements at a common age after each publication. The current pilot has only one observation day and no future collection is scheduled.

~~~sh
python snapshot.py fetch another-day.csv
python compare.py --snapshot another-day.csv --out another-day
python snapshot.py delta data/snapshot.csv another-day.csv growth.csv
~~~

### External listening benchmark

See [research.md](research.md) for the study design, citations, exclusions, weights, statistical assumptions and results. [MED features](data/med-features.csv) cover the 205 rated MP3s. [Song results](results/med-song.csv) and the [evaluation receipt](results/med.json) are aggregated. Individual ratings, comments and audio stay outside this package. To rerun the human comparison, install NumPy, SciPy and SoundFile, fetch the [pinned evaluation archive](https://raw.githubusercontent.com/rd-conx/med-web/7fe67aea18128d0b9beac79bb017ab1f0125192a/data.json) as `med-data.json` and run the following. The archive digest is checked.

~~~sh
python human.py med-data.json --out replay
~~~

To recompute features with authorized local files, use the [MED audio mirror](https://huggingface.co/datasets/sparrowreivun/Mix-Evaluation-Dataset-2.0/tree/3bf0796b8636b1aed41ff5a2ca9630168fb69e7b/MixEvaluation/audio) arranged as `med/<song_id>/<audio filename>.mp3`. Follow the archive's audio path for seven Robot entries named Mixgenius. The missing [NoPrize Robot](https://rd-conx.github.io/med-web/songs/NoPrize/mixes/Robot/Robot.mp3) comes from the companion archive. Ignore unlabelled additional files. Verify SHA-256 values in the feature table. Respect each recording's terms. Audio and rating archives are independent of the YouTube collection.

~~~sh
python acoustic.py med med --ratings med-data.json --out replay
python human.py med-data.json --features replay/med-features.csv --out replay
~~~

### Audio identity and edition analysis

[Edition inventory](data/editions.csv) contains 24 public NhacCuaTui candidates, 23 accessible full tracks across 10 works. Seven works have several measured versions. The inventory used song, artist and drill tokens with explicit beat, cover and speed titles excluded. [Original inventory](data/originals.csv) records eight available sources from ten eligible Vietnamese original pages on that service. An unavailable download stays unavailable. Check release rights before obtaining or reusing media. [Edition results](results/editions.csv) preserve checksums. Their data never join to YouTube counts through title, duration or credit.

Use stereo MP3s named by edition ID and original ID. The optional extraction used FFmpeg 7.1.5, NumPy 2.5.3, SciPy 1.18.1, SoundFile 0.13.1 and librosa 0.11.0. Rebuilding the report additionally uses Python Markdown. The full skill contains the Beat This! grid runner under `bench/reconstruction/creative/analysis/beat_grid.py`. [Grid receipt](data/beat-receipt.json) includes the small0 model hash, recording hashes and summary. Give the runner one `--recording ID PATH` per MP3 when recomputing. The [upstream model](https://github.com/CPJKU/beat_this) can return half-time or double-time. No manual beat correction is implied.

~~~sh
python acoustic.py editions audio --out replay
python identify.py originals audio --out replay
python report.py
~~~

Loudness, range and true peak use FFmpeg's EBU R128 meter. The feature extractor measures stereo mid energy as a fraction of total power, 90th minus 10th percentiles of nonoverlapping 400 ms levels within 40 dB of the loudest frame, and sample crest over whole-file RMS. Band power uses nonoverlapping 4,096-sample Hann windows and both channels relative to 30 Hz–10 kHz. The four bands are 30–120, 180–420, 1,500–4,500 and 6,000–10,000 Hz. These are whole-mix measurements. For example, the Vux, PTbis and Lil Bị editions of *Vết Thương* measure −11.3, −12.2 and −8.5 LUFS-I. The 3.7 LU spread alone warrants matching gain before audition. Presence-band energy includes instruments and cannot isolate vocal intelligibility.

The retrieval script uses 22.05 kHz mono audio and six octaves of CENS chroma from C2. It centres and normalizes each frame, then compares half-second samples over 12-second windows. Original starts are spaced by 0.5 s and query starts by six seconds. For each of 12 transpositions and nine fixed speed ratios from 0.75 to 1.55, take each window's maximum dot-product similarity across original positions and the median across query windows. Rank originals by their best median. [All 120 scores](results/retrieval-scores.csv) include suggested cue locations, speed and key offset. Independent local maxima need not preserve phrase order. They require an editorial check. [Ranks](results/retrieval.csv) preserve mistakes and [the receipt](results/retrieval.json) records the shuffled control. This is a small in-domain diagnostic.

### Using this in a production session

Name the arrangement question before opening the data. For a source-only task freeze the draft before exposing benchmarks. Inspect the same pickup, dense lyric and final return in two relevant versions. Log an observation, a proposed edit and a falsifiable failure condition. Print a single-change alternative and a control, match integrated loudness with constant gain to within 0.2 LU, and keep true peaks at or below −1.2 dBTP. Judge release fidelity only against its named recording. Preserve competing artistic choices when the task is creative. Record missing listening evidence as unknown. Do not optimize the generator for likes per thousand, a louder master or the MED model.
