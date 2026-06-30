# Verdant deck — driven 100% by the repo's REAL layout engines (no layout_hint shortcut).
#   kit choice  ← layout.intent_engine.select_layout()        (deterministic scorer)
#   placement   ← layout.slide_composition.build_composition_plan()  (x/y/w/h slots)
#   color       ← color_intelligence.select_palette
#   depth       ← color_science (OKLab perceptual mix / tonal elevation)
#   fonts       ← direction→pairing (ported inline)
#   charts      ← advanced_dataviz.auto_visualize
# Elements are absolutely positioned at the slot coordinates the engines emit.
import os, sys, html as H, hashlib
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine import advanced_dataviz as V
from app.services.v4.rendering_engine import color_science as CS
from app.services.v4.rendering_engine.content_bible import CANVAS
from app.services.v4.layout.intent_engine import select_layout
from app.services.v4.layout.slide_composition import build_composition_plan

COMPANY = "Verdant"
INDUSTRY = "clean energy / virtual power plant"
DESC = ("Verdant links thousands of home batteries and EV chargers into one "
        "cloud-controlled virtual power plant, selling stored solar back to the "
        "grid at peak and paying households for the capacity.")

pal = select_palette(company_name=COMPANY, description=DESC, industry=INDUSTRY)
ACC = pal.accent
BG = pal.flat_dark or pal.shader_c3 or "#0a0e14"
CW, CH = CANVAS["width"], CANVAS["height"]


def esc(t): return H.escape(str(t or ""))

def vcfg(w=560, h=240):
    return V.VizConfig(accent=ACC, accent_muted=pal.accent_muted, text_color=pal.text_primary,
                       text_muted=pal.text_muted, width=w, height=h,
                       grid_color=pal.chart_grid, dark_mode=True)

def acc_wrap(t): return f'<span style="color:{ACC}">{esc(t)}</span>'


# ── layered OKLab background (color_science only) ──────────────────────────────
_ANCHORS = [("78% 16%", "20% 86%"), ("82% 22%", "16% 80%"), ("74% 12%", "24% 90%")]
def _ah(a): return "%02x" % max(0, min(255, int(round(a * 255))))
def _glow(base, col, hue_shift=0.0, cap=0.15):
    if hue_shift:
        L, C, Hh = CS.hex_to_oklch(col); col = CS.oklch_to_hex((L, C, (Hh + hue_shift) % 360.0))
    return CS.damp_chroma_for_dark(CS.harmonize_glow(base, col, max_arc=50.0), base, max_chroma=cap)
def _drift(pos, i):
    try:
        xs, ys = pos.split(); x = float(xs.rstrip("%")); y = float(ys.rstrip("%"))
    except Exception:
        return pos
    return f"{max(-10.0,min(110.0,x+((i*13)%17)-8)):.0f}% {max(-10.0,min(110.0,y+((i*7)%13)-6)):.0f}%"
_SEED = int(hashlib.sha1(f"{COMPANY}|{pal.name}".encode()).hexdigest()[:8], 16)
def build_bg(i, hero=False):
    base = pal.flat_dark or pal.shader_c3 or "#0a1628"
    raw = pal.shader_c2 or pal.accent or "#0ea5e9"
    acc = _glow(base, raw, cap=0.15)
    mid = _glow(base, pal.shader_c0 or pal.accent or base, cap=0.13)
    if CS.relative_luminance(mid) < 0.02: mid = CS.perceptual_mix(base, acc, 0.5)
    top = CS.lighten(base, 0.055)
    anchor, anchor2 = _ANCHORS[_SEED % len(_ANCHORS)]
    angle = 130 + (_SEED % 70)
    intensity = (0.92 + (_SEED % 17) / 100.0) * (1.15 if hero else 1.0)
    neigh = _glow(base, raw, hue_shift=30.0, cap=0.14)
    acc_a = min(0.34, 0.255 * intensity)
    layers = [(acc, acc_a, anchor, 70, acc_a * 0.33),
              (neigh, min(0.28, 0.215 * intensity), _drift(anchor2, i), 74, None)]
    rad = []
    for (col, a, pos, sz, a2) in layers:
        if a2 is not None:
            rad.append(f"radial-gradient({sz}% {sz}% at {pos}, {col}{_ah(a)} 0%, {col}{_ah(a2)} 42%, transparent {sz}%)")
        else:
            rad.append(f"radial-gradient({sz}% {sz}% at {pos}, {col}{_ah(a)} 0%, transparent {sz}%)")
    rad.append(f"linear-gradient({angle}deg, {top} 0%, {base} 64%)")
    return '<div class="bg" style="background:' + ",".join(rad) + '"></div>'


