"""Create one offline report with the two sample banks and per-song results."""

import argparse
import base64
import csv
import hashlib
import html
import json
import re
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent


def build(bank, out):
    stock = ROOT.parents[1] / "assets/fx/stock"

    def bank_clips(folder):
        for item in json.loads((folder / "bank.json").read_text())["sounds"]:
            buf = (folder / item["file_name"]).read_bytes()
            if hashlib.sha256(buf).hexdigest() != item["sha256"]:
                raise ValueError("Sound hash mismatch")
            yield item, base64.b64encode(buf).decode("ascii")

    def button(name, src):
        return f'<button type="button" data-src="data:audio/wav;base64,{src}" aria-pressed="false"><span>▶</span> {html.escape(name)}</button>'

    pads = []
    for (gen, x), (synth, y) in zip(bank_clips(bank), bank_clips(stock), strict=True):
        if gen["role"] != synth["role"]:
            raise ValueError("Mismatched roles")
        pads.append(f"""<div class="pad"><div class="meta">{gen["role"]} · {gen["analysis"]["centroid_hz"]:.0f} Hz</div>
        <h3>{gen["id"].title()}</h3><div class="actions">{button("Model", x)}{button("Synth", y)}</div>
        <details><summary>Prompt</summary>{html.escape(gen["prompt"])}</details></div>""")
    rows = list(csv.DictReader((ROOT / "results/balance.csv").open()))
    article = markdown.markdown(
        (ROOT / "README.md").read_text(), extensions=["tables", "fenced_code"]
    )
    article = re.sub(r"<h1>.*?</h1>", "", article)
    article = re.sub(
        r'<a href="(?!https?://)[^"]+">([^<]*)</a>',
        r'<span class="file">\1</span>',
        article,
    )
    article = article.replace("<table>", '<div class="scroll"><table>').replace(
        "</table>", "</table></div>"
    )
    source = (ROOT / "report.html.in").read_text()
    out.write_text(
        source.replace("BANK_PADS", "".join(pads))
        .replace("RESEARCH_TEXT", article)
        .replace(
            "GAP_DATA", json.dumps(rows, ensure_ascii=False).replace("<", "\\u003c")
        )
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bank", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    build(a.bank, a.out)
