"""Replay a frozen discovery and count snapshot. No network and no preference labels."""

import argparse
import csv
import json
import re
from collections import defaultdict
from datetime import datetime
from itertools import combinations
from pathlib import Path
from statistics import mean, median

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data"


def read(path):
    with path.open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def keyed(rows, key):
    out = {r[key]: r for r in rows}
    if len(out) != len(rows):
        raise ValueError(f"Non-unique {key}")
    return out


def save(path, rows):
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def as_day(s):
    if not re.fullmatch(r"\d{4}/\d\d/\d\d", s):
        return None
    return datetime.strptime(s, "%Y/%m/%d").date()


def positive(s):
    if str(s).isdecimal() and int(s) > 0:
        return int(s)
    return None


def metric(s):
    if not s or s["status"] != "returned" or s["deleted"] != "False":
        return None, None, None
    views, likes = positive(s["views"]), positive(s["likes"])
    if not views or not likes or likes > views:
        return views, None, None
    return views, likes, 1000 * likes / views


def primary(v):
    # No performance, likes, views or audio features enter this selection.
    return (
        v["basis"] == "channel",
        not v["channel"].endswith(" - Topic"),
        not v["date"],
        v["date"],
        v["video"],
    )


def fold_ratio(a, b):
    if a and b:
        return round(max(a, b) / min(a, b), 5)
    return None


def compare(a, b, control=False):
    if a["case_id"] != b["case_id"] or a["video"] == b["video"]:
        raise ValueError("Invalid work or repeated ID")
    if (a["group"] == b["group"]) != control:
        raise ValueError("Invalid edition comparison")
    gap = (
        abs(a["age_days"] - b["age_days"])
        if None not in [a["age_days"], b["age_days"]]
        else None
    )
    length = fold_ratio(a["seconds"], b["seconds"])
    same = bool(a["channel"] and a["channel"] == b["channel"])
    l, r = a["per_1k"], b["per_1k"]
    known = l is not None and r is not None
    reasons = []
    if a["basis"] == "channel" or b["basis"] == "channel":
        reasons.append("channel only")
    if not control and (
        a["style"] != b["style"] or "mixed labels" in (a["style"], b["style"])
    ):
        reasons.append("style")
    if not known:
        reasons.append("counts")
    elif min(a["views"], b["views"]) < 1000:
        reasons.append("low views")
    if gap is None:
        reasons.append("unknown day")
    elif (
        min(a["age_days"], b["age_days"]) < 28
        or gap > 30
        or max(a["age_days"], b["age_days"]) > 1.5 * min(a["age_days"], b["age_days"])
    ):
        reasons.append("timing")
    if length is None or length > 1.30:
        reasons.append("duration")
    if control:
        if not length or abs(a["seconds"] - b["seconds"]) > 2:
            reasons.append("edit length")
        if same or not a["channel"] or not b["channel"]:
            reasons.append("channel")
    av, bv = a["views"], b["views"]
    verdict = None
    if known:
        verdict = (
            "tie"
            if l == r or av == bv
            else ("reversal" if (l > r) != (av > bv) else "same direction")
        )
    return {
        "case_id": a["case_id"],
        "a": a["video"],
        "b": b["video"],
        "credit_a": a["credit"],
        "credit_b": b["credit"],
        "kind": "possible repost" if control else "different credit or edition",
        "explicit": a["basis"] != "channel" and b["basis"] != "channel",
        "same_channel_name": same,
        "gap_days": gap,
        "duration_ratio": length,
        "anchor_used": bool(a["anchor"] or b["anchor"]),
        "views_a": av,
        "views_b": bv,
        "per_1k_a": l,
        "per_1k_b": r,
        "rate_delta_b_minus_a": round(r - l, 5) if known else None,
        "reach_fold": fold_ratio(av, bv),
        "rate_fold": fold_ratio(l, r),
        "ordering": verdict,
        "at_least_20_likes": bool(known and min(a["likes"], b["likes"]) >= 20),
        "matched": not reasons,
        "exclusions": " / ".join(reasons),
    }


def summary(rows):
    songs = defaultdict(list)
    for row in rows:
        if row["ordering"] in ("same direction", "reversal"):
            songs[row["case_id"]].append(row)

    def avg(field):
        return (
            round(
                median(median(v[field] for v in track) for track in songs.values()), 3
            )
            if songs
            else None
        )

    rev = (
        mean(
            mean(v["ordering"] == "reversal" for v in track) for track in songs.values()
        )
        if songs
        else None
    )
    return {
        "works": len({r["case_id"] for r in rows}),
        "pairs": len(rows),
        "directional_works": len(songs),
        "directional_pairs": sum(map(len, songs.values())),
        "song_mean_reversal": round(rev, 4) if rev is not None else None,
        "median_song_rate_fold": avg("rate_fold"),
        "median_song_reach_fold": avg("reach_fold"),
    }


