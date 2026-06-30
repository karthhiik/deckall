"""Render 3 different decks through the LIVE renderer so the per-deck light
signature (unique per deck, consistent within deck, emotion-modulated) is visible."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

def deck(company, tagline, problem_h, sol_h, market_n, trac_n):
    return [
        {"intent":"title","headline":company,"subheadline":tagline},
        {"intent":"problem","headline":problem_h,
         "subheadline":"The cost of the status quo is measured in billions.",
         "stat_blocks":[{"value":"$23B","label":"Lost Annually"}]},
        {"intent":"solution","headline":sol_h,
         "bullets":[{"label":"Instant","detail":"Real-time under 10 seconds"},
                    {"label":"Secure","detail":"Encryption on every transfer"},
                    {"label":"Global","detail":"One API, 150+ countries"}]},
        {"intent":"market","headline":market_n,
         "stat_blocks":[{"value":market_n,"label":"TAM"},{"value":"$2.1T","label":"SAM"},{"value":"$180B","label":"SOM"}]},
        {"intent":"traction","headline":trac_n,
         "stat_blocks":[{"value":trac_n,"label":"ARR"},{"value":"2,400+","label":"Customers"},{"value":"98.7%","label":"Uptime"}]},
        {"intent":"team","headline":"Operators who've done this before",
         "team_members":[{"name":"Sarah Chen","role":"CEO","bio":"Ex-Stripe, Stanford"},
                         {"name":"Marcus Webb","role":"CTO","bio":"Ex-Google"}]},
        {"intent":"ask","headline":"$12M","subheadline":"Series A — 24 months runway",
         "use_of_funds":[{"pct":"40%","use":"Engineering"},{"pct":"35%","use":"GTM"}]},
        {"intent":"closing","headline":"Let's build the rails","subheadline":"hello@company.com"},
    ]

decks = [
    ("QuantumPay","Cross-border payments at the speed of light","fintech",
     "Cross-border payments take 3-5 days","Money that moves as fast as data","$156T","$12.8M"),
    ("HelixBio","AI that designs proteins in hours","biotech",
     "Drug discovery takes 10 years and $2B","Generative protein design","$1.6T","$8.4M"),
    ("VerdantGrid","Software that decarbonizes the grid","climate",
     "Grids waste 30% of renewable energy","AI load-balancing for clean power","$840B","$5.1M"),
    ("Lumi","The social app for spontaneous plans","consumer social dating lifestyle",
     "Making plans with friends is broken","See who's free, meet up tonight","$92B","$3.2M"),
]

from app.services.v4.rendering_engine.color_intelligence import select_palette
from app.services.v4.rendering_engine.premium_renderer import _mix_mode_for, _deck_light_signature

for company, tag, industry, ph, sh, mn, tn in decks:
    slides = deck(company, tag, ph, sh, mn, tn)
    html = render_premium_deck(slides=slides, company_name=company, industry=industry, description=tag)
    out = os.path.join("qa_outputs", f"live_{company.lower()}.html")
    open(out,"w",encoding="utf-8").write(html)
    pal = select_palette(company_name=company, headline=slides[0]["headline"], description=tag, industry=industry)
    sig = _deck_light_signature(company, slides[0], pal)
    print(f"WROTE {out:34s} palette={pal.name:16s} mix={sig['mix']:6s} angle={sig['angle']}")
