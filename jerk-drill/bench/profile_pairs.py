"""Describe the change across full released recordings at three independent positions."""
import argparse
import csv
import json
from pathlib import Path
import statistics

from run_baseline import HERE, decode, pulse
from review_mix import spectrum
from render import RATE


def profile(path):
    receipt=json.loads(path.with_suffix(".json").read_text())
    length=receipt["duration_s"]
    positions=[]
    for fraction in (.25,.50,.75):
        start=max(0,min(length-12, fraction*length-6))
        audio=decode(path,rate=RATE,channels=2,start=start,length=12)
        stats=spectrum(audio)
        bpm,_=pulse(decode(path,start=start,length=12)[:,0])
        positions.append((start,bpm,stats["25-60"]["energy_pct"]+stats["60-120"]["energy_pct"]))
    return {"length_s":length,"sha256":receipt["sha256"],
            "window_starts_s":" | ".join(f"{p[0]:.2f}" for p in positions),
            "median_pulse_estimate_bpm":round(statistics.median(p[1] for p in positions),2),
            "median_low_energy_pct":round(statistics.median(p[2] for p in positions),2)}


def compare_release_lengths(cases, media, catalogue, out):
    with catalogue.open() as f:
        lengths = {r["case_id"]:r for r in csv.DictReader(f)}
    with out.open("w",newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["case_id","song","source_genre","split","original_page","original_media_sha256",
                         "original_media_s","published_page","published_duration_source",
                         "published_duration_s","published_to_original_ratio"])
        for row in cases:
            original = media/(row["original_media_page"].rsplit("/",1)[-1]+".json")
            receipt = json.loads(original.read_text()) if original.is_file() else {}
            src = receipt.get("duration_s")
            ref = lengths[row["case_id"]]
            published = ref["reference_seconds"]
            ratio = round(float(published)/src,5) if src and published else ""
            writer.writerow([row["case_id"],row["song"],row["source_genre"],row["split"],
                             row["original_url"],receipt.get("sha256",""),src,row["drill_url"],
                             ref["duration_source"],published,ratio])


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--corpus",type=Path,default=HERE/"corpus.csv")
    p.add_argument("--media",type=Path,required=True)
    p.add_argument("--out",type=Path,required=True)
    p.add_argument("--lengths",type=Path,default=HERE/"reference-durations.csv")
    p.add_argument("--duration-out",type=Path,help="Write upload-to-original length ratios wherever both lengths are known")
    a=p.parse_args()
    rows=[]
    with a.corpus.open() as f:
        cases = list(csv.DictReader(f))
    if a.duration_out:
        compare_release_lengths(cases,a.media,a.lengths,a.duration_out)
    for case in cases:
        paths=[a.media/(case[role+"_media_page"].split("/")[-1]+".mp3") for role in ("original","drill")]
        if not all(path.is_file() for path in paths):
            continue
        source,ref=map(profile,paths)
        result={"case_id":case["case_id"],"song":case["song"],"source_genre":case["source_genre"]}
        for role,values in (("original",source),("drill",ref)):
            result.update({role+"_"+k:v for k,v in values.items()})
        result["drill_to_original_duration_ratio"]=round(ref["length_s"]/source["length_s"],4)
        result["drill_minus_original_low_energy_pp"]=round(ref["median_low_energy_pct"]-source["median_low_energy_pct"],2)
        rows.append(result)
    if rows:
        with a.out.open("w",newline="") as f:
            w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
    print(len(rows),"full recording pairs profiled")


if __name__=="__main__":
    main()
