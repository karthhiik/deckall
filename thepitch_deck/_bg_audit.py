#!/usr/bin/env python3
import re
h = open("qa_outputs/live_greenpulse.html", encoding="utf-8").read()
print("webgl canvas (should be 0):", len(re.findall(r'canvas class="bg"', h)))
print("mesh wraps :", len(re.findall(r'-mesh', h)))
print("aurora     :", len(re.findall(r'-bands', h)))
print("smoke      :", len(re.findall(r'-cloud', h)))
print("silk       :", len(re.findall(r'-fabric', h)))
# which texture type per bg block
for m in re.finditer(r'class="(bg\d+)-(wrap)"', h):
    pass
print("bg wraps   :", len(re.findall(r'-wrap', h)))
