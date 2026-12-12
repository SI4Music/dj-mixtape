"""Build an offline full-track comparison pack or a small static listening room."""
import argparse
import csv
import filecmp
import json
from pathlib import Path
import shutil
import tempfile
import zipfile
from refine_kick import selected_rendition
from source_phrase import source_position

HERE=Path(__file__).resolve().parent


def build(work, results, out, player_helper, web, full_case, preferred, archive, all_full=False, skill_archive=None):
    with (results/"full-recordings.csv").open() as f:graded={r["case_id"]:r for r in csv.DictReader(f)}
    with (results/"coverage.csv").open() as f:coverage=list(csv.DictReader(f))
    source_credit={r["case_id"]:r.get("listed_drill_uploader","") for r in coverage}
    catalog=json.loads((work/"manifest.json").read_text())
    catalog.sort(key=lambda i:(i["case_id"]!=preferred,i["song"].casefold()))
    out.mkdir(parents=True,exist_ok=True);songs=[];files=[]
    def copy(source,relative):
        dest=out/relative;dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.is_file() or not filecmp.cmp(source,dest,shallow=False):
            shutil.copy2(source,dest)
        files.append(dest)
    for item in catalog:
        key=item["case_id"];folder=work/key
        if key not in graded:continue
        folder=selected_rendition(folder)
        listen=json.loads((folder/"listening.json").read_text())
        full=not web or all_full or key in full_case
        measurements=graded[key]
        score=json.loads((folder/"score.json").read_text())
        source_map=score["source_map"]
        spans=[[s["at_s"],s["end_s"],source_position(s,s["at_s"]),source_position(s,s["end_s"])]
               for s in source_map["spans"]]
        passages_path=folder/"passages.json"
        worst=json.loads(passages_path.read_text())["largest_spectral_error_passage"] if passages_path.exists() else None
        source_path=folder/"source-phrase.json"
        source_info=json.loads(source_path.read_text()) if source_path.exists() else None
        source_audio=folder/"listening/source-phrase.mp3"
        if not source_audio.is_file() or not source_info or source_info.get("status")=="unresolved":
            source_info=None
        else:
            copy(source_audio,Path("audio")/key/"original.mp3")
        songs.append({**{k:listen[k] for k in ("case_id","song","artist","original_url","target_media_url",
                       "release_url","target_edition","duration_s","cue_s","excerpt_s")},"full":full,"upload_credit":source_credit[key],
                      "mel_db":measurements["reconstruction_time_aligned_log_mel_mae_db"],
                      "attack_f1":measurements["reconstruction_low_attack_f1_50ms"],
                      "vocal_pct":measurements["vocal_within_semitone_pct"],"error_passage":worst,
                      "speed":source_map["global_speed"],"pitch":source_map["pitch_semitones"],"spans":spans,
                      "hits":{name:len(events) for name,events in score["drums"].items()},"bass_notes":len(score["bass_notes"]),
                      "original_phrase":source_info})
        for mode in (["excerpt","full"] if full else ["excerpt"]):
            for role in ("target","reconstruction"):
                rel=Path(mode)/(role+".mp3")
                copy(folder/"listening"/rel,Path("audio")/key/rel)
        copy(folder/"score.json",Path("scores")/key/"arrangement.json")
        if not web:
            copy(folder/"scores.json",Path("scores")/key/"measurements.json")
            copy(folder/"waveform-check.json",Path("scores")/key/"waveform-check.json")
    if not songs:raise ValueError("No completed recordings to package")
    reports=["coverage.csv","full-recordings.csv"]
    for name in ("passages.csv","original-phrases.csv","kick-refinement.csv","source-only-replay.csv","vietnamese-word-probe.csv",
                 "source-checks.csv","assessment.html","assessment.md","first-pass-pilot.json","replay.json"):
        if (results/name).is_file():reports.append(name)
    for name in reports:
        if name=="assessment.html":
            html=(results/name).read_text().replace('data-room href="../README.md"','href="index.html"')
            html=html.replace('href="../README.md"','href="procedure.md"').replace('href="../listen.css"','href="listen.css"')
            (out/name).write_text(html);files.append(out/name)
        else:copy(results/name,name)
    if skill_archive:copy(skill_archive,"jerk-drill.zip")
    copy(player_helper,"recordings.js")
    for name in ("abx.js","listen.css"):copy(HERE/name,name)
    document=out/"procedure.md"
    document.write_text((HERE/"README.md").read_text().replace("](results/","]("));files.append(document)
    data=json.dumps({"songs":songs,"corpus":len(coverage),"has_report":"assessment.html" in reports,
                     "has_skill":bool(skill_archive)},ensure_ascii=False,separators=(",",":")).replace("</","<\\/")
    home='<a href="../">Drill Bench</a>' if web else '<strong>Drill Bench</strong>'
    page=(HERE/"listen.html.in").read_text().replace("__HOME__",home).replace("__DATA__",data)
    layer_link='<p><a href="layers/">Compare arrangement and effects</a></p>' if (out/"layers/index.html").is_file() else ""
    page=page.replace("__LAYERS_LINK__",layer_link)
    research_link='<p><a href="research/index.html">Kick and 808 research and listening</a></p>' if (out/"research/index.html").is_file() else ""
    page=page.replace("__RESEARCH_LINK__",research_link)
    (out/"index.html").write_text(page);files.append(out/"index.html")
    trial_data={"songs":[{k:s[k] for k in ("case_id","song","artist","cue_s","excerpt_s")} for s in songs]}
    test=(HERE/"abx.html.in").read_text().replace("__DATA__",json.dumps(trial_data,ensure_ascii=False).replace("</","<\\/"))
    (out/"abx.html").write_text(test);files.append(out/"abx.html")
    if archive:
        archive.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
            staged=Path(tmp)/"listening.zip"
            with zipfile.ZipFile(staged,"w") as z:
                for path in files:z.write(path,path.relative_to(out),compress_type=zipfile.ZIP_STORED if path.suffix==".mp3" else zipfile.ZIP_DEFLATED)
            staged.replace(archive)
    print(f"{len(songs)} paired listening entries, {sum(s['full'] for s in songs)} with full-track playback")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    for name in ("work","results","out"):parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--player-helper",type=Path,default=HERE/"recordings.js")
    parser.add_argument("--web",action="store_true");parser.add_argument("--full-case",action="append",default=[])
    parser.add_argument("--all-full",action="store_true",help="Publish both full recordings for every completed case")
    parser.add_argument("--skill-archive",type=Path,help="Include a downloadable copy of the English production skill")
    parser.add_argument("--preferred",default="db-6bbc63b179");parser.add_argument("--archive",type=Path)
    a=parser.parse_args()
    build(a.work,a.results,a.out,a.player_helper,a.web,a.full_case,a.preferred,a.archive,a.all_full,a.skill_archive)
