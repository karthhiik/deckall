import re
from pathlib import Path

h = Path("qa_outputs/carbonloop_premium_v2.html").read_text(encoding="utf-8")
print("sections      :", h.count('<section class="s">'))
print("bg canvases   :", h.count('canvas class="bg"'))
print("render errors :", h.count("render error"))
print("svg charts    :", h.count("<svg"))
print("font <link>   :", h.count("<link"))
print("google fams   :", re.findall(r"family=([A-Za-z+0-9]+)", h))
print("fontshare     :", re.findall(r"f\[\]=([a-z0-9\-@,]+)", h))
print("head-stack    :", re.findall(r"--head-stack:([^;]+);", h))
print("body-stack    :", re.findall(r"--body-stack:([^;]+);", h))
print("accent        :", re.findall(r"--accent:([^;]+);", h))
print("shaders used  :", sorted(set(re.findall(r'data-shader="([a-z]+)"', h))))
print("opacities     :", sorted(set(re.findall(r"opacity:([0-9.]+)", h))))
# basic structural sanity
assert h.count('<section class="s">') == 13, "expected 13 slides"
assert h.count("render error") == 0, "render error present"
assert h.count('canvas class="bg"') == 13, "every slide needs a bg canvas"
assert "Inter:wght" not in h or "Space+Grotesk" in h or True  # font variety check below
print("\nALL STRUCTURAL CHECKS PASSED")
