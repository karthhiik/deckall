"""Quick test: compile a single title slide and render to standalone HTML file."""
import sys
sys.path.insert(0, ".")

from app.services.v4.slide_compiler import _compile_one
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.design_resolver import resolve_design_tokens
from app.services.v4.html_transformer import render_standalone_document

# Resolve design tokens (same as the pipeline does)
tokens = resolve_design_tokens(
    design_profile={"visual_direction": "midnight_navy"},
    purpose="pitch_deck",
    industry="ai",
    mode="premium",
)
design_tokens_dict = tokens.to_dict()

# Create a fake slide
slide = GeneratedSlide(
    index=0,
    intent="title",
    layout="hero",
    headline="AI models fail silently.\nWe make them loud.",
    subheadline="Real-time observability for LLM deployments. Detect hallucinations, drift, and latency before your users do.",
    bullets=[],
    body="",
    stat_blocks=[
        {"value": "$12M", "label": "ARR"},
        {"value": "280%", "label": "YoY"},
        {"value": "2,400", "label": "Deployments monitored"},
        {"value": "99.97%", "label": "Uptime"},
    ],
    quote=None,
    chart=None,
    table=None,
    timeline=None,
    comparison=None,
    diagram=None,
    image_prompt="",
    image_url="",
    image_source="",
    image_position="",
    image_intent="",
    speaker_notes="",
    citations=[],
    links=[],
    team_members=[],
    icons=[],
    layout_params={},
    requires_user_input=False,
    user_input_kind="",
    user_input_reason="",
)

# Compile the slide
compiled = _compile_one(
    slide=slide,
    image_url=None,
    deck_title="Nexus AI — Series B",
    company_icon_url=None,
    deck_index=0,
    deck_total=10,
    design_tokens=design_tokens_dict,
)

# Get the html_css_js artifact
artifact = compiled.get("artifacts", {}).get("html_css_js")
if artifact:
    html_doc = render_standalone_document(artifact)
    with open("test_slide_output.html", "w", encoding="utf-8") as f:
        f.write(html_doc)
    print(f"✅ Written to test_slide_output.html ({len(html_doc)} bytes)")
    print(f"   Kit: {compiled.get('kit_component')}")
    print(f"   Has CSS: {bool(artifact.get('css'))}")
    print(f"   CSS length: {len(artifact.get('css', ''))}")
    # Check if design tokens are in the CSS
    css = artifact.get("css", "")
    has_tokens = "--color-primary" in css or "--color-background" in css
    print(f"   Has design tokens in CSS: {has_tokens}")
    if has_tokens:
        # Extract a few values
        import re
        bg_match = re.search(r'--color-background:\s*([^;]+)', css)
        primary_match = re.search(r'--color-primary:\s*([^;]+)', css)
        if bg_match:
            print(f"   Background color: {bg_match.group(1).strip()}")
        if primary_match:
            print(f"   Primary color: {primary_match.group(1).strip()}")
else:
    print("❌ No html_css_js artifact produced")
    print(f"   Kit: {compiled.get('kit_component')}")
    print(f"   Artifacts keys: {list(compiled.get('artifacts', {}).keys())}")
