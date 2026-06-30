"""
Streamlit Deck Preview — Renders the full NovaPay example deck
with all visual layers (backgrounds, textures, atmospheric elements, SVG charts).
Run: streamlit run preview_deck.py
"""

import json
import streamlit as st

st.set_page_config(page_title="Barise Deck Preview", layout="wide", initial_sidebar_state="collapsed")

# Load the example output
with open("example_output.json", "r") as f:
    deck = json.load(f)

# ── Custom CSS for the slide renderer ──
st.markdown("""
<style>
    .stApp { background-color: #050506; }
    .block-container { padding: 1rem 2rem; max-width: 1400px; }
    
    .slide-frame {
        position: relative;
        width: 100%;
        aspect-ratio: 16/9;
        border-radius: 12px;
        overflow: hidden;
        margin-bottom: 2rem;
        border: 1px solid rgba(255,255,255,0.06);
    }
    
    .slide-bg {
        position: absolute;
        inset: 0;
        z-index: 0;
    }
    
    .slide-texture {
        position: absolute;
        inset: 0;
        z-index: 1;
        pointer-events: none;
    }
    
    .slide-atmospheric {
        position: absolute;
        inset: 0;
        z-index: 2;
        pointer-events: none;
    }
    
    .slide-svg-chart {
        position: absolute;
        inset: 12% 8% 8%;
        z-index: 3;
        display: flex;
        align-items: center;
        justify-content: center;
        pointer-events: none;
    }
    
    .slide-content {
        position: relative;
        z-index: 10;
        display: flex;
        flex-direction: column;
        justify-content: center;
        height: 100%;
        padding: 8%;
    }
    
    .slide-headline {
        font-family: 'Space Grotesk', 'Inter', system-ui, sans-serif;
        font-weight: 600;
        color: #f8fafc;
        line-height: 1.1;
        letter-spacing: -0.02em;
        margin: 0;
        text-wrap: balance;
    }
    
    .slide-headline.center { text-align: center; }
    .slide-headline.large { font-size: clamp(1.5rem, 4vw, 3rem); }
    .slide-headline.medium { font-size: clamp(1.2rem, 3vw, 2.2rem); }
    
    .slide-subheadline {
        font-family: 'Inter', system-ui, sans-serif;
        font-weight: 400;
        color: #94a3b8;
        font-size: clamp(0.7rem, 1.5vw, 1rem);
        line-height: 1.5;
        margin-top: 0.75rem;
        max-width: 60%;
    }
    .slide-subheadline.center { text-align: center; max-width: 70%; margin-left: auto; margin-right: auto; }
    
    .slide-stats {
        display: flex;
        gap: 2rem;
        margin-top: 1.5rem;
        flex-wrap: wrap;
    }
    .slide-stats.center { justify-content: center; }
    
    .stat-block {
        text-align: left;
    }
    .stat-block.center { text-align: center; }
    
    .stat-value {
        font-family: 'Space Grotesk', system-ui;
        font-size: clamp(1.2rem, 3vw, 2.5rem);
        font-weight: 700;
        color: #f8fafc;
        line-height: 1;
    }
    
    .stat-label {
        font-family: 'Inter', system-ui;
        font-size: clamp(0.55rem, 1vw, 0.75rem);
        color: #64748b;
        margin-top: 0.3rem;
        max-width: 160px;
    }
    
    .feature-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 1rem;
        margin-top: 1.5rem;
    }
    
    .feature-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 10px;
        padding: 1.2rem;
    }
    
    .feature-label {
        font-family: 'Inter', system-ui;
        font-size: 0.8rem;
        font-weight: 600;
        color: #f8fafc;
        margin-bottom: 0.4rem;
    }
    
    .feature-detail {
        font-family: 'Inter', system-ui;
        font-size: 0.65rem;
        color: #94a3b8;
        line-height: 1.4;
    }
    
    .team-grid {
        display: grid;
        grid-template-columns: repeat(3, 1fr);
        gap: 1rem;
        margin-top: 1.5rem;
    }
    
    .team-card {
        background: rgba(255,255,255,0.03);
        border: 1px solid rgba(255,255,255,0.06);
        border-radius: 10px;
        padding: 1.2rem;
    }
    
    .team-name {
        font-family: 'Space Grotesk', system-ui;
        font-size: 0.85rem;
        font-weight: 600;
        color: #f8fafc;
    }
    
    .team-role {
        font-size: 0.65rem;
        color: #38bdf8;
        margin-bottom: 0.4rem;
    }
    
    .team-bio {
        font-size: 0.6rem;
        color: #94a3b8;
        line-height: 1.4;
    }
    
    .slide-body {
        font-family: 'Inter', system-ui;
        font-size: clamp(0.65rem, 1.2vw, 0.85rem);
        color: #cbd5e1;
        line-height: 1.6;
        margin-top: 1rem;
        max-width: 65%;
    }
    
    .slide-meta {
        display: flex;
        align-items: center;
        gap: 0.5rem;
        margin-bottom: 0.5rem;
        font-size: 0.6rem;
        color: #475569;
        font-family: 'JetBrains Mono', monospace;
        letter-spacing: 0.05em;
    }
    
    .intent-badge {
        background: rgba(56, 189, 248, 0.08);
        color: #38bdf8;
        padding: 0.15rem 0.5rem;
        border-radius: 4px;
        font-size: 0.55rem;
        text-transform: uppercase;
        letter-spacing: 0.1em;
    }
</style>
<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@400;500;600;700&family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400&display=swap" rel="stylesheet">
""", unsafe_allow_html=True)

