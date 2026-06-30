"""SLICE 1: the dumb frame-renderer — proves the constraint solver can drive layout.

Pipeline (all existing engines, faithful):
  slide  → presentation_ast.build_slide_presentation_ast()   (AST of content nodes)
         → presentation_solver.solve_presentation_ast_to_constraint_layout()  (kiwisolver frames)
         → render each node ABSOLUTELY at its solved {x,y,w,h}.  No fallback layouts.
  craft  ← color_intelligence palette + color_science background + direction fonts.

Measures decision coverage: nodes positioned by the solver / total content nodes.
Before (premium/React): solver frames consumed = 0. After: every node placed by solver.
"""
import os, sys, html as H, hashlib
from types import SimpleNamespace
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine import advanced_dataviz as V
from app.services.v4.rendering_engine import color_science as CS
from app.services.v4.rendering_engine.content_bible import get_slide_spec, CANVAS
from app.services.v4.presentation_ast import build_slide_presentation_ast
from app.services.v4.presentation_solver import solve_presentation_ast_to_constraint_layout

COMPANY, INDUSTRY = "Verdant", "clean energy / virtual power plant"
DESC = "Cloud-controlled virtual power plant aggregating home batteries and EVs."
pal = select_palette(company_name=COMPANY, description=DESC, industry=INDUSTRY)
ACC = pal.accent
CW, CH = CANVAS["width"], CANVAS["height"]
def esc(t): return H.escape(str(t or ""))

# ── craft: background (color_science) + fonts ──────────────────────────────────
def _ah(a): return "%02x" % max(0, min(255, int(round(a*255))))
def _glow(base, col, hue=0.0, cap=0.15):
    if hue:
        L,C,Hh = CS.hex_to_oklch(col); col = CS.oklch_to_hex((L,C,(Hh+hue)%360.0))
    return CS.damp_chroma_for_dark(CS.harmonize_glow(base, col, max_arc=50.0), base, max_chroma=cap)
_SEED = int(hashlib.sha1(f"{COMPANY}|{pal.name}".encode()).hexdigest()[:8],16)
def build_bg(i):
    base = pal.flat_dark or pal.shader_c3 or "#0a1628"; raw = pal.shader_c2 or pal.accent
    acc = _glow(base, raw, cap=0.15); top = CS.lighten(base, 0.055)
    neigh = _glow(base, raw, hue=30.0, cap=0.14)
    a = min(0.34, 0.26*(0.95+(_SEED%15)/100.0))
    r = [f"radial-gradient(70% 70% at 78% 16%, {acc}{_ah(a)} 0%, {acc}{_ah(a*0.33)} 42%, transparent 70%)",
         f"radial-gradient(74% 74% at {20+(i*7)%12}% 86%, {neigh}{_ah(a*0.8)} 0%, transparent 74%)",
         f"linear-gradient({130+_SEED%60}deg, {top} 0%, {base} 64%)"]
    return '<div class="bg" style="background:'+",".join(r)+'"></div>'
_PAL_DIR={"forest_depth":"earth_organic","living_green":"earth_organic","deep_ocean":"midnight_navy",
          "electric_cyan":"obsidian_tech","slate_authority":"swiss_editorial"}
_DIR_FONTS={"earth_organic":("Fraunces",600),"midnight_navy":("Source Serif 4",700),
            "obsidian_tech":("Space Grotesk",700),"swiss_editorial":("Plus Jakarta Sans",700)}
_SLUG={"Fraunces":"Fraunces:opsz,wght@9..144,400;9..144,600;9..144,700","Source Serif 4":"Source+Serif+4:opsz,wght@8..60,400;8..60,600;8..60,700",
       "Space Grotesk":"Space+Grotesk:wght@400;500;600;700","Plus Jakarta Sans":"Plus+Jakarta+Sans:wght@500;600;700;800"}
