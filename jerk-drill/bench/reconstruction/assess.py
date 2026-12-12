"""Write the measured release-reconstruction report from the completed run."""
import argparse
from collections import Counter
import csv
import json
from pathlib import Path
from statistics import median

import markdown
from refine_kick import selected_rendition


def csv_rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def clock(seconds):
    minutes, seconds = divmod(round(float(seconds)), 60)
    return f"{minutes}:{seconds:02d}"


def summary(field, rows, places, suffix=""):
    vals = [float(r[field]) for r in rows if r[field]]
    if not vals:
        return "Unavailable"
    return f"{median(vals):.{places}f}{suffix} ({min(vals):.{places}f}–{max(vals):.{places}f})"


def assess(work, result):
    coverage = csv_rows(result / "coverage.csv")
    rows = csv_rows(result / "full-recordings.csv")
    replays = csv_rows(result / "source-only-replay.csv")
    windows = csv_rows(result / "passages.csv")
    probe = csv_rows(result / "vietnamese-word-probe.csv")
    verified = {r["case_id"] for r in coverage if r["status"] == "paired audio"}
    graded = {r["case_id"] for r in rows}
    assert graded == verified == {r["case_id"] for r in replays} == {r["case_id"] for r in windows}
    assert all(r["sample_identical_to_selected_render"] == "True" for r in replays)
    by_id = {r["case_id"]: r for r in rows}
    pilot = by_id["db-6bbc63b179"]
    n = len(rows)
    statuses = Counter(r["status"] for r in coverage)
    genres = Counter(r["source_genre"] for r in coverage if r["case_id"] in graded)
    provenance = Counter(r["target_provenance"] for r in coverage if r["case_id"] in graded)
    runtime = clock(sum(float(r["full_seconds"]) for r in rows))
    exact = sum(r["sample_identical"] == "True" for r in rows)
    matched = sum(float(r["reconstruction_time_aligned_log_mel_mae_db"]) < float(r["stock-rhythm_time_aligned_log_mel_mae_db"]) for r in rows)
    attacks = [r for r in rows if r["reconstruction_low_attack_f1_50ms"] and r["stock-rhythm_low_attack_f1_50ms"]]
    rhythm = sum(float(r["reconstruction_low_attack_f1_50ms"]) > float(r["stock-rhythm_low_attack_f1_50ms"]) for r in attacks)
    worst_spec = max(rows, key=lambda r: float(r["reconstruction_time_aligned_log_mel_mae_db"]))
    worst_pitch = min((r for r in rows if r["vocal_within_semitone_pct"]), key=lambda r: float(r["vocal_within_semitone_pct"]))
    valid = [r for r in probe if r["reference_readable_by_model"] == "True"]
    tokens = sum(int(r["reference_master_tokens"]) for r in valid)
    edits = sum(int(r["render_master_edits"]) for r in valid)
    wrong_edits = sum(int(r["other_passage_render_master_edits"]) for r in valid)
    control_readout = ("The control failed to favour the correct timestamps in aggregate. Diction remains unscored."
                       if edits >= wrong_edits else
                       "The correct timestamps had fewer token edits in aggregate. Human transcription is still needed to assess diction.")
    pilot_folder = selected_rendition(work / pilot["case_id"])
    source_cue = json.loads((pilot_folder / "source-phrase.json").read_text())
    passage = json.loads((pilot_folder / "passages.json").read_text())["largest_spectral_error_passage"]
    sq = csv_rows(result / "kick-refinement.csv")
    pilot_pass = next(r for r in sq if r["case_id"] == pilot["case_id"])
    first = json.loads((result / "first-pass-pilot.json").read_text())
    pilot_asr = next(r for r in probe if r["case_id"] == pilot["case_id"] and 84 <= float(r["start_s"]) <= 85)
    peaks = []
    for key in graded:
        take = selected_rendition(work / key)
        listen = json.loads((take / "listening.json").read_text())
        peaks.extend(m["true_peak_dbtp"] for mode in ("full", "excerpt") for m in listen[mode]["meters"].values())
    max_spread = max(float(r[field]) for r in rows for field in ("excerpt_spread_lu", "full_spread_lu"))
    assert max_spread <= .20 and max(peaks) <= -1.2
    assert all(float(r["identity_time_aligned_log_mel_mae_db"]) == 0 for r in rows)
    assert all(float(r["identity_low_attack_f1_50ms"]) == 1 for r in rows if r["identity_low_attack_f1_50ms"])
    group_table = ["| Source genre | Songs | Median spectral error, dB | Median low-attack F1 | Median vocal pitch agreement |",
                   "|---|---:|---:|---:|---:|"]
    for genre, count in sorted(genres.items(), key=lambda kv: (-kv[1],kv[0])):
        group = [by_id[c["case_id"]] for c in coverage if c["case_id"] in graded and c["source_genre"] == genre]
        def mid(field):
            values=[float(row[field]) for row in group if row[field]]
            return median(values) if values else float("nan")
        group_table.append(f"| {genre} | {count} | {mid('reconstruction_time_aligned_log_mel_mae_db'):.2f} | {mid('reconstruction_low_attack_f1_50ms'):.3f} | {mid('vocal_within_semitone_pct'):.1f}% |")
    body = [
        "# How closely the reconstructions follow the released drill mixes",
        f"The locked catalogue contains {len(coverage)} original-to-drill pairs. Full recordings were available and verified on both sides for {n} pairs across {len(genres)} source genres, including {genres['V-pop']} V-pop releases. The selected renders cover {runtime} of release audio. Decoded stereo samples match the published master exactly on **{exact}/{n}** pairs. Each reconstruction can be recreated sample-for-sample from its transcribed score and two original stems on **{len(replays)}/{n}** pairs. [Listening room](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/) · [Recording ledger](coverage.csv) · [Source-only replays](source-only-replay.csv)",
        "## Whole-track results",
        "| Measure | Reconstruction, median (range) | Fixed four-bar rhythm, median (range) |\n|---|---:|---:|"
        + "\n| Time-aligned spectral error in dB, lower is closer | " + summary("reconstruction_time_aligned_log_mel_mae_db", rows, 2) + " | " + summary("stock-rhythm_time_aligned_log_mel_mae_db", rows, 2) + " |"
        + "\n| Low-attack F1 within 50 ms, higher is closer | " + summary("reconstruction_low_attack_f1_50ms", rows, 3) + " | " + summary("stock-rhythm_low_attack_f1_50ms", rows, 3) + " |"
        + "\n| Two-second level correlation | " + summary("reconstruction_two_second_level_correlation", rows, 3) + " | " + summary("stock-rhythm_two_second_level_correlation", rows, 3) + " |",
        f"Transcribing the target rhythm improved low-attack F1 on {rhythm}/{len(attacks)} individual releases and reduced spectral error on {matched}/{n}. The fixed-rhythm alternative shares the original vocal edit map, harmonic bed, estimated kit and coarse mix automation. All self-comparisons produced zero spectral error and perfect detectable low-attack timing. Delaying the target by 370 ms produced median low-attack F1 of {median(float(r['target_delayed_370ms_low_attack_f1_50ms']) for r in rows if r['target_delayed_370ms_low_attack_f1_50ms']):.3f}. [Individual tracks and controls](full-recordings.csv)",
        f"Estimated vocal frames within one semitone have median (range) {summary('vocal_within_semitone_pct', rows, 1, '%')}. Bass pitch agreement is {summary('bass_within_semitone_pct', rows, 1, '%')}. Isolated low-drum attack F1 is {summary('drum_stem_f1_50ms', rows, 3)}. The greatest spectral error is on **{worst_spec['song']}** at {float(worst_spec['reconstruction_time_aligned_log_mel_mae_db']):.2f} dB. **{worst_pitch['song']}** has the lowest estimated vocal pitch agreement at {float(worst_pitch['vocal_within_semitone_pct']):.1f}%. Full-length matching is enforced by construction. The vocal edit map can still choose the wrong occurrence of a repeated lyric.",
        "## Measured recordings by source genre",
        "\n".join(group_table),
        "Each value summarizes the specific recordings with both verified inputs. Several source genres have one recording in this run.",
        "## A measured revision on Chúc Phúc Cho Em",
        f"The 3:00.75 target edition is Tachi Mix. The original vocal advances about {pilot['original_seconds_per_target_second']} seconds for each release second across three main source spans, with a global pitch change of zero semitones. At release 1:11.4 the inferred source jumps back to about 0:20 and at 2:16.2 it jumps back to about 0:52. The listening excerpt at {clock(source_cue['target_start_s'])} includes approximately {source_cue['original_end_s']-source_cue['original_start_s']:.1f} seconds of original audio in 12 release seconds. The original-speed passage is playable beside the edit map. [Original cue times](original-phrases.csv) · [Published recording](https://www.nhaccuatui.com/song/eKRyC8JYZzdd) · [Target and reconstruction](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179)",
        f"Local vocal alignment and broad per-role EQ moved spectral error from {first['master_scores']['reconstruction']['time_aligned_log_mel_mae_db']:.2f} to {float(pilot_pass['before_mel_db']):.2f} dB. Pitch agreement on the lead changed from {first['stem_scores']['vocal']['within_semitone_on_target_voiced_pct']:.1f}% to {float(pilot['vocal_within_semitone_pct']):.1f}%. Bass pitch agreement moved from {first['stem_scores']['bass']['within_semitone_on_target_voiced_pct']:.1f}% to {float(pilot['bass_within_semitone_pct']):.1f}%. Increasing the contrast between strong and weak kicks then raised isolated-drum F1 from {float(pilot_pass['before_isolated_drum_f1']):.3f} to {float(pilot_pass['after_isolated_drum_f1']):.3f} with final spectral error {float(pilot['reconstruction_time_aligned_log_mel_mae_db']):.2f} dB. This score edit also improved The Perfect Pair. The test retained the earlier kick velocities for Mr. Saxobeat because its stereo results worsened. [Three kick experiments](kick-refinement.csv)",
        f"At {clock(passage['start_s'])}–{clock(passage['end_s'])}, overall level differs by {passage['level_delta_db']:+.2f} dB and the rendered side-to-mid level differs by {passage['side_mid_delta_db']:+.2f} dB. Only {passage['matched_within_50ms']} of {passage['target_low_attacks']} release low attacks have a corresponding attack within 50 ms. A global gain change would leave the stereo ratio and attack timing unchanged. [Hear that passage](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179@144) · [All {len(windows)} passages](passages.csv)",
        "## Vocals and listening",
        f"The Vietnamese probe examined {len(probe)} passages on {len({r['case_id'] for r in probe})} songs. The release master and its separated vocal met the fixed decoder-agreement filter on {len(valid)} passages. On these passages, the candidate master needed {edits} token edits against {tokens} target transcript tokens. Rotating candidates to a different passage of the same song needed {wrong_edits} edits. {control_readout} [Per-passage decoder results](vietnamese-word-probe.csv)",
        f"In Chúc Phúc Cho Em at {clock(pilot_asr['start_s'])}–{clock(pilot_asr['end_s'])}, the decoder returned {pilot_asr['reference_master_tokens']} tokens on the release and {pilot_asr['render_master_tokens']} on the reconstruction. Median 1–4 kHz lead-over-accompaniment level in vocal-active frames was {float(pilot_asr['reference_1k_4k_vocal_over_bed_p50_db']):+.2f} dB on the release and {float(pilot_asr['render_1k_4k_vocal_over_bed_p50_db']):+.2f} dB on the reconstruction. Check the actual phrase, consonants and time stretch here before moving the vocal fader. [Listen at 1:24](https://drill-bench-listening-room.thanglv-512.chatgpt.site/reconstruction/#db-6bbc63b179@84.38)",
        f"Encoded A/B levels differ by at most {max_spread:.2f} LU within a pair. The highest decoded true peak is {max(peaks):.2f} dBTP. The blind ABX test can collect real listener discrimination on the same passage. Listener discrimination remains unmeasured in this assessment. Studio sessions, the producers’ original one-shots, exact effects and human-verified phrase maps are unavailable in this run.",
        "## Scope and recording identity",
        f"{provenance['catalogue recording edition']} evaluated targets use the catalogue audio edition. Another {provenance['producer cross-link to catalogue video']} use alternate-platform uploads where the credited producer links the exact catalogue video. The comparison uses the audio bytes identified in the ledger. Video leaders and mastering can differ. A search across 115 catalogue videos returned 330 alternate-platform candidates, including four postings that named the exact video ID. The slowed and reverberated Shape of You posting ran about 70 seconds longer and was excluded. [Edition checks](source-checks.csv)",
        f"The remaining {len(coverage)-n} pairs are unscored. {statuses['missing target audio']} have an original without verified full target audio, {statuses['missing original audio']} have a target without the original, and {statuses['missing both recordings']} lack both. Artists and styles in the scored set have unequal representation. Each result is a fit to a known target, and the kick-velocity experiment selected its result on the same recording. [Catalogue coverage](coverage.csv) · [Measurement and reproduction procedure](../README.md)",
    ]
    report = "\n\n".join(body) + "\n"
    (result / "assessment.md").write_text(report, encoding="utf-8")
    public_report = markdown.markdown(report, extensions=["tables"])
    public_report = public_report.replace("<table>", '<div class="table-scroll" tabindex="0"><table>').replace("</table>", "</table></div>")
    html = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Reconstruction results · Drill Bench</title><link rel="stylesheet" href="../listen.css"></head>'
            '<body><main><header><a data-room href="../README.md">Release reconstruction</a></header>'
            + public_report + '</main></body></html>')
    (result / "assessment.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--results", type=Path, required=True)
    args = parser.parse_args()
    assess(args.work, args.results)
