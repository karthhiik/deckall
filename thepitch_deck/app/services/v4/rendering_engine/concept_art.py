"""
Concept Art — premium isometric line illustrations (Chronicle/Linear/Stripe grade).

Ported from the proven parametric generators in tests/elegant_illustrations.html and
tests/iso_lab.html, recolored for the dark premium theme: accent gradient strokes,
soft glow filter, faint accent fills over dark faces. Plus a few relevant custom
concepts (carbon capture, network) that the iso vocabulary doesn't cover.

Principles enforced (ILLUSTRATION_BIBLE.md):
  - consistent ~1.3px stroke, exact 30° isometric geometry, minimal fills
  - single accent colour, zero human figures, abstract geometry
  - subtle continuous motion (gears turn, cores pulse), never gratuitous

Deterministic SMIL/SVG — zero JS, zero API, replays on slide-enter (reveal()).
"""

from __future__ import annotations
import itertools
import math

_uid = itertools.count(1)

# concept -> keyword triggers (priority order)
_KEYWORDS: list[tuple[str, list[str]]] = [
    ("capture", ["capture", "co2", "co₂", "carbon", "air", "removal", "emission",
                 "climate", "dac", "sequester", "atmosphere", "scrub"]),
    ("verify", ["verify", "verified", "audit", "trust", "secure", "security", "proof",
                "permanence", "compliance", "blockchain", "registry", "certif", "mrv", "tamper"]),
    ("ai", ["ai", "ml", "model", "inference", "neural", "chip", "processor", "compute", "gpt", "llm"]),
    ("automation", ["automate", "automation", "workflow", "operations", "orchestrate",
                    "pipeline", "process", "efficiency", "seamless"]),
    ("infrastructure", ["infrastructure", "server", "stack", "scale", "capacity",
                        "cloud", "hosting", "data center", "database", "storage"]),
    ("growth", ["growth", "market", "revenue", "traction", "arr", "compound",
                "expand", "momentum", "trajectory"]),
    ("network", ["network", "marketplace", "trade", "connect", "platform", "buyers",
                 "credits", "ecosystem", "integration", "api", "distributed", "mesh"]),
    ("cycle", ["cycle", "continuous", "loop", "recurring", "iteration", "feedback", "circular"]),
    ("energy", ["energy", "solar", "power", "grid", "renewable", "battery", "electric", "watt"]),
]


def concept_for(intent: str, headline: str = "", bullets: list | None = None) -> str:
    corpus = " ".join([
        str(intent or ""), str(headline or ""),
        " ".join(str(b) for b in (bullets or [])),
    ]).lower()
    for name, kws in _KEYWORDS:
        if any(k in corpus for k in kws):
            return name
    return {
        "solution": "verify", "problem": "capture", "market": "growth",
        "traction": "growth", "business_model": "network", "how_it_works": "automation",
    }.get(str(intent or "").lower(), "cycle")


def _defs(u: str, A: str, M: str) -> str:
    return (
        f'<defs>'
        f'<linearGradient id="g{u}" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{A}"/><stop offset="1" stop-color="{M}"/></linearGradient>'
        f'<radialGradient id="rg{u}" cx="0.5" cy="0.5" r="0.5">'
        f'<stop offset="0" stop-color="{A}" stop-opacity="0.28"/>'
        f'<stop offset="1" stop-color="{A}" stop-opacity="0"/></radialGradient>'
        f'<filter id="gl{u}" x="-60%" y="-60%" width="220%" height="220%">'
        f'<feGaussianBlur stdDeviation="2.2" result="b"/>'
        f'<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
        f'</defs>'
    )


def _enter(body: str, dy: int = 14, delay: float = 0.1) -> str:
    return (
        f'<g opacity="0">'
        f'<animate attributeName="opacity" to="1" dur=".8s" begin="{delay}s" fill="freeze"/>'
        f'<animateTransform attributeName="transform" type="translate" from="0 {dy}" to="0 0" '
        f'dur=".8s" begin="{delay}s" fill="freeze" calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/>'
        f'{body}</g>'
    )


FACE = "rgba(255,255,255,0.035)"