_dir=_PAL_DIR.get(pal.name,"swiss_editorial"); HEAD_FONT,HEAD_W=_DIR_FONTS.get(_dir,("Plus Jakarta Sans",700))
FONT_LINK=('<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>'
           f'<link href="https://fonts.googleapis.com/css2?family={_SLUG.get(HEAD_FONT,_SLUG["Plus Jakarta Sans"])}&family=Inter:wght@400;500;600;700;800&family=JetBrains+Mono:wght@500;700&display=swap" rel="stylesheet">')

# ── fixtures (mapped to AST-readable fields: headline/subheadline/bullets/stat_blocks/chart) ──
def chart(data): return {"type": "bar", "data": data}
SLIDES = [
  {"intent":"title","headline":"Verdant","subheadline":"The power plant hiding in your garage."},
  {"intent":"problem","headline":"The grid burns peakers while home batteries sit idle",
   "subheadline":"At 7pm the grid fires the dirtiest plants while millions of solar batteries sit full.",
   "bullets":["$13B/yr spent running peaker plants for a few hours a day.","9.2M home batteries installed, under 4% earning grid revenue."]},
  {"intent":"solution","headline":"One cloud brain. Thousands of batteries. Dispatched in 2 seconds.",
   "subheadline":"Verdant aggregates idle home storage into a single grid resource.",
   "bullets":["Households get paid for unused capacity.","Utilities buy clean peak power cheaper than a peaker.","Two-second dispatch across the fleet.","Works with any major battery."]},
  {"intent":"how_it_works","headline":"From install to grid revenue in three steps",
   "bullets":["Connect — a 5-minute app pairing links the battery.","Aggregate — thousands form one dispatchable fleet.","Dispatch — we sell stored power at peak and split revenue."]},
  {"intent":"market","headline":"$47B","subheadline":"Annual peak-capacity & flexibility market by 2030."},
  {"intent":"traction","headline":"Momentum that compounds",
   "stat_blocks":[{"value":"14×","label":"fleet capacity growth in 18 months"},{"value":"62 MWh","label":"under management"},
                  {"value":"$4.1M","label":"grid revenue paid out"},{"value":"38k","label":"connected homes"}],
   "chart":chart([{"label":"2023","value":4},{"label":"2024","value":16},{"label":"2025","value":38},{"label":"2026","value":62}])},
  {"intent":"business_model","headline":"We keep 20% of every megawatt-hour we dispatch",
   "bullets":["Revenue share on grid-dispatched energy.","Recurring SaaS fee to utilities.","Capacity-market bids paid up front."],
   "stat_blocks":[{"value":"20%","label":"take rate per MWh"},{"value":"$71","label":"gross margin / home / yr"},{"value":"5.1×","label":"LTV:CAC"}]},
  {"intent":"competition","headline":"Incumbents own one battery brand. We orchestrate all of them.",
   "subheadline":"Verdant is the brand-agnostic layer the grid actually wants — neutral, fast, already aggregated."},
  {"intent":"team","headline":"Grid engineers who shipped at utility scale",
   "bullets":["Sofia Marchetti — CEO, ran demand-response for a 2M-meter utility.","Dev Anand — CTO, built dispatch at a top battery OEM.","Hana Köhler — VP Grid, negotiated 14 capacity-market contracts."]},
  {"intent":"roadmap","headline":"From one ISO to a national fleet",
   "bullets":["2024 — First ISO market live.","2025 — 100 MWh under management.","2026 — EV charger dispatch.","2027 — Three national grids."]},
  {"intent":"ask","headline":"$22M","subheadline":"Series A to reach 250 MWh and three new grid markets."},
  {"intent":"closing","headline":"The peaker plant of the future is already in your garage.","subheadline":"Let's switch it on."},
]

_LVL={"mega":"t-mega","display":"t-display","h1":"t-h1","h2":"t-h2","h3":"t-h3","body":"t-body","base":"t-base"}

def vcfg(w,h): return V.VizConfig(accent=ACC, accent_muted=pal.accent_muted, text_color=pal.text_primary,
                                  text_muted=pal.text_muted, width=int(w), height=int(h), grid_color=pal.chart_grid, dark_mode=True)

