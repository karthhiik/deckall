import re
d = open('qa_outputs/_prod_quantumpay.html', encoding='utf-8').read()
print('has .bg css rule:', '.bg{position:absolute' in d)
print('has canvas.bg rule:', 'canvas.bg{' in d)
print('scrim layers:', d.count('class="scrim"'))
print('vignette:', d.count('class="vignette"'))
m = re.search(r'<div class="bg" style="background:([^"]+)"', d)
print('FIRST BG:', (m.group(1)[:200] if m else 'NONE'))
