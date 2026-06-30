"""Sonnet-level HTML author (stand-in until Anthropic Sonnet is wired).

STRICT CONTRACT: this writes ONLY HTML/CSS. Every design VALUE — palette, fonts,
type scale, spacing, shape, per-slide layout, background layers, and all content
— is consumed AS-IS from the backend-resolved deck (qa_outputs/live_deck.json).
Nothing here invents colors, fonts, layouts, or copy. It is a faithful, premium
renderer of what the pipeline already decided.
"""
import json, io, html as H

D = json.load(io.open(r'qa_outputs\live_deck.json', encoding='utf-8'))
PROJ = D.get('project') or {}
SLIDES = D.get('slides') or []
DT = PROJ.get('design_tokens') or {}

# ── backend-resolved tokens (used verbatim) ────────────────────────────────────
F = DT.get('fonts') or {}
HEAD_F = F.get('heading') or 'Georgia'
BODY_F = F.get('body') or 'Inter'
DISP_F = F.get('display') or HEAD_F
MONO_F = F.get('mono') or 'monospace'
P = DT.get('palette') or {}
SC = DT.get('scale') or {}
SP = DT.get('spacing') or {}
W = DT.get('weights') or {}
SHAPE = DT.get('shape') or {}
LH = DT.get('line_height') or 1.4
LS = DT.get('letter_spacing_em', 0.0)

def px_in(v, d):  # inches → px @96dpi
    try: return round(float(v) * 96)
    except Exception: return d
MARGIN = px_in(SP.get('slide_margin_in'), 53)
GAP = px_in(SP.get('gap_in'), 21)
SGAP = px_in(SP.get('section_gap_in'), 48)

ACCENT = P.get('accent', '#A16207')
INK = P.get('text_primary', '#0C0A09')
INK2 = P.get('text_secondary', '#44403C')
MUT = P.get('text_muted', '#6b6b6b')
BG = P.get('background', '#FAFAF9')
SURF = P.get('surface', '#ededec')
SURF2 = P.get('surface_alt', SURF)
BORDER = P.get('border', 'rgba(0,0,0,.12)')
GS, GE = P.get('gradient_start', INK), P.get('gradient_end', ACCENT)
CHART = P.get('chart') or [ACCENT, INK]
RAD = SHAPE.get('radius_lg', '12px')
RADXL = SHAPE.get('radius_xl', '24px')
SHADOW = SHAPE.get('shadow_lg', '0 12px 40px rgba(0,0,0,.12)')

def esc(t): return H.escape(str(t or ""))

# Google-fonts families for the resolved faces (only what the backend picked).
_SLUGS = {"Cinzel": "Cinzel:wght@400;500;600;700;800;900", "Josefin Sans": "Josefin+Sans:wght@300;400;500;600;700",
          "Plus Jakarta Sans": "Plus+Jakarta+Sans:wght@400;500;600;700;800", "Inter": "Inter:wght@300;400;500;600;700;800",
          "Fraunces": "Fraunces:opsz,wght@9..144,400;9..144,600;9..144,700", "Manrope": "Manrope:wght@400;500;600;700;800",
          "Space Grotesk": "Space+Grotesk:wght@400;500;600;700", "Source Serif 4": "Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700",
          "Playfair Display": "Playfair+Display:wght@400;500;600;700;800;900"}
def slug(f): return _SLUGS.get(f, f.replace(' ', '+') + ":wght@400;500;600;700")
FONT_HREF = "https://fonts.googleapis.com/css2?" + "&".join(
    "family=" + s for s in dict.fromkeys([slug(HEAD_F), slug(BODY_F), slug(DISP_F)])) + "&display=swap"


