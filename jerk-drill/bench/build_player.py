"""Build the offline catalogue and blind player next to the local audition media."""
import argparse
import csv
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def build(corpus, session, coverage_out=None):
    with corpus.open() as file:
        cases = list(csv.DictReader(file))
    with (session / "runs.csv").open() as file:
        runs = {r["case_id"]:r for r in csv.DictReader(file)}
    for case in cases:
        case["rendered"] = runs[case["case_id"]]["render_status"] == "rendered"
    trials = json.loads((session/"trials.json").read_text())
    supplement = session/"pilot.json"
    if supplement.exists():
        trials.extend(json.loads(supplement.read_text()))
    for trial in trials:
        for key in ("source","left","right"):
            if not (session/trial[key]).is_file():
                raise FileNotFoundError(trial[key])
    identity = hashlib.sha256(corpus.read_bytes() + json.dumps(trials,sort_keys=True).encode()).hexdigest()
    data = json.dumps({"corpus":cases,"trials":trials,"edition":identity}, ensure_ascii=False).replace("<","\\u003c")
    template = (HERE/"listen.html.in").read_text()
    (session/"index.html").write_text(template.replace("__DATA__", data))
    if coverage_out:
        published = {t.get("case_id") or t["id"]:t["id"] for t in trials if t["kind"]=="Published drill vs harness"}
        lengths, full_audio = {}, set()
        lengths_file, audio_file = session/"release-lengths.csv", session/"full-pairs.csv"
        if lengths_file.is_file():
            with lengths_file.open() as f:
                lengths = {r["case_id"]:r["published_to_original_ratio"] for r in csv.DictReader(f)}
        if audio_file.is_file():
            with audio_file.open() as f:
                full_audio = {r["case_id"] for r in csv.DictReader(f)}
        with coverage_out.open("w",newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["case_id","song","source_artist","source_genre","drill_style","split","original_url",
                "drill_url","reach_metric","reach_value","reach_source","render_status","published_to_original_duration_ratio",
                "full_audio_pair","primary_comparison","published_listening_trial"])
            for case in cases:
                k = case["case_id"]
                writer.writerow([k,case["song"],case["primary_artist"],case["source_genre"],case["drill_style"],
                    case["split"],case["original_url"],case["drill_url"],case["reach_metric"],case["reach_value"],
                    case["reach_source"],runs[k]["render_status"],lengths.get(k,""),
                    ("yes" if k in full_audio else "no") if audio_file.is_file() else "",
                    runs[k].get("comparison",""),published.get(k,"")])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    p.add_argument("--session",type=Path,required=True)
    p.add_argument("--coverage-out",type=Path,help="Write one joined catalogue and measurement row per song")
    args=p.parse_args()
    build(args.corpus,args.session,args.coverage_out)