def _svg(u: str, A: str, M: str, vb: str, inner: str, backglow: bool = True) -> str:
    glow = (f'<ellipse cx="50%" cy="48%" rx="46%" ry="42%" fill="url(#rg{u})"/>') if backglow else ""
    return (
        f'<svg viewBox="{vb}" xmlns="http://www.w3.org/2000/svg" fill="none" preserveAspectRatio="xMidYMid meet" '
        f'stroke-linecap="round" stroke-linejoin="round">{_defs(u, A, M)}{glow}{inner}</svg>'
    )


# ── ISOMETRIC GENERATORS (ported, dark-recolored) ─────────────────────────────

def _cap_infrastructure(u, A, M, g, gl):
    def cyl(x, y, w, h):
        rx, ry = w / 2, w / 4
        return (
            f'<g transform="translate({x},{y})">'
            f'<ellipse cx="{rx}" cy="0" rx="{rx}" ry="{ry}" fill="{A}" fill-opacity="0.10" stroke="{g}" stroke-width="1.3"/>'
            f'<line x1="0" y1="0" x2="0" y2="{h}" stroke="{g}" stroke-width="1.3"/>'
            f'<line x1="{w}" y1="0" x2="{w}" y2="{h}" stroke="{g}" stroke-width="1.3"/>'
            f'<path d="M0 {h} A{rx} {ry} 0 0 0 {w} {h}" fill="none" stroke="{g}" stroke-width="1.3"/></g>'
        )
    body = (
        f'<g filter="{gl}">'
        + cyl(35, 10, 28, 26) + cyl(70, 10, 28, 26)
        + cyl(18, 34, 28, 26) + cyl(53, 34, 28, 26) + cyl(88, 34, 28, 26)
        + cyl(0, 58, 28, 26) + cyl(35, 58, 28, 26) + cyl(70, 58, 28, 26) + cyl(105, 58, 28, 26)
        + '</g>'
    )
    return _svg(u, A, M, "0 0 140 120", _enter(body))


def _cap_ai(u, A, M, g, gl):
    body = (
        f'<g filter="{gl}">'
        f'<path d="M60 15 L100 38 L100 58 L60 81 L20 58 L20 38 Z" fill="{A}" fill-opacity="0.05" stroke="{g}" stroke-width="1.3"/>'
        f'<path d="M60 15 L100 38 L60 61 L20 38 Z" fill="{FACE}" stroke="{g}" stroke-width="1.3"/>'
        f'<path d="M60 25 L82 38 L82 48 L60 61 L38 48 L38 38 Z" fill="{A}" fill-opacity="0.12" stroke="{g}" stroke-width="1.3"/>'
        f'<path d="M60 25 L82 38 L60 51 L38 38 Z" fill="{FACE}" stroke="{g}" stroke-width="1.3"/>'
        f'<circle cx="60" cy="44" r="6" fill="{A}"><animate attributeName="r" values="5;7;5" dur="2.4s" begin="1s" repeatCount="indefinite"/></circle>'
        # pins
        f'<g stroke="{A}" stroke-width="1.3" opacity="0.7">'
        f'<line x1="28" y1="35" x2="12" y2="26"/><line x1="25" y1="42" x2="9" y2="33"/>'
        f'<line x1="28" y1="55" x2="12" y2="64"/><line x1="92" y1="35" x2="108" y2="26"/>'
        f'<line x1="95" y1="42" x2="111" y2="33"/><line x1="92" y1="55" x2="108" y2="64"/>'
        f'<line x1="50" y1="20" x2="42" y2="8"/><line x1="60" y1="17" x2="60" y2="4"/>'
        f'<line x1="70" y1="20" x2="78" y2="8"/></g></g>'
    )
    return _svg(u, A, M, "0 0 120 100", _enter(body))