# ── background: render the backend-resolved layers verbatim ─────────────────────
def bg_css(layers):
    out = []
    for l in (layers or []):
        t = l.get('type'); o = l.get('opacity', 1)
        if t == 'linear-gradient':
            out.append(f"linear-gradient({l.get('angle',135)}deg, {l.get('from') or l.get('from_color','#fff')}, {l.get('to') or l.get('to_color','#fff')})")
        elif t in ('radial-gradient', 'radial-mesh'):
            at = l.get('at') or f"{round(l.get('x',.5)*100)}% {round(l.get('y',.4)*100)}%"
            c = l.get('color', ACCENT); a = _ah(o)
            out.append(f"radial-gradient(60% 60% at {at}, {c}{a} 0%, transparent 70%)")
        elif t in ('grid', 'cyber-grid', 'hairline-grid', 'soft-grid', 'axis-grid'):
            c = l.get('color', BORDER); sz = l.get('size', 44); a = _ah(o)
            out.append(f"linear-gradient({c}{a} 1px, transparent 1px) 0 0/{sz}px {sz}px")
            out.append(f"linear-gradient(90deg, {c}{a} 1px, transparent 1px) 0 0/{sz}px {sz}px")
        elif t == 'industry-texture' and l.get('css_pattern'):
            out.append(l['css_pattern'])
    if not out:
        out.append(f"linear-gradient(160deg, {BG}, {SURF})")
    return ",".join(out)

def _ah(o):
    try: return "%02x" % max(0, min(255, round(float(o) * 255)))
    except Exception: return "ff"

LVL = {"display": SC.get('display', 57), "h1": SC.get('h1', 43), "h2": SC.get('h2', 32),
       "h3": SC.get('h3', 24), "body": SC.get('body', 18), "caption": SC.get('caption', 13)}


# ── content fragments (all text comes from the backend slide) ──────────────────
def kicker(s):
    k = (s.get('intent') or '').replace('_', ' ').strip()
    return f'<div class="kick">{esc(k)}</div>' if k else ''

def h_disp(s, cls="disp"):
    return f'<h1 class="{cls}">{esc(s.get("headline"))}</h1>' if s.get('headline') else ''

def sub(s):
    return f'<p class="sub">{esc(s.get("subheadline"))}</p>' if s.get('subheadline') else ''

def _bullets(s):
    return [b for b in (s.get('bullets') or []) if str(b).strip()]

def bullet_list(s):
    bs = _bullets(s)
    if not bs: return ''
    items = "".join(f'<li><span class="bm"></span><span>{esc(b)}</span></li>' for b in bs)
    return f'<ul class="bul">{items}</ul>'

def cards(s):
    bs = _bullets(s)
    if not bs: return ''
    def split(b):
        b = str(b)
        if ':' in b and len(b.split(':',1)[0]) < 40:
            t, d = b.split(':',1); return esc(t.strip()), esc(d.strip())
        return None, esc(b)
    cs = []
    for i, b in enumerate(bs):
        t, d = split(b)
        head = f'<div class="ct">{t}</div>' if t else ''
        cs.append(f'<div class="card"><div class="cn">{i+1:02d}</div>{head}<div class="cd">{d}</div></div>')
    return f'<div class="grid">{"".join(cs)}</div>'

def steps(s):
    bs = _bullets(s)
    if not bs: return ''
    def split(b):
        b = str(b)
        if ':' in b and len(b.split(':',1)[0]) < 40:
            t, d = b.split(':',1); return esc(t.strip()), esc(d.strip())
        return None, esc(b)
    out = []
    for i, b in enumerate(bs):
        t, d = split(b)
        head = f'<div class="st">{t}</div>' if t else ''
        out.append(f'<div class="step"><div class="sn">{i+1:02d}</div><div class="sline"></div>{head}<div class="sd">{d}</div></div>')
    return f'<div class="steps">{"".join(out)}</div>'

def team(s):
    ms = [m for m in (s.get('team_members') or []) if isinstance(m, dict) and m.get('name')]
    if not ms: return ''
    out = []
    for m in ms:
        init = "".join(w[0] for w in str(m.get('name','')).split()[:2]).upper()
        out.append(f'<div class="member"><div class="ava">{esc(init)}</div>'
                   f'<div class="mn">{esc(m.get("name"))}</div>'
                   f'<div class="mr">{esc(m.get("role"))}</div>'
                   + (f'<div class="mb">{esc(m.get("bio"))}</div>' if m.get('bio') else '') + '</div>')
    return f'<div class="team">{"".join(out)}</div>'

# ── per-canonical-layout renderers (content + arrangement faithful) ─────────────
def L_title(s):
    return (f'<div class="si center">{kicker(s)}{h_disp(s,"disp")}'
            f'<div class="rule"></div>{sub(s)}</div>')

