"""Build the offline explorer from the experimental tables."""

import json
import re

import markdown

from compare import ROOT, read


def build(dest):
    results = ROOT / "results"
    payload = {
        key: read(results / (key + ".csv"))
        for key in [
            "coverage",
            "uploads",
            "pairs",
            "reposts",
            "editions",
            "retrieval",
            "med-song",
        ]
    }
    payload["stats"] = json.loads((results / "summary.json").read_text())
    payload["med"] = json.loads((results / "med.json").read_text())
    payload["recognition"] = json.loads((results / "retrieval.json").read_text())
    content = markdown.markdown(
        (ROOT / "research.md").read_text(), extensions=["tables"]
    )
    content = content.replace("<table>", '<div class="scroller"><table>').replace(
        "</table>", "</table></div>"
    )
    content = re.sub(
        '<a href="https:',
        '<a target="_blank" rel="noopener noreferrer" href="https:',
        content,
    )
    doc = (ROOT / "report.html.in").read_text().replace("@@RESEARCH@@", content)
    data = json.dumps(payload, separators=(",", ":"), ensure_ascii=False).replace(
        "<", r"\u003c"
    )
    dest.write_text(doc.replace("@@JSON@@", data))


if __name__ == "__main__":
    build(ROOT / "report.html")
