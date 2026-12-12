"""Summarize submitted same-phrase listening preferences, with one contribution per song."""
import argparse
from collections import Counter, defaultdict
import csv
import json
from pathlib import Path

HERE=Path(__file__).resolve().parent
DIMS=("Song identity","Drill pocket","Vocal integration","Low end","Arrangement and transitions","Overall preference")
COMPARISONS={
    "published":("Published drill vs harness","Frozen harness","Published drill mix","harness majority","reference majority"),
    "agent-stock":("Agent vs unchanged harness","Mix agent","Unchanged harness","agent majority","unchanged majority"),
    "agent-release":("Agent vs published drill","Mix agent","Published drill mix","agent majority","reference majority"),
}


def summarize(corpus, files, comparison="published"):
    kind,left,right,left_result,right_result=COMPARISONS[comparison]
    with corpus.open() as f:
        rows={r["case_id"]:r for r in csv.DictReader(f)}
    # A later export of an existing session supersedes the earlier copy.
    sessions={}
    for path in files:
        record=json.loads(path.read_text())
        key=(record["edition"],record["session_id"])
        if key not in sessions or record["exported_at"]>sessions[key]["exported_at"]:
            sessions[key]=record
    votes=defaultdict(list)
    exclusions=Counter()
    for session in sessions.values():
        participant=session.get("listener","").strip().casefold() or session["session_id"]
        for trial in session["observations"]:
            case=trial.get("case_id",trial["id"])
            if case not in rows or trial["kind"]!=kind:
                exclusions["other comparison"]+=1
                continue
            if trial["alignment"]!="Same phrase":
                exclusions["phrase unconfirmed"]+=1
                continue
            if not trial.get("revealed") or not trial.get("labels"):
                exclusions["uncommitted trial"]+=1
                continue
            if set(trial["labels"].values())!={left,right}:
                exclusions["unknown pair identities"]+=1
                continue
            for dimension in DIMS:
                if dimension not in trial.get("dimensions",DIMS):
                    continue
                score=trial["scores"].get(dimension)
                if score in ("A","B"):
                    score=trial["labels"][score]
                if score in (left,right,"Tie"):
                    votes[(case,participant,dimension)].append(score)
                elif score=="Cannot judge":
                    exclusions["undecided dimension"]+=1

    def majority(observations):
        counts=Counter(observations)
        if counts[left]>len(observations)/2:
            return left_result
        if counts[right]>len(observations)/2:
            return right_result
        return "tie or split"

    by_song=defaultdict(list)
    for (case,person,dimension),values in votes.items():
        label=majority(values)
        by_song[(case,dimension)].append({left_result:left,right_result:right,"tie or split":"Tie"}[label])
    groups=defaultdict(Counter)
    for (case,dimension),values in by_song.items():
        row=rows[case]
        for group in ("All cases","Source genre / "+row["source_genre"],"Target / "+row["drill_style"],
                      "Split / "+row["split"]):
            groups[(group,dimension)][majority(values)]+=1
    return {"sessions":len(sessions),"songs_with_eligible_votes":len({k[0] for k in by_song}),
            "exclusions":dict(exclusions),"results":[{"group":g,"dimension":d,"songs":sum(cs.values()),**cs}
            for (g,d),cs in sorted(groups.items())]}


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("sessions",type=Path,nargs="*")
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    p.add_argument("--comparison",choices=COMPARISONS,default="published")
    args=p.parse_args()
    print(json.dumps(summarize(args.corpus,args.sessions,args.comparison),indent=2))