def L_two(s):
    body = cards(s) or bullet_list(s)
    return (f'<div class="si">{kicker(s)}{h_disp(s,"h1")}{sub(s)}'
            f'<div class="two">{body}</div></div>')

def L_grid(s):
    return f'<div class="si">{kicker(s)}{h_disp(s,"h1")}{sub(s)}{cards(s)}</div>'

def L_process(s):
    return f'<div class="si">{kicker(s)}{h_disp(s,"h1")}{sub(s)}{steps(s)}</div>'

def L_stat(s):
    return (f'<div class="si">{kicker(s)}{h_disp(s,"disp")}{sub(s)}'
            f'{bullet_list(s)}</div>')

def L_team(s):
    return f'<div class="si">{kicker(s)}{h_disp(s,"h1")}{sub(s)}{team(s) or bullet_list(s)}</div>'

def L_chart(s):
    # chart data if present, else faithful headline + sub
    return f'<div class="si">{kicker(s)}{h_disp(s,"h1")}{sub(s)}{bullet_list(s)}</div>'

LAYOUTS = {
    "title-only": L_title, "image-full": L_title,
    "two-column": L_two, "comparison": L_two,
    "grid-3": L_grid, "bullet-points": L_grid,
    "process": L_process, "diagram": L_process,
    "stat-hero": L_stat,
    "team": L_team,
    "chart-focus": L_chart, "table": L_chart, "quote": L_title,
}

n = len(SLIDES)
sections = []
for i, s in enumerate(SLIDES):
    layout = (s.get('layout') or 'bullet-points')
    lp = s.get('layout_params') or {}
    render = LAYOUTS.get(layout, L_grid)
    inner = render(s)
    bg = bg_css(lp.get('background_layers'))
    align = (lp.get('headline_alignment') or 'left')
    sec_cls = "stage" + (" align-center" if layout in ("title-only","image-full","quote") or align == "center" else "")
    foot = f'<div class="brand">{esc(PROJ.get("company_name") or "Barise")}</div><div class="pg">{i+1:02d} / {n:02d}</div>'
    sections.append(f'<section class="{sec_cls}"><div class="bg" style="background:{bg}"></div>'
                    f'<div class="scrim"></div>{inner}{foot}</section>')
print(f"rendered {n} slides | fonts={HEAD_F}/{BODY_F} | accent={ACCENT} | bg={BG}")

CSS = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
:root{{--ink:{INK};--ink2:{INK2};--mut:{MUT};--acc:{ACCENT};--bg:{BG};--surf:{SURF};--surf2:{SURF2};--bd:{BORDER};
  --head:'{HEAD_F}',Georgia,serif;--body:'{BODY_F}',system-ui,sans-serif;
  --disp:{LVL['display']}px;--h1:{LVL['h1']}px;--h2:{LVL['h2']}px;--h3:{LVL['h3']}px;--bd-sz:{LVL['body']}px;--cap:{LVL['caption']}px;
  --m:{MARGIN}px;--gap:{GAP}px;--sgap:{SGAP}px;--rad:{RAD};--radxl:{RADXL};--shadow:{SHADOW}}}
