"""Build the public research pages and two validated English packages after audio export."""
import argparse
import html
import json
import os
from pathlib import Path
import re
import shutil
import zipfile

import markdown

HERE=Path(__file__).resolve().parent
SKILL=HERE.parents[2]


def eligible(path,root):
    rel=path.relative_to(root)
    return path.is_file() and not any(x.startswith(".") or x=="__pycache__" for x in rel.parts) and path.suffix not in {".pyc",".partial"}


def zip_tree(dest,root,prefix):
    tmp=dest.with_suffix(".partial")
    with zipfile.ZipFile(tmp,"w",compression=zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in sorted(root.rglob("*")):
            if eligible(p,root):z.write(p,Path(prefix)/p.relative_to(root))
    with zipfile.ZipFile(tmp) as z:
        if z.testzip():raise ValueError("Archive failed CRC verification")
    tmp.replace(dest)


def build_page(src,dest,site):
    article=markdown.markdown(src.read_text(),extensions=["tables","fenced_code"])
    def link(match):
        target=match[1]
        if target.startswith(("https://","http://","#","mailto:")):return match[0]
        local=(src.parent/target.split("#",1)[0]).resolve()
        if not local.is_relative_to(HERE):
            return 'href="'+os.path.relpath(site/"creative-study.zip",dest.parent)+'"' if local.is_relative_to(SKILL) and "creative" in local.parts else 'href="https://drill-bench-kick-and-808.thanglv-512.chatgpt.site/reconstruction/research/"'
        return 'href="'+re.sub(r'\.md(?=$|#)',".html",target)+'"'
    article=re.sub(r'href="([^"]+)"',link,article)
    article=article.replace("<table>","<div class=\"result-table\"><table>").replace("</table>","</table></div>")
    title=html.escape(src.read_text().splitlines()[0].removeprefix("# "))
    up=Path(os.path.relpath(site,dest.parent)).as_posix()+"/"
    doc=f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>{title} · Drill Bench</title><link rel="stylesheet" href="{up}../listen.css"><link rel="stylesheet" href="{up}creative.css"></head><body><main class="study"><header><a href="{up}">Listen to the arrangements</a> · <a href="{up}models/research.html">YuE model review</a></header>{article}<footer><a href="{up}">Listening room</a> · <a href="{up}creative-study.zip">Reproduction packet</a></footer></main></body></html>"""
    dest.write_text(doc)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--site",required=True,type=Path);p.add_argument("--downloads",required=True,type=Path)
    a=p.parse_args();site=a.site.resolve();site.mkdir(parents=True,exist_ok=True);a.downloads.mkdir(parents=True,exist_ok=True)
    for f in HERE.rglob("*"):
        if not eligible(f,HERE):continue
        rel=f.relative_to(HERE)
        if rel.parts[0] in {"room","instruments"}:continue
        dest=site/rel;dest.parent.mkdir(parents=True,exist_ok=True)
        if f.suffix==".md":build_page(f,dest.with_suffix(".html"),site)
        else:shutil.copyfile(f,dest)
    for f in (HERE/"room").glob("*"):shutil.copyfile(f,site/f.name)
    shutil.copyfile(HERE/"results/score.json",site/"score.json")
    packet=a.downloads/"drill-creative-study.zip";skill=a.downloads/"jerk-drill.zip"
    zip_tree(packet,HERE,"creative");zip_tree(skill,SKILL,"jerk-drill")
    shutil.copyfile(packet,site/"creative-study.zip");shutil.copyfile(skill,site.parent/"jerk-drill.zip")
    print("Packaged",packet.stat().st_size,skill.stat().st_size)


if __name__=="__main__":main()