def render_node(node, box, spec, intent):
    """Render ONE AST node at its solved box. node is the AST node dict."""
    t = node.get("type")
    # font level by role
    if t == "text_block":
        role = node.get("role")
        if role == "headline":
            lvl = _LVL.get(spec.headline_size, "t-h1")
            return f'<h1 class="{lvl}">{esc(node.get("content"))}</h1>'
        if role == "subheadline":
            return f'<p class="t-h3 sub">{esc(node.get("content"))}</p>'
        if role == "caption":
            return f'<p class="t-base lbl">{esc(node.get("content"))}</p>'
        return f'<p class="t-body">{esc(node.get("content"))}</p>'
    if t == "list_block":
        items = "".join(f'<li class="t-body">{esc(b)}</li>' for b in node.get("items", []))
        return f'<ul class="bul">{items}</ul>'
    if t == "metric_block":
        lvl = "t-mega" if node.get("emphasis") == "giant" else "t-h1"
        return (f'<div class="metric"><div class="{lvl} mono mval">{esc(node.get("value"))}</div>'
                f'<div class="t-base lbl">{esc(node.get("label"))}</div></div>')
    if t == "chart_block":
        data = [{"label": d.get("label"), "value": d.get("value")} for d in node.get("data", [])]
        return f'<div class="viz">{V.auto_visualize(intent, data, vcfg(box["w"]*CW, box["h"]*CH), "")}</div>'
    return ""

def walk_leaves(node, out):
    t = node.get("type")
    if t == "container":
        for c in node.get("children", []) or []: walk_leaves(c, out)
    elif t == "column_group":
        for col in node.get("columns", []) or []: walk_leaves(col, out)
    else:
        out.append(node)

# ── BUILD + SOLVE + RENDER ─────────────────────────────────────────────────────
sections, total_nodes, placed_nodes = [], 0, 0
for i, s in enumerate(SLIDES):
    ns = SimpleNamespace(index=i, intent=s["intent"], headline=s.get("headline",""),
                         subheadline=s.get("subheadline",""), body="", bullets=s.get("bullets"),
                         stat_blocks=s.get("stat_blocks"), chart=s.get("chart"), quote=None,
                         timeline=None, diagram=None, table=None, image_url=None, citations=None)
    spec = get_slide_spec(s["intent"])
    spec_dict = {"intent": spec.intent, "layout_hint": spec.layout_hint, "narrative_role": "argument",
                 "density_budget": {}, "asset_requirements": {}}
    ast = build_slide_presentation_ast(slide=ns, slide_spec=spec_dict, layout_ast={})
    cl = solve_presentation_ast_to_constraint_layout(presentation_ast=ast, slide_spec=spec_dict,
                                                     layout_ast={}, design_tokens={})
    frames = cl["frames"]                 # role + node-id → {x,y,w,h} normalized
    node_frames = cl["node_frames"]
    root = ast.root.to_dict()
    leaves = []; walk_leaves(root, leaves)

    blocks = []
    for nd in leaves:
        total_nodes += 1
        box = node_frames.get(nd.get("id")) or frames.get(nd.get("id"))
        if not box:
            continue
        inner = render_node(nd, box, spec, s["intent"])
        if not inner:
            continue
        placed_nodes += 1
        style = (f'left:{box["x"]*100:.2f}%;top:{box["y"]*100:.2f}%;'
                 f'width:{box["w"]*100:.2f}%;height:{box["h"]*100:.2f}%')
        blocks.append(f'<div class="node" style="{style}">{inner}</div>')
    eng = cl["solver"]["engine"]
    tag = f'<div class="tag">{esc(s["intent"])} · solver={esc(eng)} · {len(leaves)} nodes</div>'
    sections.append(f'<section class="stage">{build_bg(i)}<div class="vig"></div>{"".join(blocks)}{tag}</section>')

cov = round(placed_nodes / total_nodes * 100) if total_nodes else 0
print(f"palette={pal.name} font={HEAD_FONT} | solver-placed nodes: {placed_nodes}/{total_nodes} = {cov}%")