def _cap_automation(u, A, M, g, gl):
    def gear(cx, cy, r, teeth):
        path, oR, tw = "", r * 1.15, 0.35
        for i in range(teeth):
            a1 = (i / teeth) * math.tau
            a2 = ((i + tw) / teeth) * math.tau
            a3 = ((i + 0.5) / teeth) * math.tau
            a4 = ((i + 0.5 + tw) / teeth) * math.tau
            x1, y1 = cx + math.cos(a1) * r, cy + math.sin(a1) * r * 0.5
            x2, y2 = cx + math.cos(a2) * oR, cy + math.sin(a2) * oR * 0.5
            x3, y3 = cx + math.cos(a3) * oR, cy + math.sin(a3) * oR * 0.5
            x4, y4 = cx + math.cos(a4) * r, cy + math.sin(a4) * r * 0.5
            path += (("M" if i == 0 else "L") + f"{x1:.1f} {y1:.1f} L{x2:.1f} {y2:.1f} L{x3:.1f} {y3:.1f} L{x4:.1f} {y4:.1f}")
        spin = (f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
                f'to="360 {cx} {cy}" dur="{18 + r/3:.0f}s" repeatCount="indefinite"/>')
        rev = (f'<animateTransform attributeName="transform" type="rotate" from="0 {cx} {cy}" '
               f'to="-360 {cx} {cy}" dur="{18 + r/3:.0f}s" repeatCount="indefinite"/>')
        return (
            f'<g><g>{spin if teeth % 2 == 0 else rev}'
            f'<path d="{path} Z" fill="{A}" fill-opacity="0.07" stroke="{g}" stroke-width="1.3"/></g>'
            f'<ellipse cx="{cx}" cy="{cy}" rx="{r*0.2:.1f}" ry="{r*0.1:.1f}" fill="{FACE}" stroke="{g}" stroke-width="1.3"/></g>'
        )
    body = f'<g filter="{gl}">{gear(58, 52, 35, 10)}{gear(108, 38, 22, 8)}</g>'
    return _svg(u, A, M, "0 0 150 100", _enter(body))


def _cap_growth(u, A, M, g, gl):
    def bar(x, baseY, w, h, d, i):
        y = baseY - h
        top = f'M{x} {y} L{x+w} {y+d/2} L{x+w+d} {y} L{x+d} {y-d/2} Z'
        front = f'M{x} {y} L{x} {baseY} L{x+w} {baseY+d/2} L{x+w} {y+d/2} Z'
        right = f'M{x+w} {y+d/2} L{x+w} {baseY+d/2} L{x+w+d} {baseY} L{x+w+d} {y} Z'
        dly = 0.5 + i * 0.12
        return (
            f'<g opacity="0"><animate attributeName="opacity" to="1" dur=".5s" begin="{dly}s" fill="freeze"/>'
            f'<path d="{top}" fill="{A}" fill-opacity="0.16" stroke="{g}" stroke-width="1.3"/>'
            f'<path d="{front}" fill="{A}" fill-opacity="0.07" stroke="{g}" stroke-width="1.3"/>'
            f'<path d="{right}" fill="{FACE}" stroke="{g}" stroke-width="1.3"/></g>'
        )
    bars = "".join(bar(30 + i * 22, 75 - i * 2, 16, h, 10, i) for i, h in enumerate([15, 25, 38, 50, 60]))
    body = (
        f'<g filter="{gl}">'
        f'<path d="M20 80 L80 95 L140 80 L80 65 Z" fill="{A}" fill-opacity="0.04" stroke="{g}" stroke-width="1.3"/>'
        f'{bars}'
        f'<path d="M138 24 L150 12 L154 22" fill="none" stroke="{A}" stroke-width="1.8">'
        f'<animate attributeName="opacity" values="0;1" dur=".4s" begin="1.2s" fill="freeze"/></path></g>'
    )
    return _svg(u, A, M, "0 0 162 104", _enter(body))


def _cap_verify(u, A, M, g, gl):
    body = (
        f'<g filter="{gl}">'
        f'<path d="M40 8 L72 24 L72 52 Q72 78 40 95 Q8 78 8 52 L8 24 Z" fill="{A}" fill-opacity="0.05" stroke="{g}" stroke-width="1.4"/>'
        f'<path d="M40 18 L62 30 L62 50 Q62 70 40 84 Q18 70 18 50 L18 30 Z" fill="{A}" fill-opacity="0.10"/>'
        f'<path d="M40 8 L72 24 L40 36 L8 24 Z" fill="{A}" fill-opacity="0.14"/>'
        f'<path d="M28 52 L37 63 L55 40" stroke="{A}" stroke-width="3.4" '
        f'stroke-dasharray="60" stroke-dashoffset="60">'
        f'<animate attributeName="stroke-dashoffset" to="0" dur=".6s" begin="1s" fill="freeze"/></path>'
        f'<path d="M40 8 L72 24 L72 52 Q72 78 40 95 Q8 78 8 52 L8 24 Z" fill="none" stroke="{A}" stroke-width="1" '
        f'opacity="0.5"><animate attributeName="opacity" values="0.5;0.1;0.5" dur="3s" begin="1.2s" repeatCount="indefinite"/></path>'
        f'</g>'
    )
    return _svg(u, A, M, "0 0 80 103", _enter(body))


