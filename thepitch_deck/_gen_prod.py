"""Generate a deck via the PRODUCTION renderer with the clean background."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

slides = [
    {"intent": "title", "headline": "QuantumPay",
     "subheadline": "Cross-border payments at the speed of light"},
    {"intent": "problem", "headline": "Cross-border payments take 3-5 days and cost up to 7% in fees",
     "subheadline": "$156 trillion moves across borders annually. Businesses lose $23B in delays and fees.",
     "stat_blocks": [{"value": "$23B", "label": "Lost Annually"}]},
    {"intent": "solution", "headline": "Payments infrastructure that moves money as fast as data",
     "bullets": [{"label": "Instant Settlement", "detail": "Real-time in under 10 seconds"},
                 {"label": "Bank-Grade Security", "detail": "End-to-end encryption"},
                 {"label": "150+ Countries", "detail": "One API for global coverage"}]},
    {"intent": "how_it_works", "headline": "Three steps to global payments",
     "bullets": [{"label": "Connect via API", "detail": ""},
                 {"label": "Convert instantly", "detail": ""},
                 {"label": "Deliver globally", "detail": ""}]},
    {"intent": "market", "headline": "$156T",
     "stat_blocks": [{"value": "$156T", "label": "Total cross-border payment volume annually"},
                     {"value": "$9.8T", "label": "TAM"}, {"value": "$2.1T", "label": "SAM"},
                     {"value": "$180B", "label": "SOM"}]},
    {"intent": "traction", "headline": "$12.8M",
     "stat_blocks": [{"value": "$12.8M", "label": "Annual Recurring Revenue"},
                     {"value": "2,400+", "label": "Businesses"},
                     {"value": "$4.2B", "label": "Processed"},
                     {"value": "98.7%", "label": "Uptime"}],
     "chart": {"data": [{"label": "Q1", "value": 2}, {"label": "Q2", "value": 4},
                        {"label": "Q3", "value": 7}, {"label": "Q4", "value": 12.8}]}},
    {"intent": "competition", "headline": "We built the infrastructure others rent",
     "bullets": [{"label": "10x faster settlement than legacy rails", "detail": ""},
                 {"label": "70% lower fees than traditional banks", "detail": ""},
                 {"label": "Single API for 150+ countries", "detail": ""},
                 {"label": "Built-in compliance for 40+ jurisdictions", "detail": ""}]},
    {"intent": "business_model", "headline": "Revenue-per-transaction with strong unit economics",
     "bullets": [{"label": "Transaction Fee", "detail": "0.5% per transfer"},
                 {"label": "FX Spread", "detail": "15-30 bps"},
                 {"label": "Enterprise SaaS", "detail": "Platform licensing"}],
     "stat_blocks": [{"value": "8.2x", "label": "LTV:CAC"},
                     {"value": "72%", "label": "Gross Margin"},
                     {"value": "4 mo", "label": "CAC Payback"}]},
    {"intent": "team", "headline": "Built by operators who've scaled global payments",
     "subheadline": "Combined 40+ years at Stripe, Google, Goldman, PayPal.",
     "team_members": [{"name": "Sarah Chen", "role": "CEO", "bio": "Ex-Stripe, Stanford MBA"},
                      {"name": "Marcus Webb", "role": "CTO", "bio": "Ex-Google, Built Gpay"},
                      {"name": "David Park", "role": "CFO", "bio": "Ex-Goldman VP"},
                      {"name": "Elena Ruiz", "role": "VP Eng", "bio": "Ex-Plaid, PayPal"}]},
    {"intent": "roadmap", "headline": "Path to $100M ARR",
     "timeline": {"events": [{"date": "Q1 2025", "title": "LATAM Expansion"},
                             {"date": "Q3 2025", "title": "$50M ARR"},
                             {"date": "Q1 2026", "title": "APAC Launch"},
                             {"date": "Q4 2026", "title": "Series B"}]}},
    {"intent": "ask", "headline": "$12M", "subheadline": "Series A Round",
     "stat_blocks": [{"value": "40%", "label": "Engineering"},
                     {"value": "35%", "label": "Go-to-Market"},
                     {"value": "25%", "label": "Compliance"}]},
]

html = render_premium_deck(slides=slides, company_name="QuantumPay",
                           industry="fintech", description="Cross-border payments infrastructure")
os.makedirs("qa_outputs", exist_ok=True)
out = os.path.join("qa_outputs", "layouts.html")
with open(out, "w", encoding="utf-8") as f:
    f.write(html)
print("WROTE", out, "LEN", len(html))
