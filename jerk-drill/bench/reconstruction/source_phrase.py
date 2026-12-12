"""Export the corresponding original passage at its original speed and pitch."""
import argparse
from bisect import bisect_left
import csv
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile

from refine_kick import selected_rendition


def source_position(span, target_time):
    position=span["original_s"]+(target_time-span["at_s"])*span["original_seconds_per_target_second"]
    anchors=span.get("offset_anchors",[])
    if not anchors:return round(position,2)
    i=bisect_left([a[0] for a in anchors],target_time)
    if i==0:return round(position+anchors[0][1],2)
    if i==len(anchors):return round(position+anchors[-1][1],2)
    (t0,d0),(t1,d1)=anchors[i-1:i+1]
    return round(position+d0+(d1-d0)*(target_time-t0)/(t1-t0),2)


def matched_phrase(work, item):
    from audition import measure, slice_wav

    base = work / item["case_id"]
    take = selected_rendition(base)
    score_path = take / "score.json"
    score = json.loads(score_path.read_text())
    listen = json.loads((take / "listening.json").read_text())
    dst = take / "listening/source-phrase.mp3"
    receipt = take / "source-phrase.json"
    signature = hashlib.sha256(score_path.read_bytes()).hexdigest()
    if receipt.exists() and dst.exists():
        saved = json.loads(receipt.read_text())
        if saved["score_sha256"] == signature and saved["excerpt_cue_s"] == listen["cue_s"]:
            if "status" not in saved:
                saved["status"]="estimated"
                receipt.write_text(json.dumps(saved,ensure_ascii=False,indent=2)+"\n")
            return saved

    start, end = listen["cue_s"], listen["cue_s"] + listen["excerpt_s"]
    spans = score["source_map"]["spans"]
    choices=[]
    for span in spans:
        lo,hi=max(start,span["at_s"]),min(end,span["end_s"])
        if hi<=lo:continue
        first=max(0,source_position(span,lo))
        last=min(item["original"]["duration_s"],source_position(span,hi))
        if last-first>=1:choices.append((hi-lo,lo,hi,first,last))
    if not choices:
        info={"case_id":item["case_id"],"song":item["song"],"excerpt_cue_s":start,"status":"unresolved",
              "score_sha256":signature}
        receipt.write_text(json.dumps(info,ensure_ascii=False,indent=2)+"\n")
        return info
    _,lo,hi,origin_start,origin_end=max(choices)
    with tempfile.TemporaryDirectory(dir=dst.parent) as temp:
        wav = Path(temp)/"original.wav"
        mp3 = Path(temp)/"original.mp3"
        slice_wav(base / "original/source.wav", origin_start, origin_end-origin_start, wav)
        meter = measure(wav)
        target_lufs = listen["excerpt"]["meters"]["target"]["lufs_i"]
        goal = min(target_lufs, meter["lufs_i"] - meter["true_peak_dbtp"] - 1.9)
        gain = goal - meter["lufs_i"]
        for _ in range(4):
            subprocess.run(["ffmpeg","-nostdin","-v","error","-y","-i",str(wav),"-map_metadata","-1",
                            "-af",f"volume={gain:.5f}dB","-c:a","libmp3lame","-b:a","160k",str(mp3)],check=True)
            measured = measure(mp3)
            if measured["true_peak_dbtp"] > -1.2:
                goal -= measured["true_peak_dbtp"] + 1.8
            error = goal - measured["lufs_i"]
            if abs(error) <= .10 and measured["true_peak_dbtp"] <= -1.2:
                break
            gain += error
        else:
            raise ValueError("Original listening cue failed level verification")
        mp3.replace(dst)
    info = {"case_id": item["case_id"], "song": item["song"], "excerpt_cue_s": listen["cue_s"],"status":"estimated",
            "target_start_s": round(lo,2), "target_end_s": round(hi,2),
            "original_start_s": origin_start, "original_end_s": origin_end, "original_lufs": measured["lufs_i"],
            "target_excerpt_lufs": target_lufs, "original_true_peak_dbtp": measured["true_peak_dbtp"], "score_sha256": signature}
    receipt.write_text(json.dumps(info, ensure_ascii=False, indent=2)+"\n")
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("work", "results"):
        parser.add_argument("--"+name,type=Path,required=True)
    args = parser.parse_args()
    items = json.loads((args.work / "manifest.json").read_text())
    rows = [matched_phrase(args.work, i) for i in items if (args.work/i["case_id"]/"completed.json").exists()]
    if rows:
        path=args.results/"original-phrases.csv"
        with path.with_suffix(".tmp").open("w",newline="") as stream:
            fields=list(dict.fromkeys(key for row in rows for key in row))
            w=csv.DictWriter(stream,fieldnames=fields);w.writeheader();w.writerows(rows)
        path.with_suffix(".tmp").replace(path)
    print(f"{len(rows)} matched full-mix original passages", flush=True)