css = f"""
*{{margin:0;padding:0;box-sizing:border-box}}
:root{{--head:'{HEAD_FONT}',Georgia,serif;--body:'Inter',system-ui,sans-serif;--mono:'JetBrains Mono',ui-monospace,monospace;
  --ink:{pal.text_primary};--sub:{pal.text_secondary};--mut:{pal.text_muted};--acc:{ACC}}}
html,body{{background:#05070b;color:var(--sub);font-family:var(--body);-webkit-font-smoothing:antialiased}}
.deck{{display:flex;flex-direction:column;align-items:center;gap:26px;padding:26px 0}}
.stage{{width:{CW}px;height:{CH}px;position:relative;flex:0 0 auto;background:{pal.flat_dark or '#0a1628'};
  border:1px solid rgba(255,255,255,.06);border-radius:16px;overflow:hidden;box-shadow:0 40px 120px -40px #000}}
.bg{{position:absolute;inset:0;z-index:0}}
.vig{{position:absolute;inset:0;z-index:1;pointer-events:none;background:radial-gradient(ellipse at 50% 42%,transparent 46%,rgba(0,0,0,.34) 100%)}}
.node{{position:absolute;z-index:3;display:flex;flex-direction:column;justify-content:center;overflow:hidden}}
.tag{{position:absolute;bottom:14px;right:18px;z-index:5;font-family:var(--mono);font-size:12px;color:rgba(255,255,255,.3)}}
.mono{{font-family:var(--mono);font-variant-numeric:tabular-nums;letter-spacing:0}}
.t-mega{{font-family:var(--head);font-size:clamp(64px,8vw,150px);line-height:.92;letter-spacing:-.03em;font-weight:{HEAD_W};color:var(--ink)}}
.t-display{{font-family:var(--head);font-size:80px;line-height:1;letter-spacing:-.03em;font-weight:{HEAD_W};color:var(--ink)}}
.t-h1{{font-family:var(--head);font-size:clamp(34px,4vw,56px);line-height:1.08;letter-spacing:-.02em;font-weight:{HEAD_W};color:var(--ink)}}
.t-h2{{font-family:var(--head);font-size:42px;line-height:1.15;font-weight:{HEAD_W};color:var(--ink)}}
.t-h3{{font-family:var(--head);font-size:clamp(18px,1.7vw,26px);line-height:1.3;font-weight:500;color:var(--ink)}}
.t-body{{font-size:clamp(15px,1.3vw,22px);line-height:1.5;color:var(--sub)}}
.t-base{{font-size:15px;line-height:1.4;color:var(--mut)}}
.sub{{color:var(--sub);max-width:46ch}}
.lbl{{color:var(--mut);text-transform:uppercase;letter-spacing:.12em;margin-top:8px}}
.bul{{list-style:none;display:flex;flex-direction:column;gap:14px}}
.bul li{{padding-left:14px;border-left:2px solid {ACC}66;color:var(--sub)}}
.metric .mval{{color:var(--acc)}}
.viz{{width:100%;height:100%}} .viz svg{{display:block;width:100%;height:100%;max-height:100%}}
"""
scaler = ("<script>function fit(){var v=document.documentElement.clientWidth-52;var s=Math.min(1,v/"+str(CW)+");"
          "document.querySelectorAll('.stage').forEach(function(t){t.style.transform='scale('+s+')';t.style.transformOrigin='top center';"
          "t.style.marginBottom=("+str(CH)+"*s-"+str(CH)+")+'px';});}addEventListener('resize',fit);fit();</script>")
doc = (f'<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
       f'<title>{COMPANY} — solver frames</title>{FONT_LINK}<style>{css}</style></head><body><div class="deck">{"".join(sections)}</div>{scaler}</body></html>')
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "qa_outputs", "verdant_solver_frames.html")
open(out, "w", encoding="utf-8").write(doc)
print(f"WROTE -> {out} ({len(doc)} bytes)")