def _cap_cycle(u, A, M, g, gl):
    body = (
        f'<g filter="{gl}">'
        f'<ellipse cx="60" cy="40" rx="48" ry="20" stroke="{A}" stroke-width="1.2" stroke-dasharray="4,4" stroke-opacity="0.35"/>'
        f'<ellipse cx="12" cy="40" rx="8" ry="14" fill="{A}" fill-opacity="0.06" stroke="{g}" stroke-width="1.3"/>'
        f'<ellipse cx="108" cy="40" rx="8" ry="14" fill="{A}" fill-opacity="0.06" stroke="{g}" stroke-width="1.3"/>'
        f'<path d="M12 40 Q12 54 30 62 Q60 72 90 62 Q108 54 108 40" fill="{FACE}" stroke="{g}" stroke-width="1.3"/>'
        f'<ellipse cx="60" cy="60" rx="16" ry="6" fill="{A}" fill-opacity="0.08"/></g>'
        f'<circle r="4" fill="{A}" filter="{gl}"><animateMotion dur="6s" repeatCount="indefinite" '
        f'path="M60 20 A48 20 0 1 1 59.9 20"/></circle>'
    )
    return _svg(u, A, M, "0 0 120 80", _enter(body))


def _cap_capture(u, A, M, g, gl):
    def mol(x, delay):
        return (
            f'<g opacity="0">'
            f'<animate attributeName="opacity" values="0;1;1;0" dur="2.6s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<animateTransform attributeName="transform" type="translate" from="{x} 8" to="{x} 96" '
            f'dur="2.6s" begin="{delay}s" repeatCount="indefinite"/>'
            f'<line x1="-11" y1="0" x2="-5" y2="0" stroke="{A}" stroke-width="2"/>'
            f'<line x1="5" y1="0" x2="11" y2="0" stroke="{A}" stroke-width="2"/>'
            f'<circle cx="-13" cy="0" r="3.6" fill="{A}"/><circle cx="0" cy="0" r="5.2" fill="{A}"/>'
            f'<circle cx="13" cy="0" r="3.6" fill="{A}"/></g>'
        )
    body = (
        f'<g filter="{gl}">'
        f'<path d="M44 112 L216 112 L150 170 L110 170 Z" stroke="{g}" stroke-width="2.2" '
        f'stroke-dasharray="500" stroke-dashoffset="500">'
        f'<animate attributeName="stroke-dashoffset" to="0" dur="1.1s" begin="0.1s" fill="freeze" '
        f'calcMode="spline" keySplines="0.16 1 0.3 1" keyTimes="0;1"/></path>'
        f'<rect x="106" y="170" width="48" height="50" rx="10" stroke="{g}" stroke-width="2.2" '
        f'opacity="0"><animate attributeName="opacity" to="1" dur=".5s" begin=".9s" fill="freeze"/></rect>'
        f'<path d="M130 220 q30 -8 34 -42 q-30 6 -34 42 Z" fill="{A}" fill-opacity="0.85" opacity="0">'
        f'<animate attributeName="opacity" to="1" dur=".6s" begin="1.2s" fill="freeze"/></path></g>'
    )
    return _svg(u, A, M, "0 0 260 240", body + mol(86, 0.2) + mol(130, 1.0) + mol(174, 1.7))


