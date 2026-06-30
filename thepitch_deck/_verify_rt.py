import sys, json, io
sys.path.insert(0, '.')
from app.services.v4.render_tokens import resolve_render_tokens
d = json.load(io.open(r'qa_outputs\live_deck.json', encoding='utf-8'))
dt = (d.get('project') or {}).get('design_tokens')
s = (d.get('slides') or [])[0]
rt = resolve_render_tokens(layout_params=s.get('layout_params'), design_tokens=dt)
print("accent       :", rt['palette']['accent'])
print("background   :", rt['palette']['background'])
print("is_dark      :", rt['is_dark'])
print("heading_font :", rt['typography']['heading_font'])
print("body_font    :", rt['typography']['body_font'])
print("headline_size:", rt['typography']['headline_size'])
print("bg_layer[0]  :", json.dumps(rt['background_layers'][0]) if rt['background_layers'] else None)
print("grid layer   :", next((json.dumps(l) for l in rt['background_layers'] if l.get('type')=='grid'), None))