def run(snapshot, out):
    works = keyed(read(DATA / "work.csv"), "case_id")
    videos = read(DATA / "discovery.csv")
    credits = keyed(read(DATA / "credits.csv"), "video")
    stats = keyed(read(snapshot), "video")
    queries = read(DATA / "queries.csv")
    dates = {datetime.fromisoformat(s["observed"]).date() for s in stats.values()}
    if len(dates) != 1:
        raise ValueError("Each replay needs exactly one UTC collection day")
    day = dates.pop()
    entries = []
    audio = []
    coverage = []
    pairs = []
    controls = []
    edition_features = keyed(read(DATA / "editions-features.csv"), "recording")
    editions = read(DATA / "editions.csv")
    grid = json.loads((DATA / "beat-receipt.json").read_text())["tracks"]
    for case_id, w in works.items():
        parts = defaultdict(list)
        selected = [
            v for v in videos if v["case_id"] == case_id and v["selected"] == "1"
        ]
        candidates = 0
        for raw in selected:
            vid = raw["video"]
            c = credits.get(vid, {})
            if c and c["case_id"] != case_id:
                c = {}
            if not c and raw["artist_evidence"] == "song only":
                continue
            candidates += 1
            s = stats.get(vid)
            views, likes, rate = metric(s)
            date = as_day(raw["date_text"])
            if date and date > day:
                raise ValueError("Snapshot predates the indexed upload")
            style = c.get("style", "")
            label = c.get("credit", "")
            group = case_id + "|" + label.casefold() + "|" + style if label else ""
            rec = {
                "case_id": case_id,
                "video": vid,
                "url": "https://www.youtube.com/watch?v=" + vid,
                "title": raw["title"],
                "channel": raw["channel"],
                "date": date.isoformat() if date else "",
                "age_days": (day - date).days if date else None,
                "seconds": float(raw["duration"]) if raw["duration"] else None,
                "anchor": int(raw["anchor"]),
                "credit": label,
                "style": style,
                "group": group,
                "basis": c.get("basis", "unresolved"),
                "artist_evidence": raw["artist_evidence"],
                "notes": c.get("notes", ""),
                "views": views,
                "likes": likes,
                "per_1k": round(rate, 6) if rate is not None else None,
                "primary": False,
                "source_take": "unverified",
            }
            entries.append(rec)
            if group:
                parts[group].append(rec)
        representatives = []
        for group, members in sorted(parts.items()):
            p = min(members, key=primary)
            p["primary"] = True
            representatives.append(p)
            for a, b in combinations(sorted(members, key=primary), 2):
                controls.append(compare(a, b, True))
        contrasts = [compare(a, b) for a, b in combinations(representatives, 2)]
        pairs.extend(contrasts)
        measured = 0
        for e in editions:
            if e["case_id"] != case_id or e["status"] != "ready":
                continue
            f = edition_features[e["edition"]]
            beat = grid[e["edition"]]
            if f["sha256"] != beat["source_sha256"]:
                raise ValueError("Mismatched recording")
            measured += 1
            audio.append(
                dict(
                    case_id=case_id,
                    edition=e["edition"],
                    title=e["title"],
                    artist=e["artist"],
                    page=e["page"],
                    **{
                        k: float(v)
                        for k, v in f.items()
                        if k not in ("recording", "sha256")
                    },
                    beat_bpm=beat["median_interval_bpm"],
                    downbeats=beat["downbeat_count"],
                    sha256=f["sha256"],
                )
            )
        explicit = [i for i in representatives if i["basis"] != "channel"]
        coverage.append(
            dict(
                **w,
                selected_hits=len(selected),
                artist_or_review=candidates,
                groups=len(parts),
                explicit_groups=len(explicit),
                count_ready=sum(v["per_1k"] is not None for v in explicit),
                matched_pairs=sum(v["matched"] for v in contrasts),
                matched_channel_pairs=sum(
                    v["matched"] and v["same_channel_name"] for v in contrasts
                ),
                audio_editions=measured,
            )
        )
    if len(credits) != sum(bool(r["group"]) for r in entries):
        raise ValueError("Orphan credit row")
    if set(stats) != {v["video"] for v in entries}:
        raise ValueError("Snapshot does not match inventory")
    if len({v["video"] for v in entries}) != len(entries):
        raise ValueError("Resolve ambiguous cross-work IDs")
    if len(audio) != len(grid) or len(audio) != len(edition_features):
        raise ValueError("Incomplete audio coverage")
    out.mkdir(parents=True, exist_ok=True)
    for name, table in [
        ("coverage", coverage),
        ("uploads", entries),
        ("pairs", pairs),
        ("reposts", controls),
        ("editions", audio),
    ]:
        save(out / (name + ".csv"), table)
    report = {
        "day": str(day),
        "works": len(works),
        "queries": len(queries),
        "indexed_hits": sum(int(r["hits"]) for r in queries),
        "uploads": len(entries),
        "valid_rates": sum(r["per_1k"] is not None for r in entries),
        "reviewed_rows": len(credits),
        "explicit_groups": sum(w["explicit_groups"] for w in coverage),
        "coverage": {
            k: sum(w[k] >= 2 for w in coverage)
            for k in (
                "selected_hits",
                "artist_or_review",
                "groups",
                "explicit_groups",
                "count_ready",
                "audio_editions",
            )
        },
        "measured_audio": len(audio),
        "audio_checked_youtube": 0,
        "credited_genres": len(
            {r["source_genre"] for r in coverage if r["explicit_groups"] >= 2}
        ),
    }
    for name, group in [("comparisons", pairs), ("repost_controls", controls)]:
        cited = [p for p in group if p["explicit"]]
        observed = [p for p in cited if p["ordering"] is not None]
        matched = [p for p in observed if p["matched"]]
        report[name] = {
            "all": summary(group),
            "credit": summary(cited),
            "observed": summary(observed),
            "matched": summary(matched),
            "matched_channel": summary([p for p in matched if p["same_channel_name"]]),
            "matched_20": summary([p for p in matched if p["at_least_20_likes"]]),
            "matched_no_anchor": summary([p for p in matched if not p["anchor_used"]]),
            "matched_jerk": summary(
                [
                    p
                    for p in matched
                    if credits[p["a"]]["style"] == credits[p["b"]]["style"] == "jerk"
                ]
            ),
        }
    (out / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=DATA / "snapshot.csv")
    parser.add_argument("--out", type=Path, default=ROOT / "results")
    args = parser.parse_args()
    print(json.dumps(run(args.snapshot, args.out), indent=2))