def _cap_network(u, A, M, g, gl):
    nodes = [(130, 52), (60, 112), (200, 100), (88, 184), (172, 182), (130, 124)]
    edges = [(5, 0), (5, 1), (5, 2), (5, 3), (5, 4)]
    lines = "".join(
        f'<line x1="{nodes[a][0]}" y1="{nodes[a][1]}" x2="{nodes[b][0]}" y2="{nodes[b][1]}" '
        f'stroke="{M}" stroke-width="1.3" opacity="0"><animate attributeName="opacity" to=".5" dur=".5s" '
        f'begin="{0.4 + i*0.08}s" fill="freeze"/></line>'
        for i, (a, b) in enumerate(edges)
    )
    sig = "".join(
        f'<circle r="3" fill="{A}" filter="{gl}"><animateMotion dur="2.2s" begin="{0.9 + i*0.3}s" '
        f'repeatCount="indefinite" path="M{nodes[5][0]} {nodes[5][1]} L{nodes[b][0]} {nodes[b][1]}"/>'
        f'<animate attributeName="opacity" values="0;1;1;0" dur="2.2s" begin="{0.9 + i*0.3}s" repeatCount="indefinite"/></circle>'
        for i, (a, b) in enumerate(edges)
    )
    circs = ""
    for i, (x, y) in enumerate(nodes):
        r = 10 if i == 5 else 7
        fill = A if i == 5 else "#04060a"
        circs += (
            f'<circle cx="{x}" cy="{y}" r="0" fill="{fill}" stroke="{g}" stroke-width="2" filter="{gl}">'
            f'<animate attributeName="r" from="0" to="{r}" dur=".4s" begin="{0.2 + i*0.09}s" fill="freeze" '
            f'calcMode="spline" keySplines="0.34 1.56 0.64 1" keyTimes="0;1"/>'
        )
        if i == 5:
            circs += f'<animate attributeName="r" values="{r};{r+2};{r}" dur="2.6s" begin="1.4s" repeatCount="indefinite"/>'
        circs += "</circle>"
    return _svg(u, A, M, "0 0 260 240", lines + sig + circs)


def _cap_energy(u, A, M, g, gl):
    rays = "".join(
        f'<line x1="{130 + 30*math.cos(a):.1f}" y1="{120 + 30*math.sin(a):.1f}" '
        f'x2="{130 + 60*math.cos(a):.1f}" y2="{120 + 60*math.sin(a):.1f}" stroke="{A}" stroke-width="2.4" '
        f'opacity="0"><animate attributeName="opacity" to=".75" dur=".4s" begin="{0.6 + i*0.06}s" fill="freeze"/></line>'
        for i, a in enumerate([math.radians(d) for d in range(0, 360, 45)])
    )
    body = (
        f'<g><animateTransform attributeName="transform" type="rotate" from="0 130 120" to="360 130 120" '
        f'dur="44s" repeatCount="indefinite"/>{rays}</g>'
        f'<circle cx="130" cy="120" r="26" stroke="{g}" stroke-width="2.6" filter="{gl}" '
        f'stroke-dasharray="170" stroke-dashoffset="170">'
        f'<animate attributeName="stroke-dashoffset" to="0" dur=".9s" begin=".1s" fill="freeze"/></circle>'
        f'<circle cx="130" cy="120" r="13" fill="{A}" filter="{gl}" opacity="0">'
        f'<animate attributeName="opacity" to=".9" dur=".5s" begin=".9s" fill="freeze"/>'
        f'<animate attributeName="r" values="13;16;13" dur="2.4s" begin="1s" repeatCount="indefinite"/></circle>'
    )
    return _svg(u, A, M, "0 0 260 240", _enter(body))


_DISPATCH = {
    "capture": _cap_capture, "verify": _cap_verify, "ai": _cap_ai,
    "automation": _cap_automation, "infrastructure": _cap_infrastructure,
    "growth": _cap_growth, "network": _cap_network, "cycle": _cap_cycle,
    "energy": _cap_energy,
}


def illustration(concept: str, accent: str, accent_muted: str = "") -> str:
    """Return a premium, animated, on-brand isometric SVG illustration for a concept."""
    u = str(next(_uid))
    A, M = accent, (accent_muted or accent)
    g, gl = f"url(#g{u})", f"url(#gl{u})"
    fn = _DISPATCH.get(concept, _cap_cycle)
    return fn(u, A, M, g, gl)