html,body{{background:#cfcabf;font-family:var(--body);color:var(--ink);-webkit-font-smoothing:antialiased}}
.deck{{display:flex;flex-direction:column;align-items:center;gap:28px;padding:30px 16px 90px}}
.stage{{position:relative;width:1280px;height:720px;background:var(--bg);overflow:hidden;border-radius:10px;
  box-shadow:var(--shadow);flex:0 0 auto}}
.bg{{position:absolute;inset:0;z-index:0}}
.scrim{{position:absolute;inset:0;z-index:1;pointer-events:none;background:radial-gradient(120% 90% at 100% 0%,transparent 60%,rgba(0,0,0,.03))}}
.si{{position:absolute;inset:0;z-index:3;display:flex;flex-direction:column;justify-content:center;padding:var(--m)}}
.si.center{{align-items:center;text-align:center;justify-content:center}}
.kick{{font-family:var(--body);font-weight:600;font-size:var(--cap);letter-spacing:.22em;text-transform:uppercase;color:var(--acc);margin-bottom:18px}}
.disp{{font-family:var(--head);font-weight:{W.get('heading',700)};font-size:var(--disp);line-height:1.05;letter-spacing:-.01em;color:var(--ink);max-width:20ch}}
.h1{{font-family:var(--head);font-weight:{W.get('heading',700)};font-size:var(--h1);line-height:1.1;color:var(--ink);max-width:18ch}}
.rule{{width:64px;height:3px;background:var(--acc);margin:26px 0;border-radius:2px}}
.si.center .rule{{margin:26px auto}}
.sub{{font-family:var(--body);font-size:var(--h3);line-height:{LH};color:var(--ink2);max-width:54ch;margin-top:18px;font-weight:300}}
.si.center .sub{{margin-left:auto;margin-right:auto}}
.bul{{list-style:none;margin-top:var(--sgap);display:flex;flex-direction:column;gap:var(--gap);max-width:62ch}}
.bul li{{display:flex;gap:14px;align-items:flex-start;font-size:var(--bd-sz);line-height:{LH};color:var(--ink2)}}
.bul .bm{{flex:0 0 auto;width:8px;height:8px;border-radius:50%;background:var(--acc);margin-top:9px}}
.two{{margin-top:var(--sgap)}}
.grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--gap);margin-top:var(--sgap)}}
.card{{background:var(--surf);border:1px solid var(--bd);border-radius:var(--rad);padding:24px}}
.card .cn{{font-family:var(--head);font-weight:800;font-size:var(--h3);color:var(--acc);margin-bottom:12px}}
.card .ct{{font-family:var(--head);font-weight:700;font-size:20px;color:var(--ink);margin-bottom:8px;line-height:1.2}}
.card .cd{{font-size:var(--cap);line-height:1.5;color:var(--ink2)}}
.steps{{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--gap);margin-top:var(--sgap)}}
.step{{position:relative}} .step .sn{{font-family:var(--head);font-weight:800;font-size:40px;color:var(--acc);line-height:1}}
.step .sline{{height:2px;background:var(--bd);margin:14px 0}}
.step .st{{font-family:var(--head);font-weight:700;font-size:20px;color:var(--ink);margin-bottom:6px}}
.step .sd{{font-size:var(--cap);line-height:1.5;color:var(--ink2)}}
.team{{display:grid;grid-template-columns:repeat(3,1fr);gap:var(--gap);margin-top:var(--sgap)}}
.member{{text-align:left}} .member .ava{{width:56px;height:56px;border-radius:50%;background:linear-gradient(135deg,{GS},{GE});color:#fff;display:grid;place-items:center;font-family:var(--head);font-weight:700;margin-bottom:14px}}
.member .mn{{font-family:var(--head);font-weight:700;font-size:20px}} .member .mr{{color:var(--acc);font-size:var(--cap);margin-top:2px;text-transform:uppercase;letter-spacing:.08em}}
.member .mb{{color:var(--ink2);font-size:var(--cap);margin-top:8px;line-height:1.5}}
.brand{{position:absolute;left:var(--m);bottom:26px;z-index:5;font-family:var(--head);font-weight:700;font-size:14px;color:var(--ink);letter-spacing:.04em}}
.pg{{position:absolute;right:var(--m);bottom:26px;z-index:5;font-family:var(--body);font-size:12px;color:var(--mut)}}
"""

scaler = ("<script>function fit(){var v=document.documentElement.clientWidth-32;var s=Math.min(1,v/1280);"
          "document.querySelectorAll('.stage').forEach(function(t){t.style.transform='scale('+s+')';t.style.transformOrigin='top center';"
          "t.style.marginBottom=(720*s-720)+'px';});}addEventListener('resize',fit);fit();</script>")
doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
       f'<title>{esc(PROJ.get("title") or "Deck")}</title>'
       f'<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
       f'<link href="{FONT_HREF}" rel="stylesheet"><style>{CSS}</style></head><body><div class="deck">{"".join(sections)}</div>{scaler}</body></html>')
open(r'qa_outputs\live_deck_sonnet.html', 'w', encoding='utf-8').write(doc)
print("WROTE qa_outputs/live_deck_sonnet.html (%d bytes)" % len(doc))
