#!/usr/bin/env python3
"""Count content-bearing elements per slide section to sanity-check the deck."""
import re
import sys
from pathlib import Path

target = sys.argv[1] if len(sys.argv) > 1 else "qa_outputs/live_aerwave.html"
html = Path(target).read_text(encoding="utf-8")

# split by slide sections class="s"
sections = re.split(r'<section class="s', html)
print(f"{target}: {len(sections)-1} sections\n" + "-" * 60)
for i, sec in enumerate(sections[1:], 1):
    counts = {
        "h1": len(re.findall(r"<h1", sec)),
        "h2": len(re.findall(r"<h2", sec)),
        "h3": len(re.findall(r"<h3", sec)),
        "p": len(re.findall(r"<p[ >]", sec)),
        "li": len(re.findall(r"<li", sec)),
        "svg": len(re.findall(r"<svg", sec)),
        "filter": len(re.findall(r"<filter", sec)),
        "feGaussianBlur": len(re.findall(r"feGaussianBlur", sec)),
        "pattern": len(re.findall(r"<pattern", sec)),
        "use": len(re.findall(r"<use", sec)),
    }
    nonzero = {k: v for k, v in counts.items() if v}
    print(f"slide {i:02d}: {nonzero}")