# ── Header ──
st.markdown("""
<div style="text-align:center; padding: 2rem 0 1rem;">
    <p style="font-size:0.7rem; color:#475569; letter-spacing:0.15em; text-transform:uppercase; margin-bottom:0.5rem;">BARISE · DECK PREVIEW</p>
    <h1 style="font-family:'Space Grotesk',system-ui; color:#f8fafc; font-size:2rem; font-weight:600; margin:0;">NovaPay — Series A Pitch</h1>
    <p style="color:#64748b; font-size:0.85rem; margin-top:0.5rem;">10 slides · Standard mode · Score: 9.4/10 · Generated in 28.4s</p>
</div>
""", unsafe_allow_html=True)

st.markdown("<hr style='border:none; border-top:1px solid rgba(255,255,255,0.06); margin: 1rem 0 2rem;'>", unsafe_allow_html=True)


def render_background_css(layers):
    """Convert background_layers to CSS background-image string."""
    gradients = []
    for layer in layers:
        t = layer.get("type", "")
        color = layer.get("color", "#38bdf8")
        opacity = layer.get("opacity", 1.0)
        opacity_hex = f"{int(opacity * 255):02x}" if opacity < 1 else ""
        
        if t == "linear-gradient":
            angle = layer.get("angle", 135)
            fr = layer.get("from", "#07090e")
            to = layer.get("to", "#111827")
            gradients.append(f"linear-gradient({angle}deg, {fr}{opacity_hex}, {to}{opacity_hex})")
        elif t in ("radial-mesh", "radial-gradient"):
            x = layer.get("x", 0.5)
            y = layer.get("y", 0.5)
            gradients.append(f"radial-gradient(ellipse at {x*100:.0f}% {y*100:.0f}%, {color}{opacity_hex} 0%, transparent 60%)")
        elif t == "grid":
            size = layer.get("size", 48)
            gradients.append(f"repeating-linear-gradient(90deg, {color}{opacity_hex} 0px, {color}{opacity_hex} 1px, transparent 1px, transparent {size}px)")
            gradients.append(f"repeating-linear-gradient(0deg, {color}{opacity_hex} 0px, {color}{opacity_hex} 1px, transparent 1px, transparent {size}px)")
    
    return ", ".join(reversed(gradients)) if gradients else "linear-gradient(135deg, #07090e, #111827)"


