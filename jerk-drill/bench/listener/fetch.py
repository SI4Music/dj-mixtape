"""Retrieve public model artifacts or check an existing offline cache."""

import argparse
import hashlib
import json
import re
import shutil
import tempfile
import urllib.request
from pathlib import Path


def sha(p):
    with p.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def fetch(root, check=False, meta_only=False):
    manifest = json.loads(Path(__file__).with_name("weights.json").read_text())
    for name, pin in manifest.items():
        if meta_only and not name.startswith("meta/"):
            continue
        p = root / name
        if p.exists():
            if sha(p) != pin["sha256"]:
                raise ValueError(f"Wrong digest at {p}. Move it aside first.")
        elif check:
            raise FileNotFoundError(p)
        else:
            p.parent.mkdir(exist_ok=True, parents=True)
            source = pin["url"]
            # A cache may have the branch URL but no commit URL. Require identical bytes.
            for url in (
                source,
                re.sub(r"/resolve/[a-f0-9]{40}/", "/resolve/main/", source),
            ):
                with tempfile.NamedTemporaryFile(delete=False, dir=p.parent) as temp:
                    stage = Path(temp.name)
                try:
                    with (
                        urllib.request.urlopen(url, timeout=120) as r,
                        stage.open("wb") as dest,
                    ):
                        shutil.copyfileobj(r, dest, length=1024**2)
                    if sha(stage) != pin["sha256"]:
                        raise ValueError(f"Unverified artifact at {url}")
                    stage.replace(p)
                    break
                except (OSError, ValueError):
                    if url != source:
                        raise
                finally:
                    stage.unlink(missing_ok=True)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__)
    a.add_argument("cache", type=Path)
    a.add_argument("--check", action="store_true")
    a.add_argument("--meta-only", action="store_true")
    args = a.parse_args()
    fetch(args.cache, args.check, args.meta_only)
