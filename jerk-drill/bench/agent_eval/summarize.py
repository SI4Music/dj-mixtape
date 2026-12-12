"""Aggregate the frozen technical, reconstruction and open-ended tasks with their denominators."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from pathlib import Path

import numpy as np

from support import BENCH, PROTOCOL, catalogue, rows, write_json, write_rows
from summarize_votes import summarize as summarize_votes


def paired_bootstrap(cases, left, right):
    clusters=defaultdict(list)
    for r in cases:
        clusters[r["artist"]].append(int(r[left])-int(r[right]))
    groups=[v for _,v in sorted(clusters.items())]
    sums=np.array([sum(g) for g in groups]); sizes=np.array([len(g) for g in groups])
    rng=np.random.default_rng(PROTOCOL["seed"])
    draws=rng.integers(0,len(groups),(2000,len(groups)))
    sample=100*sums[draws].sum(1)/sizes[draws].sum(1)
    return {"artist_clusters":len(groups),"difference_pp":round(float(100*sums.sum()/sizes.sum()),2),
            "percentile95_pp":[round(float(x),2) for x in np.percentile(sample,[2.5,97.5])]}


def trial_stats(items):
    supported=[r for r in items if r["supported"]=="1"]
    outside=[r for r in items if r["supported"]=="0"]
    by_song=defaultdict(list)
    for r in supported:
        by_song[r["case_id"]].append(r)
    repeated=[v for v in by_song.values() if len(v)==2]
    return {"songs":len({r["case_id"] for r in items}),"episodes":len(items),"supported_episodes":len(supported),
        "scores":{k:sum(int(x[k]) for x in supported) for k in ("no_edit_pass","one_commit_pass","agent_pass","known_inverse_pass")},
        "both_supported_episodes_passed":sum(all(x["agent_pass"]=="1" for x in g) for g in repeated),
        "songs_with_two_supported_episodes":len(repeated),"outside_scope":len(outside),
        "correct_untouched_abstentions":sum(int(x["unsupported_untouched_abstention"]) for x in outside),
        "stop_counts":dict(Counter(r["stop"] for r in items)),
        "commits":sum(int(r["commits"]) for r in items),
        "inspections":sum(int(r["diagnostic_calls"]) for r in items),
        "compute_s_per_episode_median":round(float(np.median([float(r["wall_s"]) for r in items])),4)}


def listening_results(files):
    editions = defaultdict(list)
    for path in files:
        edition = json.loads(path.read_text(encoding="utf-8"))["edition"]
        editions[edition].append(path)

    def report(comparison, edition, exports):
        result = summarize_votes(BENCH / "corpus.csv", exports, comparison)
        total = next((row["songs"] for row in result["results"] if
                      row["group"] == "All cases" and row["dimension"] == "Overall preference"), 0)
        return {**result, "edition": edition, "songs_with_overall_preference": total,
                "overall_preference_status": "observed_on_rated_songs" if total else "unmeasured"}

    out = {}
    for comparison in ("agent-stock", "agent-release"):
        reports = [report(comparison, edition, paths) for edition, paths in sorted(editions.items())]
        if len(reports) > 1:
            out[comparison] = {"overall_preference_status": "reported_by_edition", "by_edition": reports}
        else:
            out[comparison] = reports[0] if reports else report(comparison, None, [])
    return out


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--results",type=Path,required=True)
    p.add_argument("--sessions", type=Path, nargs="+",
                   help="Complete set of exported listening sessions for this report, grouped by edition.")
    a=p.parse_args(); folder=a.results
    episodes=rows(folder/"recall.csv")
    hold=[r for r in episodes if r["split"]=="holdout" and r["supported"]=="1"]
    group_results={s:trial_stats([r for r in episodes if s=="all" or r["split"]==s]) for s in ("all","development","holdout")}
    decomp=rows(folder/"decomposition.csv"); align=rows(folder/"alignment-controls.csv")
    positive=[r for r in align if r["control"]=="inserted phrase"]
    negative=[r for r in align if r["control"]=="unrelated recording"]
    margins=[float(r["vocal_p10_error_db"]) for r in decomp if r.get("vocal_p10_error_db")]
    def median(values):
        return round(float(np.median(values)),4)
    open_mix=rows(folder/"creative-published.csv"); actions=rows(folder/"creative-actions.csv")
    signature = hashlib.sha256()
    for filename in ("creative-actions.csv", "creative-published.csv"):
        signature.update(hashlib.sha256((folder / filename).read_bytes()).digest())
    listening_inputs = signature.hexdigest()
    summary_path = folder / "summary.json"
    prior = json.loads(summary_path.read_text()) if summary_path.is_file() else {}
    if a.sessions is None and prior.get("listening_inputs_sha256") == listening_inputs:
        listening = prior["human_submissions"]
    else:
        listening = listening_results(a.sessions or [])
    music={}
    for metric in ("low_share_pct","vocal_p10_db","width_db"):
        diffs=[float(r["change_in_abs_error_"+metric]) for r in open_mix if r.get("change_in_abs_error_"+metric)!=""]
        music[metric]={"closer":sum(x<-.0001 for x in diffs),"further":sum(x>.0001 for x in diffs),
                       "equal_to_table_precision":sum(abs(x)<=.0001 for x in diffs),"median_change_in_absolute_error":median(diffs)}
    follow=rows(folder/"endpoint-replay.csv")
    eligibility={r["case_id"]:r for r in rows(BENCH/"results/coverage.csv")}
    cases=catalogue()
    ids={r["case_id"] for r in episodes}; opd={r["case_id"]:r for r in actions}
    known={r["case_id"] for r in decomp}; localize={r["case_id"] for r in align}
    cover=[]
    for c in cases:
        k=c["case_id"]
        cover.append({"case_id":k,"song":c["song"],"artist":c["primary_artist"],"genre":c["source_genre"],"split":c["split"],
              "original":c["original_url"],"drill":c["drill_url"],"source_render":eligibility[k]["render_status"],
              "recall_episodes":2 if k in ids else 0,"decomposition_control":int(k in known),"cue_control":int(k in localize),
              "creative_action":opd[k]["action"] if k in opd else "","published_comparison":int(any(x["case_id"]==k for x in open_mix))})
    write_rows(folder/"coverage.csv",cover)
    summary={"recall":group_results,"holdout_paired_artist_bootstrap":{other:paired_bootstrap(hold,"agent_pass",other)
             for other in ("no_edit_pass","one_commit_pass")},"decomposition":{"songs":len(decomp),
             "si_sdr_db_medians":{k:median([float(r[k+"_si_sdr_db"]) for r in decomp]) for k in ("vocal","bass","drums")},
             "vocal_p10_signed_bias_db":median(margins),"vocal_p10_median_abs_error_db":median(list(map(abs,margins))),
             "vocal_p10_within_2db":sum(abs(x)<=2 for x in margins),"onset_f1_median":median([float(r["onset_f1"]) for r in decomp])},
             "cue_checks":{"positive":len(positive),"localized_within_400ms":sum(int(r["localized_within_400_ms"]) for r in positive),
             "negative":len(negative),"false_positives":sum(int(r["false_positive"]) for r in negative)},
             "creative":{"actions":dict(Counter(r["action"] for r in actions)),"verified_outcomes":dict(Counter(r["stop"] for r in actions)),
             "provisional_published_pairs":len(open_mix),"reference_error":music},
             "full_duration_replay":{"originally_certified":sum(int(r["original_certified"]) for r in follow),
             "routed_to_review":sum(int(r["routed_to_review"]) for r in follow),
             "supported_failure_claims_before":sum(r["original_certified"]=="1" and r["grader_restoration_pass"]=="0" for r in follow),
             "supported_failure_claims_after":sum(r["replay_certified"]=="1" and r["grader_restoration_pass"]=="0" for r in follow),
             "passing_outputs_flagged":sum(r["routed_to_review"]=="1" and r["grader_restoration_pass"]=="1" for r in follow)},
             "listening_inputs_sha256":listening_inputs,"human_submissions":listening}
    control_file = folder / "kick-choice-control.csv"
    if control_file.is_file():
        control = rows(control_file)
        rendered = [r for r in control if r["placement"] in ("early", "late")]
        committed = [r for r in rendered if r["frozen_technical_decision"] == "committed"]
        summary["creative"]["kick_choice_control"] = {
            "cases_screened": len({r["case_id"] for r in control}),
            "cases_with_two_placements": len({r["case_id"] for r in rendered}),
            "renders": len(rendered), "technically_committed": len(committed),
            "committed_at_requested_slot": sum(r["meets_timing_brief"] == "1" for r in committed),
            "committed_at_other_slot": sum(r["meets_timing_brief"] == "0" for r in committed),
            "ambiguous_kick_stems": sum(r["decoded_slot"] == "ambiguous" for r in rendered),
        }
    write_json(summary_path,summary)


if __name__=="__main__":
    main()
