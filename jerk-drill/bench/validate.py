"""Check the corpus lock, documented reach and song-level identity, plus optional run coverage."""
import argparse
from collections import Counter
import csv
import hashlib
import json
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE=Path(__file__).resolve().parent


def check(corpus, lock, runs=None):
    if hashlib.sha256(corpus.read_bytes()).hexdigest()!=lock["sha256"]:
        raise ValueError("The corpus differs from its locked snapshot")
    with corpus.open() as file:
        rows=list(csv.DictReader(file))
    if len(rows)!=lock["songs"] or len(rows)<=100:
        raise ValueError("Unexpected case count")
    for field in ("case_id","original_url","drill_url"):
        if len({r[field] for r in rows})!=len(rows):
            raise ValueError("Duplicate "+field)
    songs=set()
    splits={}
    for r in rows:
        work=(r["primary_artist"].casefold().strip(),r["song"].casefold().strip())
        if work in songs:raise ValueError("Duplicate composition")
        songs.add(work)
        if splits.setdefault(work[0],r["split"])!=r["split"]:
            raise ValueError("A primary source artist crosses splits")
        for field in ("original_url","drill_url","reach_source"):
            link=urlsplit(r[field])
            if link.scheme!="https" or not link.netloc or not link.path:
                raise ValueError("Missing recording or evidence page for "+r["case_id"])
        if r["original_url"]==r["drill_url"]:raise ValueError("Identical release URLs")
        value=int(r["reach_value"])
        if r["reach_metric"]=="chart position":
            if not 1<=value<=50 or "/chart/" not in r["reach_source"]:
                raise ValueError("Invalid chart evidence")
        elif r["reach_metric"]=="YouTube views":
            vid=parse_qs(urlsplit(r["drill_url"]).query)["v"][0]
            if value<100000 or vid not in r["reach_source"]:
                raise ValueError("Audience observation does not identify the drill video")
        elif r["reach_metric"]=="SoundCloud plays":
            if value<100000 or r["drill_url"]!=r["reach_source"]:
                raise ValueError("Invalid track-specific play count")
        else:raise ValueError("Unknown reach metric")
    for key,field in (("source_genres","source_genre"),("splits","split"),("audience","reach_metric"),("target_styles","drill_style")):
        if Counter(r[field] for r in rows)!=lock[key]:
            raise ValueError("Counts disagree for "+field)
    if runs:
        with runs.open() as file:
            outcomes=list(csv.DictReader(file))
        if len(outcomes)!=len(rows) or {r["case_id"] for r in rows}!={r["case_id"] for r in outcomes}:
            raise ValueError("Every case must have exactly one outcome")
        for r in outcomes:
            if r.get("match_spread_lu") and float(r["match_spread_lu"])>.2:
                raise ValueError("A listening set exceeds the loudness tolerance")
    return len(rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    p.add_argument("--lock",type=Path,default=HERE/"corpus-lock.json")
    p.add_argument("--runs",type=Path)
    a=p.parse_args()
    print(check(a.corpus,json.loads(a.lock.read_text()),a.runs),"distinct paired songs verified")
