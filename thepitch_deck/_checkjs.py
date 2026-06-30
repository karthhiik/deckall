import re, subprocess, os
d = open('app/services/v4/rendering_engine/tests/chart_lab_v3.html', encoding='utf-8').read()
# grab the LAST <script>...</script> (the main one)
scripts = re.findall(r'<script>(.*?)</script>', d, re.S)
print("script blocks:", len(scripts))
main = max(scripts, key=len)
open('_chk.js','w',encoding='utf-8').write(main)
print("main js length:", len(main))
try:
    r = subprocess.run(['node','--check','_chk.js'], capture_output=True, text=True, timeout=20)
    print("RC", r.returncode)
    print("OUT", r.stdout[:1500])
    print("ERR", r.stderr[:1500])
except FileNotFoundError:
    print("node not found")
