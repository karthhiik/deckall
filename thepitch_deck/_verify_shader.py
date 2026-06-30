import re, sys
for f in ["stress_consumer", "stress_fintech", "stress_ai", "stress_healthcare", "carbonloop_premium_v2"]:
    h = open(f"qa_outputs/{f}.html", encoding="utf-8").read()
    canvases = h.count('canvas class="bg"')
    has_script = "__bootShader" in h
    patterns = sorted(set(re.findall(r'data-pattern="(\w+)"', h)))
    grades = sorted(set(re.findall(r'data-grade="(\w+)"', h)))
    print(f"{f:24} canvases={canvases:2}  script={has_script}  patterns={patterns}  grades={grades}")
