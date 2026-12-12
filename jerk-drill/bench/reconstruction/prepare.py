"""Inventory the pinned recording editions and prepare full-length separation jobs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import parse_qs, urlsplit

BENCH = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH / "agent_eval"))
from support import catalogue, write_json, write_rows


def recording(row, role, media, editions):
    extra = editions.get((row["case_id"], role))
    if extra:
        path = Path(extra["path"])
        catalogue_url = row["drill_url" if role == "target" else "original_url"]
        same_page = extra["page"] in {catalogue_url, row[("drill" if role == "target" else role) + "_media_page"]}
        video_id = parse_qs(urlsplit(catalogue_url).query).get("v", [None])[0]
        linked_edition = (role == "target" and video_id and extra.get("linked_catalogue_url") == catalogue_url
                          and extra.get("producer_crosslink_video_id") == video_id and extra.get("producer"))
        if not (same_page or linked_edition):
            raise ValueError(f"Supplemental recording has no verified catalogue link for {row['case_id']}")
        with path.open("rb") as stream:
            digest = hashlib.file_digest(stream, "sha256").hexdigest()
        if extra["sha256"] != digest:
            raise ValueError(f"Supplemental recording changed: {path}")
        return dict(extra, path=str(path.resolve()))
    page = row[("drill" if role == "target" else "original") + "_media_page"]
    if not page:
        return None
    key = page.rsplit("/", 1)[-1]
    path, receipt = media / (key + ".mp3"), media / (key + ".json")
    if not path.is_file() or not receipt.is_file():
        return None
    meta = json.loads(receipt.read_text())
    with path.open("rb") as stream:
        signature = hashlib.file_digest(stream, "sha256").hexdigest()
    if signature != meta["sha256"] or meta["page"] != page:
        raise ValueError(f"Recording receipt mismatch for {row['case_id']} {role}")
    return {"path": str(path.resolve()), "page": page, "sha256": signature,
            "duration_s": meta["duration_s"], "recording_title": meta.get("title", "")}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--media", type=Path, required=True)
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--coverage", type=Path, required=True)
    parser.add_argument("--editions", type=Path, help="JSON receipts for additional exact catalogue recordings")
    parser.add_argument("--first", help="Put this catalogue case first in the processing queue")
    args = parser.parse_args()
    work = args.work.resolve()
    work.mkdir(parents=True, exist_ok=True)
    manifest, coverage, jobs = [], [], []
    extra = json.loads(args.editions.read_text()) if args.editions else []
    editions = {(r["case_id"],r["role"]):r for r in extra}
    if len(editions)!=len(extra):raise ValueError("Duplicate case and role in supplemental receipts")
    for row in sorted(catalogue(), key=lambda item: item["case_id"] != args.first):
        case_id = row["case_id"]
        source = recording(row, "original", args.media, editions)
        target = recording(row, "target", args.media, editions)
        status = ("paired audio" if source and target else "missing target audio" if source
                  else "missing original audio" if target else "missing both recordings")
        coverage.append({"case_id": case_id, "song": row["song"], "source_genre": row["source_genre"],
                         "source_artist":row["primary_artist"],"original_title":row["original_title"],
                         "listed_drill_title":row["drill_title"],"listed_drill_uploader":row["drill_uploader"],
                         "split": row["split"], "status": status, "original_url": row["original_url"],
                         "drill_url": row["drill_url"], "audio_edition": (target["recording_title"] if target else row["drill_media_edition"]),
                         "target_media_page":target["page"] if target else "",
                         "target_provenance":("producer cross-link to catalogue video" if target and target.get("producer_crosslink_video_id")
                                              else "catalogue recording edition" if target else ""),
                         "original_sha256": source["sha256"] if source else "",
                         "target_sha256": target["sha256"] if target else ""})
        if not source or not target:
            continue
        item = {"case_id": case_id, "song": row["song"], "source_artist": row["primary_artist"],
                "original": source, "target": target, "release_url": row["drill_url"]}
        manifest.append(item)
        for role in ("original", "target"):
            info = item[role]
            folder = work / case_id / role
            folder.mkdir(parents=True, exist_ok=True)
            receipt = folder / "input.json"
            if receipt.exists() and json.loads(receipt.read_text())["sha256"] != info["sha256"]:
                raise ValueError(f"Existing audio belongs to a different recording: {folder}")
            wav = folder / "source.wav"
            if not wav.exists():
                with tempfile.TemporaryDirectory(dir=folder) as temp:
                    staged = Path(temp) / "audio.wav"
                    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-i", info["path"], "-map",
                                    "0:a:0", "-ar", "44100", "-ac", "2", "-c:a", "pcm_f32le",
                                    str(staged)], check=True)
                    staged.replace(wav)
            write_json(receipt, info)
            jobs.append({"id": case_id + "-" + role, "folder": str(folder)})
    write_rows(args.coverage, coverage)
    write_json(work / "manifest.json", manifest)
    write_json(work / "separation-jobs.json", jobs)
    print(f"{len(manifest)} full audio pairs in {len(coverage)} catalogue cases", flush=True)


if __name__ == "__main__":
    main()