def render_slide(slide, index):
    """Render one slide with all visual layers."""
    props = slide.get("props", {})
    layout_params = props.get("layoutParams", {})
    
    headline = props.get("headline", slide.get("headline", ""))
    subheadline = props.get("subheadline", slide.get("subheadline", ""))
    intent = slide.get("intent", "")
    kit_id = slide.get("kit_id", "")
    alignment = layout_params.get("headline_alignment", "left")
    
    # Background
    bg_layers = layout_params.get("background_layers", [])
    bg_css = render_background_css(bg_layers)
    
    # Texture
    texture = props.get("industryTexture", {})
    texture_css = texture.get("css_pattern", "") if texture else ""
    texture_opacity = texture.get("opacity", 0.03) if texture else 0
    texture_size = texture.get("size", "100% 32px") if texture else ""
    
    # Atmospheric element
    atmo = props.get("atmosphericElement", {})
    atmo_svg = atmo.get("svg", "") if atmo else ""
    atmo_opacity = atmo.get("opacity", 0.08) if atmo else 0
    atmo_blend = atmo.get("blend_mode", "normal") if atmo else "normal"
    
    # SVG chart
    svg_viz = props.get("svgVisualization", "")
    
    # Content rendering based on kit
    content_html = ""
    align_class = "center" if alignment == "center" else ""
    size_class = "large" if intent in ("title", "ask", "closing") else "medium"
    
    # Headline + subheadline
    content_html += f'<h2 class="slide-headline {align_class} {size_class}">{headline}</h2>'
    if subheadline:
        content_html += f'<p class="slide-subheadline {align_class}">{subheadline}</p>'
    
    # Stats
    stats = props.get("stats", [])
    if stats:
        stats_html = "".join(
            f'<div class="stat-block {align_class}"><div class="stat-value">{s.get("value","")}</div><div class="stat-label">{s.get("label","")}</div></div>'
            for s in stats
        )
        content_html += f'<div class="slide-stats {align_class}">{stats_html}</div>'
    
    # Features
    features = props.get("features", [])
    if features:
        cards = "".join(
            f'<div class="feature-card"><div class="feature-label">{f.get("label","")}</div><div class="feature-detail">{f.get("detail","")}</div></div>'
            for f in features
        )
        content_html += f'<div class="feature-grid">{cards}</div>'
    
    # Team
    members = props.get("members", [])
    if members:
        cards = "".join(
            f'<div class="team-card"><div class="team-name">{m.get("name","")}</div><div class="team-role">{m.get("role","")}</div><div class="team-bio">{m.get("bio","")}</div></div>'
            for m in members
        )
        content_html += f'<div class="team-grid">{cards}</div>'
    
    # Body text (for narrative competition slides)
    body = props.get("body", "")
    if body and not stats and not features and not members:
        content_html += f'<div class="slide-body">{body}</div>'
    
    # Assemble the slide
    html = f"""
    <div class="slide-meta">
        <span class="intent-badge">{intent}</span>
        <span>{kit_id} · Slide {index + 1}/10</span>
    </div>
    <div class="slide-frame">
        <div class="slide-bg" style="background: {bg_css};"></div>
        <div class="slide-texture" style="background-image: {texture_css}; background-size: {texture_size}; opacity: {texture_opacity};"></div>
        <div class="slide-atmospheric" style="opacity: {atmo_opacity}; mix-blend-mode: {atmo_blend};">{atmo_svg}</div>
        {"<div class='slide-svg-chart'>" + svg_viz + "</div>" if svg_viz else ""}
        <div class="slide-content">
            {content_html}
        </div>
    </div>
    """
    st.markdown(html, unsafe_allow_html=True)


# ── Render all slides ──
slides = deck.get("compiled_slides", [])
for i, slide in enumerate(slides):
    render_slide(slide, i)

# ── Footer ──
st.markdown("""
<div style="text-align:center; padding:2rem 0; border-top:1px solid rgba(255,255,255,0.06); margin-top:2rem;">
    <p style="color:#475569; font-size:0.7rem;">Generated by Barise Deck Builder · OKLCH color science · CVD-safe chart palette · 12 style families · 20 visual directions · Spring physics animations</p>
</div>
""", unsafe_allow_html=True)