# ── font pairing by palette → direction (ported inline) ────────────────────────
_PAL_DIR = {"forest_depth": "earth_organic", "living_green": "earth_organic", "arctic_mint": "sage_calm",
            "deep_ocean": "midnight_navy", "sapphire_trust": "swiss_editorial", "neural_purple": "neon_futurism",
            "electric_cyan": "obsidian_tech", "volcanic_ember": "bold_contrast", "gold_rush": "luxury_gold",
            "slate_authority": "swiss_editorial", "monochrome_pure": "minimal_dark"}
_DIR_FONTS = {"earth_organic": ("Fraunces", 600), "warm_narrative": ("Fraunces", 600), "luxury_gold": ("Fraunces", 700),
              "midnight_navy": ("Source Serif 4", 700), "swiss_editorial": ("Plus Jakarta Sans", 700),
              "minimal_dark": ("Plus Jakarta Sans", 800), "obsidian_tech": ("Space Grotesk", 700),
              "neon_futurism": ("Space Grotesk", 700), "bold_contrast": ("Space Grotesk", 800), "sage_calm": ("Manrope", 700)}
_FONT_SLUG = {"Plus Jakarta Sans": "Plus+Jakarta+Sans:wght@500;600;700;800", "Space Grotesk": "Space+Grotesk:wght@400;500;600;700",
              "Source Serif 4": "Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700",
              "Fraunces": "Fraunces:opsz,wght@9..144,400;9..144,500;9..144,600;9..144,700", "Manrope": "Manrope:wght@400;500;600;700;800"}
_dir = _PAL_DIR.get(pal.name, "swiss_editorial")
HEAD_FONT, HEAD_W = _DIR_FONTS.get(_dir, ("Plus Jakarta Sans", 700))
_slugs = [_FONT_SLUG.get(HEAD_FONT, _FONT_SLUG["Plus Jakarta Sans"]), "Inter:wght@300;400;500;600;700;800", "JetBrains+Mono:wght@400;500;700"]
FONT_LINK = ('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
             f'<link href="https://fonts.googleapis.com/css2?{"&".join("family=" + s for s in _slugs)}&display=swap" rel="stylesheet">')

# font_level (content_bible) → CSS class
_LVL = {"mega": "t-mega", "display": "t-display", "h1": "t-h1", "h2": "t-h2", "h3": "t-h3", "body": "t-body", "caption": "t-base"}
print(f"palette={pal.name} direction={_dir} head={HEAD_FONT} accent={ACC}")


