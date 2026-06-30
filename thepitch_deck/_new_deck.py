"""Fresh deck, all-new values, healthcare-AI domain — exercises the wired
rendering stack (palette/font intelligence, OKLab background, editorial
traction frame + seeded viz slot, payback curve, capability matrix)."""
import sys
sys.path.insert(0, ".")
from app.services.v4.rendering_engine import premium_renderer as pr

slides = [
    {"intent": "title", "kind": "title",
     "headline": "Veluna",
     "tagline": "Catch chronic disease years before symptoms",
     "kicker": "Health AI · Seed"},

    {"intent": "problem",
     "headline": "1 in 3 chronic conditions is caught too late to reverse",
     "subheadline": "By the time symptoms appear, the cheapest window to intervene has already closed.",
     "bullets": [
         "Routine bloodwork misses early metabolic drift",
         "Late diagnosis triples lifetime cost of care",
         "Primary-care doctors have 12 minutes per patient",
     ]},

    {"intent": "solution",
     "headline": "An AI that reads risk in routine labs — 3 years early",
     "subheadline": "Veluna turns the bloodwork patients already get into an early-warning signal.",
     "bullets": [
         "Risk score from standard lab panels, no new tests",
         "Flags the 9 conditions that cost the system most",
         "Fits into the visit clinicians already run",
     ]},

    {"intent": "market",
     "headline": "A $1.2T preventable-disease market we enter through labs",
     "chart_data": [
         {"label": "TAM", "value": 1200, "display": "$1.2T"},
         {"label": "SAM", "value": 180, "display": "$180B"},
         {"label": "SOM", "value": 14, "display": "$14B"},
     ],
     "tam": "$1.2T"},

    {"intent": "traction",
     "headline": "From 3 clinics to 140 in a year",
     "stats": [
         {"value": "+31%", "label": "MoM clinic growth"},
         {"value": "140", "label": "clinics live"},
         {"value": "94%", "label": "annual retention"},
     ],
     "chart_data": [
         {"year": "Q1", "value": 8, "display": "$8K"},
         {"year": "Q2", "value": 26, "display": "$26K"},
         {"year": "Q3", "value": 61, "display": "$61K"},
         {"year": "Q4", "value": 132, "display": "$132K"},
     ]},

    {"intent": "business_model",
     "headline": "Profitable per clinic in under five months",
     "metrics": [
         {"value": "6.4\u00d7", "label": "LTV : CAC"},
         {"value": "5 mo", "label": "CAC payback"},
         {"value": "81%", "label": "Gross margin"},
         {"value": "119%", "label": "Net revenue retention"},
     ],
     "pricing": [
         {"price": "$0", "tier": "Pilot"},
         {"price": "$1,200/mo", "tier": "Per clinic"},
         {"price": "Custom", "tier": "Health system"},
     ]},

    {"intent": "competition",
     "headline": "We win on the axis that changes outcomes",
     "us_label": "Veluna", "them_label": "Legacy diagnostics",
     "comparison": [
         {"feature": "Lead time to risk", "us": "3 years early", "them": "At symptom onset"},
         {"feature": "New tests required", "us": "None", "them": "Specialist panel"},
         {"feature": "Clinician workflow fit", "us": "In-visit", "them": "Separate referral"},
         {"feature": "Conditions covered", "us": "9 high-cost", "them": "20+ broad"},
         {"feature": "Regulatory track record", "us": "Early", "them": "Decades", "concede": True},
     ]},

    {"intent": "financials",
     "headline": "A path to $40M ARR by 2028",
     "chart_data": [
         {"year": "2025", "value": 0.5, "display": "$0.5M"},
         {"year": "2026", "value": 4, "display": "$4M"},
         {"year": "2027", "value": 15, "display": "$15M"},
         {"year": "2028", "value": 40, "display": "$40M"},
     ]},

    {"intent": "team",
     "headline": "Clinicians and ML researchers who've shipped in regulated health",
     "members": [
         {"name": "Dr. Lena Ortiz", "role": "CEO · ex-Mayo Clinic, MD/PhD"},
         {"name": "Sam Whitfield", "role": "CTO · ex-Tempus ML"},
         {"name": "Aisha Rahman", "role": "Head of Regulatory · ex-FDA reviewer"},
     ]},

    {"intent": "ask",
     "headline": "Raising $4M to reach 600 clinics and FDA submission",
     "subheadline": "18 months of runway to clinical validation at scale.",
     "use_of_funds": [
         {"label": "Clinical & regulatory", "value": 45},
         {"label": "Engineering", "value": 35},
         {"label": "Clinic go-to-market", "value": 20},
     ]},

    {"intent": "closing",
     "headline": "Move the diagnosis years earlier",
     "subheadline": "Veluna — prevention, from the labs patients already get.",
     "contact": "lena@veluna.health"},
]

html = pr.render_premium_deck(
    slides, company_name="Veluna", industry="healthcare",
    description="AI early-detection of chronic disease from routine labs",
)
open("qa_outputs/veluna_deck.html", "w", encoding="utf-8").write(html)
print("wrote qa_outputs/veluna_deck.html", len(html), "bytes,", len(slides), "slides")
