"""Analyze, synthesize, grade and export each available original and target recording."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

from transcribe import analyze
from rebuild import rebuild
from grade import grade
from audition import prepare_listening
from waveform import waveform_check
from refine_kick import selected_rendition

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"agent_eval"))
from support import catalogue,rows,write_json,write_rows


def fingerprint(item,folder):
    signature=hashlib.sha256()
    for script in ("align.py","tone.py","transcribe.py","drum_roles.py","drum_roles.json","rebuild.py","grade.py","audition.py"):
        signature.update((HERE/script).read_bytes())
    signature.update((item["original"]["sha256"]+item["target"]["sha256"]).encode())
    grid=folder/"target/grid.json"
    if grid.is_file():signature.update(grid.read_bytes())
    direct=folder/"target/separated/drums.wav"
    if direct.is_file():
        with direct.open("rb") as file:
            signature.update(hashlib.file_digest(file,"sha256").digest())
    return signature.hexdigest()


def complete(folder, stamp):
    receipt=folder/"completed.json"
    outputs=["score.json","scores.json","listening.json","render/reconstruction.wav","render/stock-rhythm.wav"]
    outputs += [f"listening/{mode}/{role}.mp3" for mode in ("excerpt","full")
                for role in ("target","reconstruction")]
    return (receipt.is_file() and json.loads(receipt.read_text()).get("signature")==stamp and
            all((folder/path).is_file() for path in outputs))


def build_case(work, item, cue):
    folder=work/item["case_id"]
    stamp=fingerprint(item,folder)
    if complete(folder,stamp):
        return
    score=analyze(folder)
    rebuild(folder/"original/separated",score,folder/"render")
    grade(folder)
    write_json(folder/"listening.json",prepare_listening(folder,item,cue))
    write_json(folder/"completed.json",{"signature":stamp,"original_sha256":item["original"]["sha256"],
                         "target_sha256":item["target"]["sha256"]})
    print(f"Completed {item['song']}",flush=True)


def summarize(work,items,out):
    table=[]
    registered={row["case_id"]:row for row in catalogue()}
    for item in items:
        folder=work/item["case_id"]
        if not complete(folder,fingerprint(item,folder)):continue
        base=folder
        folder=selected_rendition(base)
        scores=json.loads((folder/"scores.json").read_text())
        score=json.loads((folder/"score.json").read_text())
        audio=json.loads((folder/"listening.json").read_text())
        check_path=folder/"waveform-check.json"
        wav=folder/"render/reconstruction.wav"
        if not check_path.is_file() or check_path.stat().st_mtime < wav.stat().st_mtime:
            write_json(check_path,waveform_check(folder/"target/source.wav",wav))
        sample_check=json.loads(check_path.read_text())
        metadata=registered[item["case_id"]]
        result={"case_id":item["case_id"],"song":item["song"],"source_genre":metadata["source_genre"],
                "catalogue_split":metadata["split"],"full_seconds":audio["duration_s"],
                "control_grid":(score.get("rhythm_grid") or {}).get("status","identity-no-grid" if score.get("schema",1)>=2 else "archive-148"),
                "kick_score":"increased velocity contrast" if folder!=base else "transcribed velocity",
                "pitch_shift_st":score["source_map"]["pitch_semitones"],
                "original_seconds_per_target_second":score["source_map"]["global_speed"],
                "source_spans":len(score["source_map"]["spans"]),"mapping_status":score["source_map"]["status"],
                "sample_identical":sample_check["sample_identical"],"gain_fitted_residual_db":sample_check["gain_fitted_residual_db"],
                "stereo_sample_correlation":sample_check["stereo_sample_correlation"],
                "excerpt_spread_lu":audio["excerpt"]["spread_lu"],"full_spread_lu":audio["full"]["spread_lu"]}
        for name,c in {**scores["master_scores"],**scores["controls"]}.items():
            for key,val in c.items():result[name+"_"+key]=val
        for name,stats in scores["stem_scores"].items():
            result[name+"_within_semitone_pct"]=stats["within_semitone_on_target_voiced_pct"] if stats else None
        if "drum_attacks" in scores:result["drum_stem_f1_50ms"]=scores["drum_attacks"]["f1"]
        table.append(result)
    if table:write_rows(out/"full-recordings.csv",table)
    return table


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work",type=Path,required=True);p.add_argument("--results",type=Path,required=True)
    p.add_argument("--ready-only",action="store_true",help="Process pairs whose two separation jobs are complete")
    p.add_argument("--case",action="append",default=[],help="Restrict rendering to listed catalogue cases")
    a=p.parse_args();items=json.loads((a.work/"manifest.json").read_text())
    if set(a.case)-{i["case_id"] for i in items}:raise ValueError("Selected case has no verified pair")
    cues={}
    for name in ("runs.csv","second-pass.csv"):
        for row in rows(HERE.parent/"results"/name):
            if row.get("cue_status")=="proposed":cues[row["case_id"]]=row
    for item in items:
        key=item["case_id"]
        if a.case and key not in a.case:continue
        ready=all((a.work/key/role/"separated/other.wav").is_file() for role in ("original","target"))
        if not ready and a.ready_only:continue
        if not ready:raise ValueError(f"Complete both separation jobs for {key} before reconstruction")
        build_case(a.work,item,cues.get(key))
    summarize(a.work,items,a.results)


if __name__=="__main__":
    main()