# ── CONTENT (fresh topic). Slides carry data only; engines decide kit + slots. ──
SLIDES = [
    {"intent": "title", "headline": "Verdant", "head_html": acc_wrap("Verdant"),
     "subheadline": "The power plant hiding in your garage.",
     "foot": "Virtual power plant · home batteries + EVs"},
    {"intent": "problem", "headline": "The grid burns peakers while home batteries sit idle",
     "subheadline": "At 7pm the grid fires the dirtiest, costliest plants — while millions of solar batteries sit full and disconnected.",
     "bullets": ["$13B/yr spent running peaker plants for a few hours a day.",
                 "9.2M home batteries installed, under 4% earning grid revenue."]},
    {"intent": "solution", "headline": "One cloud brain. Thousands of batteries. Dispatched in 2 seconds.",
     "subheadline": "Verdant aggregates idle home storage into a single grid resource.",
     "bullets": ["Households get paid for capacity they weren't using.",
                 "Utilities buy clean peak power cheaper than a peaker plant.",
                 "Two-second dispatch across the whole fleet.",
                 "Works with any major battery or EV charger."]},
    {"intent": "how_it_works", "headline": "From doorbell install to grid revenue in three steps",
     "steps": [{"title": "Connect", "desc": "A 5-minute app pairing links the home battery to Verdant."},
               {"title": "Aggregate", "desc": "Thousands of batteries form one dispatchable fleet."},
               {"title": "Dispatch", "desc": "We sell stored power at peak and split the revenue."}]},
    {"intent": "market", "headline": "$47B", "head_html": acc_wrap("$47B"),
     "subheadline": "Annual peak-capacity & flexibility market by 2030",
     "foot": "TAM $47B · SAM $12B grid-tied storage · SOM $1.8B retrofit fleets"},
    {"intent": "traction", "headline": "Momentum that compounds",
     "hero": {"value": "14×", "label": "fleet capacity growth in 18 months"},
     "stats": [{"value": "62 MWh", "label": "under management"},
               {"value": "$4.1M", "label": "grid revenue paid out"},
               {"value": "38k", "label": "connected homes"}],
     "chart": [{"label": "2023", "value": 4}, {"label": "2024", "value": 16},
               {"label": "2025", "value": 38}, {"label": "2026", "value": 62}]},
    {"intent": "business_model", "headline": "We keep 20% of every megawatt-hour we dispatch",
     "bullets": ["Revenue share on grid-dispatched energy (80% to the homeowner).",
                 "Recurring SaaS fee to utilities for fleet visibility.",
                 "Capacity-market bids paid up front by the grid operator."],
     "stats": [{"value": "20%", "label": "take rate per MWh"}, {"value": "$71", "label": "gross margin / home / yr"},
               {"value": "5.1×", "label": "LTV:CAC"}, {"value": "7 mo", "label": "payback"}]},
    {"intent": "competition", "headline": "Incumbents own one battery brand. We orchestrate all of them.",
     "subheadline": "Hardware makers lock you to their cells. Verdant is the brand-agnostic layer the grid actually wants — neutral, fast, and already aggregated."},
    {"intent": "team", "headline": "Grid engineers who shipped at utility scale",
     "members": [{"name": "Sofia Marchetti", "role": "CEO", "bio": "Ran demand-response for a 2M-meter utility."},
                 {"name": "Dev Anand", "role": "CTO", "bio": "Built real-time dispatch at a top battery OEM."},
                 {"name": "Hana Köhler", "role": "VP Grid", "bio": "Negotiated 14 capacity-market contracts."}]},
    {"intent": "roadmap", "headline": "From one ISO to a national fleet",
     "milestones": [{"year": "2024", "event": "First ISO market live"}, {"year": "2025", "event": "100 MWh under management"},
                    {"year": "2026", "event": "EV charger dispatch"}, {"year": "2027", "event": "Three national grids"}]},
    {"intent": "ask", "headline": "$22M", "head_html": acc_wrap("$22M"),
     "subheadline": "Series A to reach 250 MWh and three new grid markets.",
     "foot": "45% fleet growth · 25% dispatch platform · 20% grid partnerships · 10% ops"},
    {"intent": "closing", "headline": "The peaker plant of the future is already in your garage.",
     "subheadline": "Let's switch it on.", "foot": "sofia@verdant.energy · verdant.energy"},
]


def _ns(s):
    """Wrap a slide dict as the object intent_engine.extract_features expects."""
    bullets = list(s.get("bullets") or [])
    if s.get("steps"):
        bullets = bullets or [f'{st["title"]} — {st["desc"]}' for st in s["steps"]]
    return SimpleNamespace(
        intent=s.get("intent", ""), headline=s.get("headline", ""), subheadline=s.get("subheadline", ""),
        body="", bullets=bullets, layout="", purpose="",
        chart=s.get("chart"), timeline=s.get("milestones"), comparison=None, diagram=None, quote=None,
        team_members=s.get("members"), stat_blocks=([s["hero"]] + s.get("stats", [])) if s.get("hero") else s.get("stats"),
        image_prompt=None, image_url=None, render_decision={}, template_kit_component="",
    )


# ── slot content builders (bind slide data → the slot the engine positioned) ────
def _stats_html(s):
    out = []
    if s.get("hero"):
        h = s["hero"]
        out.append(f'<div class="hero"><div class="t-mega mono heroN">{acc_wrap(h.get("value"))}</div>'
                   f'<div class="t-h3 sub">{esc(h.get("label"))}</div></div>')
    cells = "".join(f'<div class="kpi"><div class="t-h2 mono kv">{esc(k["value"])}</div>'
                    f'<div class="t-base lbl">{esc(k["label"])}</div></div>' for k in (s.get("stats") or []))
    if cells: out.append(f'<div class="kstrip">{cells}</div>')
    return "".join(out)

def _cards_html(s):
    if s.get("steps"):
        return '<div class="three">' + "".join(
            f'<div class="step"><div class="t-display sn mono">{i+1:02d}</div>'
            f'<div class="t-h3 stt">{esc(st["title"])}</div><div class="t-body std">{esc(st["desc"])}</div></div>'
            for i, st in enumerate(s["steps"])) + '</div>'
    if s.get("members"):
        return '<div class="vlist">' + "".join(
            f'<div class="trow"><div class="t-h3 nm">{esc(m["name"])}</div>'
            f'<div class="t-body rl">{esc(m["role"])} — <span class="muted">{esc(m["bio"])}</span></div></div>'
            for m in s["members"]) + '</div>'
    if s.get("bullets"):
        return '<ul class="bul">' + "".join(f'<li class="t-body">{esc(b)}</li>' for b in s["bullets"]) + '</ul>'
    return ""

