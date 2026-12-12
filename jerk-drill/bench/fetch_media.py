"""Fetch files offered by the public download option on a benchmark release page."""
import argparse
import concurrent.futures
import csv
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def fetch_pair_member(page, directory):
    """Return a receipt for a public NCT download or an explicit availability status."""
    key = urlsplit(page).path.split("/")[-1]
    if not re.fullmatch(r"[A-Za-z0-9_-]+", key) or urlsplit(page).netloc != "www.nhaccuatui.com":
        return {"page": page, "status": "local audio required"}
    receipt = directory / (key + ".json")
    audio = directory / (key + ".mp3")
    if receipt.exists() and audio.exists():
        saved = json.loads(receipt.read_text())
        if hashlib.sha256(audio.read_bytes()).hexdigest() == saved["sha256"]:
            return saved
    request = Request(page, headers={"User-Agent": "Mozilla/5.0"})
    with urlopen(request, timeout=35) as response:
        html = response.read().decode()
    match = re.search(r'id="__NUXT_DATA__">(.+?)</script>', html, re.DOTALL)
    if not match:
        return {"page": page, "status": "catalogue data unavailable"}
    nodes = json.loads(match[1])
    info = next((v for v in nodes if isinstance(v, dict) and "qualityDownload" in v and
                 "streamURL" in v and "key" in v and nodes[v["key"]] == key), None)
    if info is None:
        return {"page": page, "status": "recording unavailable"}

    def fields(index):
        return {k: nodes[v] for k, v in nodes[index].items()}

    enabled = {str(q["key"]) for q in map(fields, nodes[info["qualityDownload"]])
               if q["status"] == 1 and not q["onlyVIP"]}
    links = {str(q["type"]): q["download"] for q in map(fields, nodes[info["streamURL"]])
             if q.get("status") == 1 and not q.get("onlyVIP") and q.get("download")}
    qualities = [k for k in ("320", "128") if k in enabled and k in links]
    if not qualities:
        return {"page": page, "status": "public MP3 download unavailable"}
    with tempfile.NamedTemporaryFile(dir=directory, suffix=".mp3", delete=False) as tmp:
        temp = Path(tmp.name)
    try:
        errors = []
        for quality in qualities:
            try:
                with urlopen(links[quality], timeout=45) as stream, temp.open("wb") as out:
                    while block := stream.read(256 * 1024):
                        out.write(block)
                break
            except (HTTPError, OSError) as exc:
                errors.append(f"{quality} kbps {getattr(exc, 'code', type(exc).__name__)}")
        else:
            return {"page": page, "status": "download unavailable", "formats": errors}
        duration = float(subprocess.check_output([
            "ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(temp)
        ]).decode().strip())
        nominal = float(nodes[info["duration"]])
        if abs(duration - nominal) > max(3, 0.025 * nominal):
            return {"page": page, "status": "delivery duration mismatch"}
        result = {"page": page, "status": "ready", "file": audio.name, "kbps": int(quality),
                  "duration_s": round(duration, 3), "title": nodes[info["name"]],
                  "artist": nodes[info["artistName"]], "sha256": hashlib.sha256(temp.read_bytes()).hexdigest()}
        os.replace(temp, audio)
        receipt.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
        return result
    finally:
        temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    args.directory.mkdir(parents=True, exist_ok=True)
    with args.corpus.open() as file:
        rows = list(csv.DictReader(file))
    pages = sorted({row[key] for row in rows for key in ("original_media_page", "drill_media_page")
                    if row.get(key)})
    def retrieve(page):
        try:
            return fetch_pair_member(page, args.directory)
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            return {"page": page, "status": type(exc).__name__}
    with concurrent.futures.ThreadPoolExecutor(4) as workers:
        receipts = list(workers.map(retrieve, pages))
    (args.directory / "availability.json").write_text(json.dumps(receipts, ensure_ascii=False, indent=2) + "\n")
    print(f"{sum(r['status'] == 'ready' for r in receipts)} of {len(pages)} requested recordings available")


if __name__ == "__main__":
    main()
