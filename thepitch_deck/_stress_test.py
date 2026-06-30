#!/usr/bin/env python3
"""Multi-industry stress test for the deterministic premium renderer.

Renders the same 12-slide structure across 4 very different domains to prove:
  - palette varies by industry (color_intelligence)
  - font pairing varies by visual direction (typography_engine)
  - illustration concept varies sensibly (concept_art)
  - layout survives different content lengths (verified by the QA harnesses)

Writes qa_outputs/stress_<key>.html for each, then prints the chosen
palette / visual-direction / fonts so we can eyeball the variety.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).parent
sys.path.insert(0, str(ROOT))

from app.services.v4.rendering_engine.premium_renderer import render_premium_deck, _visual_direction_for, _fonts_for_direction
from app.services.v4.rendering_engine.color_intelligence import select_palette


def build(c: dict) -> list[dict]:
    return [
        {"intent": "title", "industry": c["kicker"], "headline": c["company"],
         "subheadline": c["tagline"], "tagline": c["sub"]},
        {"intent": "problem", "headline": c["prob_h"], "stat": c["prob_stat"], "bullets": c["prob_b"]},
        {"intent": "solution", "headline": c["sol_h"], "subheadline": c["sol_sub"], "bullets": c["sol_b"]},
        {"intent": "how_it_works", "headline": c["how_h"], "steps": c["steps"]},
        {"intent": "market", "headline": c["mkt_h"], "chart_data": c["mkt_data"],
         "tam": c["tam"], "tam_label": c["tam_l"]},
        {"intent": "traction", "headline": c["trac_h"], "stats": c["trac"]},
        {"intent": "business_model", "headline": c["biz_h"], "metrics": c["metrics"], "pricing": c["pricing"]},
        {"intent": "competition", "headline": c["comp_h"], "us_label": c["company"],
         "them_label": c["them"], "comparison": c["cmp"]},
        {"intent": "team", "headline": c["team_h"], "members": c["team"]},
        {"intent": "roadmap", "headline": c["road_h"], "current_index": 2, "milestones": c["miles"]},
        {"intent": "financials", "headline": c["fin_h"], "before_after": c["ba"]},
        {"intent": "ask", "headline": c["ask_h"], "subheadline": c["ask_sub"], "use_of_funds": c["funds"]},
        {"intent": "closing", "headline": c["company"], "subheadline": c["close"], "contact": c["contact"]},
    ]


DECKS = {
    "fintech": {
        "company": "NovaPay", "industry": "fintech", "kicker": "Fintech · Payments",
        "tagline": "Payments infrastructure for emerging markets",
        "sub": "One API. Every rail. Instant settlement.",
        "desc": "Cross-border payments and settlement infrastructure for banks and fintechs",
        "prob_h": "Cross-border payments still take 3 days and lose 7% to fees",
        "prob_stat": {"value": "$1.9T", "label": "Lost annually to payment friction worldwide"},
        "prob_b": ["Correspondent banking adds 2-4 intermediaries", "FX spreads hidden in every transfer",
                   "SMBs wait days for working capital"],
        "sol_h": "One API for instant, transparent settlement",
        "sol_sub": "Direct rails, real-time FX, full audit trail",
        "sol_b": ["Settle in seconds across 40+ corridors", "Transparent FX at interbank rates",
                  "Bank-grade compliance built in"],
        "how_h": "Connect. Route. Settle.",
        "steps": [{"title": "Connect", "desc": "Single API integration in days"},
                  {"title": "Route", "desc": "Smart routing across optimal rails"},
                  {"title": "Settle", "desc": "Real-time settlement with proof"}],
        "mkt_h": "The payments infrastructure market is expanding",
        "mkt_data": [{"year": "2023", "value": 12}, {"year": "2024", "value": 19},
                     {"year": "2025", "value": 31}, {"year": "2026", "value": 48}, {"year": "2027", "value": 72}],
        "tam": "$280B", "tam_l": "Payments infrastructure TAM by 2030",
        "trac_h": "Moving real money at scale",
        "trac": [{"value": "$4.1B", "label": "Annualized payment volume"},
                 {"value": "190", "label": "Bank & fintech partners"},
                 {"value": "42", "label": "Currency corridors"}],
        "biz_h": "Take rate + FX margin",
        "metrics": [{"label": "ARR", "value": "$22M"}, {"label": "Net revenue retention", "value": "148%"},
                    {"label": "Gross margin", "value": "78%"}],
        "pricing": [{"tier": "Transaction", "price": "0.4% per transfer"}, {"tier": "FX", "price": "0.2% spread"}],
        "comp_h": "Why we win", "them": "Legacy Rails",
        "cmp": [{"us": "Seconds to settle", "them": "2-3 day settlement"},
                {"us": "Interbank FX", "them": "Opaque spreads"},
                {"us": "One API, 42 corridors", "them": "Per-corridor integrations"}],
        "team_h": "Built by payments operators",
        "team": [{"name": "Sara Okonkwo", "role": "CEO", "bio": "Ex-Stripe, led EMEA payments"},
                 {"name": "Daniel Roth", "role": "CTO", "bio": "Ex-Adyen, built settlement core"},
                 {"name": "Mei Lin", "role": "Chief Risk", "bio": "Ex-Visa, 15y in compliance"}],
        "road_h": "Path to global coverage",
        "miles": [{"year": "2022", "event": "Founded, seed"}, {"year": "2023", "event": "10 corridors live"},
                  {"year": "2024", "event": "$1B volume"}, {"year": "2026", "event": "100 corridors"},
                  {"year": "2028", "event": "Global coverage"}],
        "fin_h": "Faster, cheaper, transparent",
        "ba": [{"label": "Settlement time", "before": 72, "after": 1, "unit": "h"},
               {"label": "Cost per transfer", "before": 7, "after": 0.6, "unit": "%"},
               {"label": "Transparency", "before": 40, "after": 99, "unit": "%"}],
        "ask_h": "$45M", "ask_sub": "Series B — scaling to 100 corridors by 2027",
        "funds": [{"pct": "45%", "use": "Corridor expansion"}, {"pct": "35%", "use": "Compliance & licensing"},
                  {"pct": "20%", "use": "Engineering"}],
        "close": "Payments without borders.", "contact": "sara@novapay.io",
    },
    "ai": {
        "company": "Cortex", "industry": "ai", "kicker": "AI · Inference",
        "tagline": "Real-time observability for production AI",
        "sub": "Catch hallucinations before your users do.",
        "desc": "AI inference monitoring platform detecting hallucinations, drift and latency",
        "prob_h": "73% of enterprises can't tell when their AI is wrong",
        "prob_stat": {"value": "$640B", "label": "Projected enterprise AI spend exposed to silent failures"},
        "prob_b": ["Hallucinations slip into production unseen", "Model drift degrades quality over weeks",
                   "Latency spikes break user trust"],
        "sol_h": "Observability built for inference, not infra",
        "sol_sub": "Real-time scoring of every model response",
        "sol_b": ["Score every response for hallucination risk", "Detect drift across model versions",
                  "Trace latency to the token"],
        "how_h": "Instrument. Score. Alert.",
        "steps": [{"title": "Instrument", "desc": "One SDK line wraps any model call"},
                  {"title": "Score", "desc": "ML evaluators grade each response"},
                  {"title": "Alert", "desc": "Real-time alerts to your team"}],
        "mkt_h": "AI observability is a new category",
        "mkt_data": [{"year": "2023", "value": 3}, {"year": "2024", "value": 8},
                     {"year": "2025", "value": 17}, {"year": "2026", "value": 34}, {"year": "2027", "value": 61}],
        "tam": "$95B", "tam_l": "AI observability TAM by 2030",
        "trac_h": "Watching production AI at scale",
        "trac": [{"value": "2,400", "label": "Enterprise deployments monitored"},
                 {"value": "$14M", "label": "ARR"}, {"value": "310%", "label": "YoY growth"}],
        "biz_h": "Usage-based platform pricing",
        "metrics": [{"label": "ARR", "value": "$14M"}, {"label": "Net revenue retention", "value": "171%"},
                    {"label": "Gross margin", "value": "84%"}],
        "pricing": [{"tier": "Platform", "price": "$0.001 / call"}, {"tier": "Enterprise", "price": "Annual contract"}],
        "comp_h": "Why we win", "them": "Generic APM",
        "cmp": [{"us": "Inference-native scoring", "them": "Infra metrics only"},
                {"us": "Hallucination detection", "them": "No quality signal"},
                {"us": "Any model, any cloud", "them": "Vendor-locked"}],
        "team_h": "From the labs that built the models",
        "team": [{"name": "Dr. Ivan Petrov", "role": "CEO", "bio": "Ex-Google Brain, 40+ papers"},
                 {"name": "Lena Costa", "role": "CTO", "bio": "Ex-Datadog, scaled observability"},
                 {"name": "Omar Haddad", "role": "Chief Scientist", "bio": "Ex-OpenAI, eval research"}],
        "road_h": "Path to the AI control plane",
        "miles": [{"year": "2023", "event": "Founded"}, {"year": "2024", "event": "Series A"},
                  {"year": "2025", "event": "2,400 deployments"}, {"year": "2026", "event": "Auto-rollback"},
                  {"year": "2028", "event": "Full AI control plane"}],
        "fin_h": "Fewer incidents, faster fixes",
        "ba": [{"label": "Undetected failures", "before": 73, "after": 4, "unit": "%"},
               {"label": "Time to detect", "before": 14, "after": 1, "unit": "d"},
               {"label": "Model uptime", "before": 95, "after": 99.9, "unit": "%"}],
        "ask_h": "$50M", "ask_sub": "Series B — automated rollback & compliance",
        "funds": [{"pct": "50%", "use": "R&D"}, {"pct": "30%", "use": "Go-to-market"}, {"pct": "20%", "use": "Operations"}],
        "close": "Trust your AI in production.", "contact": "ivan@cortex.ai",
    },
    "consumer": {
        "company": "Lumi", "industry": "consumer wellness lifestyle app", "kicker": "Consumer · Wellness",
        "tagline": "Your daily ritual, reimagined",
        "sub": "Mindful habits that actually stick.",
        "desc": "Consumer wellness and habit app for Gen Z lifestyle and community",
        "prob_h": "92% of wellness apps are abandoned within 30 days",
        "prob_stat": {"value": "260M", "label": "People who quit a wellness app last year"},
        "prob_b": ["Streak guilt drives users away", "Generic plans ignore real life",
                   "No community, no accountability"],
        "sol_h": "Habits that flex with your life",
        "sol_sub": "Adaptive rituals + a community that shows up",
        "sol_b": ["Plans that adapt when life happens", "Micro-rituals under 2 minutes",
                  "Friends and circles keep you going"],
        "how_h": "Reflect. Ritual. Reconnect.",
        "steps": [{"title": "Reflect", "desc": "A 30-second daily check-in"},
                  {"title": "Ritual", "desc": "Bite-size habits matched to your mood"},
                  {"title": "Reconnect", "desc": "Share wins with your circle"}],
        "mkt_h": "Consumer wellness is exploding",
        "mkt_data": [{"year": "2023", "value": 24}, {"year": "2024", "value": 33},
                     {"year": "2025", "value": 46}, {"year": "2026", "value": 63}, {"year": "2027", "value": 88}],
        "tam": "$1.5T", "tam_l": "Global wellness market by 2030",
        "trac_h": "Loved daily",
        "trac": [{"value": "3.1M", "label": "Monthly active users"},
                 {"value": "68%", "label": "D30 retention"}, {"value": "4.9", "label": "App Store rating"}],
        "biz_h": "Freemium + premium subscription",
        "metrics": [{"label": "ARR", "value": "$18M"}, {"label": "Free-to-paid", "value": "9%"},
                    {"label": "Gross margin", "value": "88%"}],
        "pricing": [{"tier": "Free", "price": "$0"}, {"tier": "Premium", "price": "$9 / month"}],
        "comp_h": "Why we win", "them": "Streak Apps",
        "cmp": [{"us": "Adapts to your life", "them": "Rigid streaks"},
                {"us": "Community built in", "them": "Solo grind"},
                {"us": "68% D30 retention", "them": "<15% retention"}],
        "team_h": "Builders who get the culture",
        "team": [{"name": "Aria Nakamura", "role": "CEO", "bio": "Ex-Headspace, product lead"},
                 {"name": "Tomas Berg", "role": "CTO", "bio": "Ex-TikTok, growth systems"},
                 {"name": "Priya Sharma", "role": "Head of Community", "bio": "Built 2M-member communities"}],
        "road_h": "From app to movement",
        "miles": [{"year": "2023", "event": "Launched"}, {"year": "2024", "event": "1M users"},
                  {"year": "2025", "event": "3M users"}, {"year": "2026", "event": "Creator platform"},
                  {"year": "2028", "event": "Global brand"}],
        "fin_h": "Stickier than the category",
        "ba": [{"label": "D30 retention", "before": 15, "after": 68, "unit": "%"},
               {"label": "Sessions / week", "before": 2, "after": 11, "unit": ""},
               {"label": "Free-to-paid", "before": 2, "after": 9, "unit": "%"}],
        "ask_h": "$30M", "ask_sub": "Series A — creator platform & global launch",
        "funds": [{"pct": "40%", "use": "Growth & creators"}, {"pct": "35%", "use": "Product"}, {"pct": "25%", "use": "Community"}],
        "close": "Make wellness a ritual.", "contact": "aria@lumi.app",
    },
    "healthcare": {
        "company": "VitalSync", "industry": "healthcare", "kicker": "Healthcare · Diagnostics",
        "tagline": "Early warning for critical patients",
        "sub": "Catch deterioration hours before it happens.",
        "desc": "Clinical AI for early detection of patient deterioration in hospitals",
        "prob_h": "Patient deterioration is caught too late on the ward",
        "prob_stat": {"value": "200K", "label": "Preventable deaths yearly from delayed escalation"},
        "prob_b": ["Vitals checked every 4-8 hours miss the window", "Alarm fatigue buries real signals",
                   "Rapid response teams arrive late"],
        "sol_h": "Continuous risk scoring at the bedside",
        "sol_sub": "Real-time deterioration prediction from existing monitors",
        "sol_b": ["Predicts deterioration up to 8 hours early", "Cuts false alarms by 60%",
                  "Integrates with any patient monitor"],
        "how_h": "Stream. Predict. Escalate.",
        "steps": [{"title": "Stream", "desc": "Connect to bedside monitors"},
                  {"title": "Predict", "desc": "Risk models score every minute"},
                  {"title": "Escalate", "desc": "Alert the right team early"}],
        "mkt_h": "Clinical AI is reaching the ward",
        "mkt_data": [{"year": "2023", "value": 6}, {"year": "2024", "value": 11},
                     {"year": "2025", "value": 19}, {"year": "2026", "value": 30}, {"year": "2027", "value": 47}],
        "tam": "$120B", "tam_l": "Clinical AI market by 2030",
        "trac_h": "Proven on the ward",
        "trac": [{"value": "640K", "label": "Patients monitored"},
                 {"value": "58", "label": "Hospitals live"}, {"value": "31%", "label": "Fewer code blues"}],
        "biz_h": "Per-bed SaaS",
        "metrics": [{"label": "ARR", "value": "$11M"}, {"label": "Net revenue retention", "value": "139%"},
                    {"label": "Gross margin", "value": "76%"}],
        "pricing": [{"tier": "Standard", "price": "$60 / bed / mo"}, {"tier": "Enterprise", "price": "Health-system license"}],
        "comp_h": "Why we win", "them": "Threshold Alarms",
        "cmp": [{"us": "8h early prediction", "them": "Reactive thresholds"},
                {"us": "60% fewer false alarms", "them": "Alarm fatigue"},
                {"us": "Any monitor", "them": "Single-vendor"}],
        "team_h": "Clinicians and ML engineers",
        "team": [{"name": "Dr. Hannah Reed", "role": "CEO", "bio": "ICU physician, Johns Hopkins"},
                 {"name": "Wei Zhang", "role": "CTO", "bio": "Ex-Google Health, clinical ML"},
                 {"name": "Dr. Luis Ortega", "role": "CMO", "bio": "20y critical care, FDA pathways"}],
        "road_h": "Path to standard of care",
        "miles": [{"year": "2022", "event": "Founded"}, {"year": "2023", "event": "FDA clearance"},
                  {"year": "2024", "event": "58 hospitals"}, {"year": "2026", "event": "300 hospitals"},
                  {"year": "2028", "event": "Standard of care"}],
        "fin_h": "Earlier detection, better outcomes",
        "ba": [{"label": "Lead time", "before": 0, "after": 8, "unit": "h"},
               {"label": "False alarms", "before": 100, "after": 40, "unit": "%"},
               {"label": "Code blues", "before": 100, "after": 69, "unit": "%"}],
        "ask_h": "$40M", "ask_sub": "Series B — 300 hospitals and new care settings",
        "funds": [{"pct": "45%", "use": "Clinical & regulatory"}, {"pct": "35%", "use": "Sales"}, {"pct": "20%", "use": "R&D"}],
        "close": "Save the hours that matter.", "contact": "hannah@vitalsync.health",
    },
}


def main() -> None:
    out_dir = ROOT / "qa_outputs"
    out_dir.mkdir(parents=True, exist_ok=True)
    print(f"{'DECK':<12}{'PALETTE':<18}{'DIRECTION':<18}{'FONTS':<34}{'FILE'}")
    print("-" * 100)
    for key, cfg in DECKS.items():
        pal = select_palette(company_name=cfg["company"], headline=cfg["prob_h"],
                             description=cfg["desc"], industry=cfg["industry"])
        direction = _visual_direction_for(pal)
        head_font, body_font, _w = _fonts_for_direction(direction)
        html = render_premium_deck(
            slides=build(cfg), company_name=cfg["company"],
            industry=cfg["industry"], description=cfg["desc"],
        )
        fpath = out_dir / f"stress_{key}.html"
        fpath.write_text(html, encoding="utf-8")
        fonts = f'{head_font}/{body_font}'
        print(f"{key:<12}{pal.name:<18}{direction:<18}{fonts:<34}{fpath.name}")


if __name__ == "__main__":
    main()