def _visual_html(s):
    if s.get("milestones"):
        cur = len(s["milestones"]) // 2
        return '<div class="tl">' + "".join(
            f'<div class="node{" on" if i==cur else ""}"><div class="dot"></div>'
            f'<div class="t-h3 mono ny">{esc(m["year"])}</div><div class="t-body ne">{esc(m["event"])}</div></div>'
            for i, m in enumerate(s["milestones"])) + '</div>'
    return _cards_html(s)

def fill_slot(slot, s, viz):
    sid = slot.id
    lvl = _LVL.get(slot.font_level, "t-body")
    if sid == "headline":
        kick = f'<div class="t-base kick">{esc(s.get("kicker",""))}</div>' if s.get("kicker") else ""
        return kick + f'<h1 class="{lvl} mono" >{s.get("head_html") or esc(s.get("headline"))}</h1>' if s.get("head_html") \
            else kick + f'<h1 class="{lvl}">{esc(s.get("headline"))}</h1>'
    if sid == "subheadline":
        inner = s.get("subheadline") or ""
        foot = f'<div class="t-base lbl">{esc(s["foot"])}</div>' if s.get("foot") else ""
        return (f'<p class="{lvl} sub">{esc(inner)}</p>' if inner else "") + foot
    if sid == "stats":
        return _stats_html(s) or _cards_html(s)
    if sid == "chart":
        return f'<div class="viz">{viz}</div>' if viz else _stats_html(s)
    if sid == "visual":
        return _visual_html(s) or (f'<div class="viz">{viz}</div>' if viz else "")
    if sid == "cards":
        return _cards_html(s)
    # body / default
    return _cards_html(s) or (f'<p class="{lvl} sub">{esc(s.get("subheadline"))}</p>' if s.get("subheadline") else "")


# ── ENGINE-DRIVEN LAYOUT: kit from intent_engine, coords from slide_composition ─
N = len(SLIDES)
prev = []
sections = []
for i, s in enumerate(SLIDES):
    ns = _ns(s)
    cand = select_layout(slide=ns, deck_index=i, deck_total=N, previous_layouts=prev)
    prev.append(cand.key)
    plan = build_composition_plan(kit_component=cand.kit_id,
                                  props={"headline": s.get("headline", ""), "subheadline": s.get("subheadline", ""),
                                         "layoutParams": {"headline_alignment": "left"}},
                                  layout_key=cand.key, density=cand.features.density)
    viz = ""
    if s.get("chart"):
        viz = V.auto_visualize(s["intent"], s["chart"], vcfg(560, 220), s.get("headline", ""))
    hero = s["intent"] in {"title", "market", "ask", "closing", "traction"}
    blocks = []
    for slot in plan.slots:
        inner = fill_slot(slot, s, viz)
        if not inner:
            continue
        align = slot.alignment if slot.alignment in ("left", "center", "right") else "left"
        style = (f"left:{slot.x_pct}%;top:{slot.y_pct}%;width:{slot.width_pct}%;height:{slot.height_pct}%;"
                 f"text-align:{align};align-items:{'center' if align=='center' else 'flex-start'}")
        blocks.append(f'<div class="slot sr-{esc(slot.semantic_role)}" style="{style}">{inner}</div>')
    tag = f'<div class="kitlbl">{esc(cand.kit_id)} · {esc(cand.layout_variant)}</div>'
    sections.append(f'<section class="stage">{build_bg(i, hero)}<div class="vig"></div>{"".join(blocks)}{tag}</section>')


