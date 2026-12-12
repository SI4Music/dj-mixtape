"""Build the listening-room report, the audit packet and the full English skill."""
from pathlib import Path
import argparse
import shutil
import sys
import markdown

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent/"reconstruction/creative"))
from package import zip_tree


def build(room,downloads):
    room.mkdir(exist_ok=True,parents=True)
    downloads.mkdir(exist_ok=True,parents=True)
    for f in (HERE/"room").glob("*"):
        shutil.copyfile(f,room/f.name)
    body=markdown.markdown((HERE/"study.md").read_text(),extensions=["tables"])
    body=body.replace("<table>",'<div class="result-table"><table>').replace("</table>","</table></div>")
    doc="""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Production review · Drill Bench</title><link rel="stylesheet" href="../listen.css">
<link rel="stylesheet" href="production.css"></head><body><main class="study">
<header><a href="./">Listen to the comparison</a> · <a href="results.zip">Download results</a></header>"""
    doc+=body+"""<footer><a href="./">Listening room</a> · <a href="results.zip">Scores and measurements</a>
 · <a href="../jerk-drill.zip">Full English skill</a></footer></main></body></html>"""
    (room/"study.html").write_text(doc)
    shutil.copyfile(HERE/"score.json",room/"score.json")
    zip_tree(downloads/"drill-production-review.zip",HERE,"production_review")
    zip_tree(downloads/"jerk-drill.zip",HERE.parents[1],"jerk-drill")
    shutil.copyfile(downloads/"drill-production-review.zip",room/"results.zip")
    shutil.copyfile(downloads/"jerk-drill.zip",room.parent/"jerk-drill.zip")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--room",type=Path,required=True)
    p.add_argument("--downloads",type=Path,required=True)
    a=p.parse_args()
    build(a.room,a.downloads)
