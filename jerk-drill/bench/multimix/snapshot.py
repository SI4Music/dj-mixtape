"""Collect a new immutable observation or compare two complete observation days."""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from compare import DATA, keyed, metric, read, save


def fetch(out):
    if out.exists():
        raise FileExistsError(out)
    print("Video counts via Return YouTube Dislike https://returnyoutubedislike.com/")
    day = datetime.now(UTC).date()
    observations = []
    for row in read(DATA / "snapshot.csv"):
        vid = row["video"]
        url = "https://returnyoutubedislikeapi.com/votes?videoId=" + vid
        status = "unavailable"
        data = {}
        observed = datetime.now(UTC)
        if observed.date() != day:
            raise ValueError("UTC date changed. Retry on one day.")
        try:
            req = Request(
                url, headers={"User-Agent": "DrillBench/1.0 research observation"}
            )
            with urlopen(req, timeout=15) as response:
                value = json.load(response)
            if isinstance(value, dict) and value.get("id") == vid:
                status = "returned"
                data = value
        except HTTPError as e:
            if e.code in (403, 429):
                raise
            status = "HTTP " + str(e.code)
        except (TimeoutError, URLError, ValueError):
            pass
        observations.append(
            {
                "video": vid,
                "observed": observed.isoformat(timespec="seconds"),
                "status": status,
                "deleted": data.get("deleted"),
                "views": data.get("viewCount"),
                "likes": data.get("likes"),
                "source": url,
            }
        )
        time.sleep(1.05)
    save(out, observations)


def delta(before, after, out):
    if out.exists():
        raise FileExistsError(out)
    a = keyed(read(before), "video")
    b = keyed(read(after), "video")
    if (
        a.keys() != b.keys()
        or a.keys() != keyed(read(DATA / "snapshot.csv"), "video").keys()
    ):
        raise ValueError("Keep the original selection including failed observations")
    rows = []
    for vid, entry in a.items():
        days = (
            datetime.fromisoformat(b[vid]["observed"])
            - datetime.fromisoformat(entry["observed"])
        ).total_seconds() / 86400
        x, l, _ = metric(entry)
        y, m, _ = metric(b[vid])
        reasons = []
        if not 27.5 <= days <= 28.5:
            reasons.append("outside 28 days")
        if not all([x, y, l, m]):
            reasons.append("missing")
        elif y < x or m < l or y == x or m - l > y - x:
            reasons.append("inconsistent or stale")
        elif y - x < 1000:
            reasons.append("low growth")
        rows.append(
            {
                "video": vid,
                "elapsed_days": round(days, 3),
                "net_views": y - x if y and x else None,
                "net_likes": m - l if m and l else None,
                "net_likes_per_1k": round(1000 * (m - l) / (y - x), 6)
                if not reasons
                else None,
                "exclusions": " / ".join(reasons),
            }
        )
    save(out, rows)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    sub = p.add_subparsers(dest="task", required=True)
    sub.add_parser("fetch").add_argument("out", type=Path)
    d = sub.add_parser("delta")
    for arg in ("before", "after", "out"):
        d.add_argument(arg, type=Path)
    args = p.parse_args()
    if args.task == "fetch":
        fetch(args.out)
    else:
        delta(args.before, args.after, args.out)