# ── CSS (craft layer only; positions come from the engines above) ──────────────
from app.services.v4.rendering_engine.content_bible import generate_bible_css
css = generate_bible_css("dark") + f"""
*{{margin:0;padding:0;box-sizing:border-box}}
:root{{--head:'{HEAD_FONT}',Georgia,serif;--body:'Inter',system-ui,sans-serif;--mono:'JetBrains Mono',ui-monospace,monospace}}
html,body{{background:#05070b;color:var(--color-body);font-family:var(--body);-webkit-font-smoothing:antialiased}}
.deck{{display:flex;flex-direction:column;align-items:center;gap:28px;padding:28px 0}}
.stage{{width:{CW}px;height:{CH}px;position:relative;flex:0 0 auto;background:{BG};
  border:1px solid rgba(255,255,255,.06);border-radius:18px;overflow:hidden;box-shadow:0 40px 120px -40px #000}}
.bg{{position:absolute;inset:0;z-index:0}}
.vig{{position:absolute;inset:0;z-index:1;pointer-events:none;background:radial-gradient(ellipse at 50% 42%,transparent 44%,rgba(0,0,0,.36) 100%)}}
.slot{{position:absolute;z-index:3;display:flex;flex-direction:column;justify-content:center;overflow:hidden}}
.kitlbl{{position:absolute;bottom:16px;right:22px;z-index:4;font-family:var(--mono);font-size:12px;color:rgba(255,255,255,.28);letter-spacing:.04em}}
.mono{{font-family:var(--mono);font-variant-numeric:tabular-nums;letter-spacing:0}}
.kick{{color:{ACC};text-transform:uppercase;letter-spacing:var(--ls-label-wide);font-weight:600;margin-bottom:var(--sp-medium)}}
.t-mega{{font-family:var(--head);font-size:var(--type-mega);line-height:var(--lh-display);letter-spacing:var(--ls-display);font-weight:{HEAD_W};color:var(--color-headline)}}
.t-display{{font-family:var(--head);font-size:var(--type-display);line-height:var(--lh-display);letter-spacing:var(--ls-display);font-weight:{HEAD_W};color:var(--color-headline)}}
.t-h1{{font-family:var(--head);font-size:var(--type-h1);line-height:var(--lh-h1);letter-spacing:var(--ls-headline);font-weight:{HEAD_W};color:var(--color-headline)}}
.t-h2{{font-family:var(--head);font-size:var(--type-h2);line-height:var(--lh-h2);letter-spacing:var(--ls-headline);font-weight:{HEAD_W};color:var(--color-headline)}}
.t-h3{{font-family:var(--head);font-size:var(--type-h3);line-height:var(--lh-h3);font-weight:500;color:var(--color-headline)}}
.t-body{{font-size:var(--type-body);line-height:var(--lh-body);color:var(--color-body)}}
.t-base{{font-size:var(--type-base);line-height:var(--lh-caption);color:var(--color-body)}}
h1.mono{{letter-spacing:.005em}}
.sub{{margin-top:var(--sp-medium);color:var(--color-subheadline);max-width:46ch}}
.lbl{{margin-top:var(--sp-small);color:var(--color-label);text-transform:uppercase;letter-spacing:var(--ls-label-wide)}}
.bul{{list-style:none;display:flex;flex-direction:column;gap:var(--sp-medium);max-width:60ch}}
.bul li{{padding-left:var(--sp-medium);border-left:2px solid {ACC}66;color:var(--color-body)}}
.viz{{width:100%;max-width:620px}} .viz svg{{display:block;width:100%;height:auto;max-height:300px}}
.hero{{margin-bottom:var(--sp-large)}} .heroN{{color:{ACC};line-height:.9}}
.kstrip{{display:flex;gap:var(--sp-xl);flex-wrap:wrap}} .kpi .kv{{color:var(--color-headline)}} .kpi .lbl{{margin-top:var(--sp-micro)}}
.three{{display:flex;gap:var(--sp-xl);width:100%}} .step{{flex:1}} .step .sn{{color:{ACC}}} .step .stt{{margin-top:var(--sp-small)}} .step .std{{margin-top:var(--sp-small);color:var(--color-body)}}
.vlist{{display:flex;flex-direction:column;gap:var(--sp-large);width:100%}}
.trow{{padding-left:var(--sp-medium);border-left:2px solid {ACC}66}} .trow .rl{{margin-top:var(--sp-micro)}} .muted{{color:var(--color-muted)}}
.tl{{display:flex;gap:var(--sp-large);width:100%}} .node{{flex:1;opacity:.5}} .node.on{{opacity:1}}
.node .dot{{width:14px;height:14px;border-radius:50%;background:{ACC};margin-bottom:var(--sp-medium)}} .node .ne{{margin-top:var(--sp-micro);color:var(--color-body)}}
"""

scaler = """<script>
function fit(){var vw=document.documentElement.clientWidth-56;var sc=Math.min(1,vw/""" + str(CW) + """);
document.querySelectorAll('.stage').forEach(function(st){st.style.transform='scale('+sc+')';
st.style.transformOrigin='top center';st.style.marginBottom=(""" + str(CH) + """*sc-""" + str(CH) + """)+'px';});}
window.addEventListener('resize',fit);fit();
</script>"""

doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8">'
       f'<meta name="viewport" content="width=device-width,initial-scale=1">'
       f'<title>{COMPANY} — engine-driven deck</title>{FONT_LINK}<style>{css}</style></head>'
       f'<body><div class="deck">{"".join(sections)}</div>{scaler}</body></html>')

out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qa_outputs", "verdant_bible_deck.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(doc)
print("WROTE %d slides -> %s (%d bytes)" % (N, out, len(doc)))
