#!/usr/bin/env python3
import re
h = open("qa_outputs/unified_quantumpay.html", encoding="utf-8").read()
print("canvases (want = #slides):", len(re.findall(r'canvas class="bg"', h)))
print("particles divs (want 0):", len(re.findall(r'class="particles"', h)))
print("light #ffffff bg (want 0):", len(re.findall(r'#ffffff', h)))
print("_mkParticles calls (want 0):", h.count("_mkParticles("))
# show each slide's bg style
for m in re.finditer(r'data-index="(\d+)"[\s\S]{0,120}?style="(background:[^"]+)"', h):
    print(f"  slide {m.group(1)}: {m.group(2)[:50]}")
