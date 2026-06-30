"""
Gestalt Engine — deterministic grouping/perception law for slide layout.

The missing theory in the layout stack. `composition_engine` scores phi/balance/
whitespace; `presentation_solver` resolves geometry; but neither encodes the
*grouping* laws that make a layout read as ORGANIZED vs. CLUTTERED. That is
Gestalt psychology — how the human visual system binds parts into wholes.

This engine turns each Gestalt principle into a concrete, testable layout
decision (spacing, containment, alignment, emphasis, scrim). It is fully
deterministic: no LLM, no network. Same input → same plan.

THE SIX LAWS (and the decision each one drives here):

  1. PROXIMITY      related elements sit closer than unrelated ones
                    → intra-group gap << inter-group gap (the "proximity ratio")
  2. SIMILARITY     same-role elements share one visual treatment
                    → one style token per semantic role (size/weight/marker)
  3. COMMON REGION  a shared container binds a group
                    → wrap peer evidence (≥2 cards/stats) in one panel
  4. CLOSURE        the mind completes implied structure
                    → prefer alignment + partial dividers over heavy full boxes
  5. CONTINUITY     the eye follows a shared axis/line
                    → snap a group to ONE alignment axis + grid column
  6. FIGURE/GROUND  subject must separate from background
                    → scrim/elevation on the focal group so it reads as "figure"

  (+ FOCAL POINT)   exactly ONE element carries dominant visual weight

Sources: Wertheimer/Koffka/Köhler Gestalt principles; NN/g grouping research;
Miller 7±2 for max group count. Spacing tokens come from content_bible (8-pt grid).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Mapping, Optional

try:
    from app.services.v4.rendering_engine.content_bible import SPACING
except Exception:  # pragma: no cover - standalone fallback
    SPACING = {"micro": 8, "small": 16, "medium": 24, "large": 32, "xl": 48, "safe": 64}

# Maximum perceivable groups before a slide reads as cluttered (Miller 7±2,
# realistically ≤5 for instant comprehension).
MAX_GROUPS = 5
# Proximity ratio target: inter-group spacing must be at least this × intra-group
# spacing for the grouping to be perceived. Below ~1.6 groups blur together.
PROXIMITY_RATIO_TARGET = 2.0


# ══════════════════════════════════════════════════════════════════════════
# INPUT / OUTPUT CONTRACTS
# ══════════════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class GElement:
    """One renderable thing on a slide, described semantically (not positioned)."""
    id: str
    role: str          # headline | subheadline | body | bullet | stat | quote | chart | image | label | footer
    kind: str = "text" # text | number | icon | image | chart | container
    char_len: int = 0
    importance: float = 0.5   # 0..1 — drives focal selection
    group_hint: str = ""      # optional explicit grouping key from upstream

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "role": self.role, "kind": self.kind,
                "char_len": self.char_len, "importance": self.importance,
                "group_hint": self.group_hint}


@dataclass
class GestaltGroup:
    """A perceptual group: elements the eye should read as one unit."""
    id: str
    member_ids: list[str]
    reason: str                       # which principle bound them
    is_peer_set: bool = False         # equal siblings (cards/stats) vs. lead+support
    container: bool = False           # gets COMMON REGION wrapping
    container_style: str = "none"     # none | card | panel-bar | outline | scrim
    alignment: str = "left"           # CONTINUITY axis for the group
    similarity_token: str = ""        # SIMILARITY style token applied to members
    is_figure: bool = False           # FIGURE/GROUND: the focal group

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id, "member_ids": list(self.member_ids), "reason": self.reason,
            "is_peer_set": self.is_peer_set, "container": self.container,
            "container_style": self.container_style, "alignment": self.alignment,
            "similarity_token": self.similarity_token, "is_figure": self.is_figure,
        }


@dataclass
class GestaltPlan:
    """The full grouping plan + the concrete spacing/treatment it implies."""
    groups: list[GestaltGroup]
    intra_group_gap: int          # px — within a group (proximity: tight)
    inter_group_gap: int          # px — between groups (proximity: loose)
    proximity_ratio: float
    similarity_map: dict[str, str]   # role -> style token (SIMILARITY)
    alignment_axis: str              # deck/slide CONTINUITY default
    focal_element_id: str            # FOCAL POINT (single)
    figure_group_id: str             # FIGURE/GROUND focal group
    scrim_intensity: float           # 0..1 separation of figure from ground
    notes: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "groups": [g.to_dict() for g in self.groups],
            "intra_group_gap": self.intra_group_gap,
            "inter_group_gap": self.inter_group_gap,
            "proximity_ratio": round(self.proximity_ratio, 2),
            "similarity_map": dict(self.similarity_map),
            "alignment_axis": self.alignment_axis,
            "focal_element_id": self.focal_element_id,
            "figure_group_id": self.figure_group_id,
            "scrim_intensity": round(self.scrim_intensity, 2),
            "notes": list(self.notes),
        }

    def css_variables(self) -> dict[str, str]:
        """Concrete CSS the renderer can consume directly."""
        return {
            "--g-gap-intra": f"{self.intra_group_gap}px",
            "--g-gap-inter": f"{self.inter_group_gap}px",
            "--g-align": self.alignment_axis,
            "--g-scrim": f"{self.scrim_intensity:.2f}",
        }


# ══════════════════════════════════════════════════════════════════════════
# SEMANTIC FAMILIES — what the brain reads as "the same kind of thing"
# ══════════════════════════════════════════════════════════════════════════
_FAMILY: dict[str, str] = {
    "headline": "lead", "subheadline": "lead", "kicker": "lead",
    "bullet": "evidence", "stat": "evidence", "metric": "evidence",
    "chart": "evidence", "feature": "evidence", "team_member": "evidence",
    "quote": "voice",
    "image": "media",
    "label": "meta", "footer": "meta", "pageno": "meta",
    "body": "body",
}
# One style token per role (SIMILARITY: same role → identical treatment).
_SIMILARITY_TOKENS: dict[str, str] = {
    "headline": "type-display", "subheadline": "type-sub", "kicker": "type-label",
    "bullet": "list-item", "stat": "stat-card", "metric": "stat-card",
    "chart": "viz-block", "feature": "feature-card", "team_member": "member-card",
    "quote": "type-quote", "image": "media-frame",
    "label": "type-label", "footer": "type-meta", "body": "type-body",
}
# Which roles are equal siblings (peer sets that want COMMON REGION).
_PEER_ROLES = frozenset({"stat", "metric", "bullet", "feature", "team_member"})
# Focal priority when importance ties (higher = stronger pull).
_FOCAL_PRIORITY = {"stat": 6, "metric": 6, "quote": 5, "headline": 4,
                   "chart": 3, "image": 3, "bullet": 1}


def _family(role: str) -> str:
    return _FAMILY.get(role, "body")


# ── 1. PROXIMITY + grouping ──────────────────────────────────────────────
def group_by_proximity(elements: list[GElement]) -> list[GestaltGroup]:
    """Bind elements into perceptual groups. Explicit group_hint wins; otherwise
    contiguous elements of the same semantic family are one group."""
    groups: list[GestaltGroup] = []
    bucket: list[GElement] = []
    cur_key = None

    def flush():
        nonlocal bucket
        if not bucket:
            return
        fam = _family(bucket[0].role)
        peer = len(bucket) >= 2 and all(e.role in _PEER_ROLES for e in bucket)
        groups.append(GestaltGroup(
            id=f"g{len(groups)}_{fam}",
            member_ids=[e.id for e in bucket],
            reason=f"proximity:{fam}" + ("/peer-set" if peer else ""),
            is_peer_set=peer,
        ))
        bucket = []

    for el in elements:
        key = el.group_hint or _family(el.role)
        if cur_key is not None and key != cur_key:
            flush()
        bucket.append(el)
        cur_key = key
    flush()
    return groups


# ── 2. SIMILARITY ────────────────────────────────────────────────────────
def assign_similarity(group: GestaltGroup, elements: dict[str, GElement]) -> str:
    """Give the group ONE style token (its dominant role's token)."""
    roles = [elements[m].role for m in group.member_ids if m in elements]
    if not roles:
        return ""
    dominant = max(set(roles), key=roles.count)
    return _SIMILARITY_TOKENS.get(dominant, "type-body")


# ── 3. COMMON REGION  +  4. CLOSURE ───────────────────────────────────────
def decide_common_region(group: GestaltGroup, density: str) -> tuple[bool, str]:
    """Peer sets get a shared container (common region). But CLOSURE says: prefer
    the lightest container that still binds — alignment > divider > outline > card.
    Sparse decks lean on whitespace+alignment (no box); dense decks need cards."""
    if not group.is_peer_set:
        return False, "none"          # lead/voice bind by alignment+whitespace (closure)
    n = len(group.member_ids)
    if density == "sparse" and n <= 2:
        return False, "none"          # closure: whitespace alone groups them
    if n >= 4 or density == "dense":
        return True, "card"           # many peers need an explicit shared region
    return True, "panel-bar"          # light common region (shared left-bar/divider)


# ── 5. CONTINUITY ──────────────────────────────────────────────────────────
def resolve_continuity(group: GestaltGroup, slide_alignment: str) -> str:
    """The group snaps to ONE axis so the eye can run a straight line down it.
    Peer-set cards center as a row; lead/body follow the slide's alignment."""
    if group.is_peer_set:
        return "center"
    return slide_alignment if slide_alignment in {"left", "center", "right"} else "left"


# ── FOCAL POINT ────────────────────────────────────────────────────────────
def choose_focal(elements: list[GElement]) -> str:
    """Exactly one element carries dominant weight. Importance first, then role
    priority (a hero number beats a headline)."""
    if not elements:
        return ""
    best = max(elements, key=lambda e: (round(e.importance, 3), _FOCAL_PRIORITY.get(e.role, 0)))
    return best.id


# ── 6. FIGURE / GROUND ──────────────────────────────────────────────────────
def resolve_figure_ground(focal_kind: str, has_background_media: bool) -> float:
    """How strongly to separate the focal 'figure' from the 'ground'. A busy
    background (image/animated) needs a stronger scrim; a flat one needs only a
    light elevation so the figure still reads as forward."""
    base = 0.42 if has_background_media else 0.12
    if focal_kind in ("number", "image"):
        base += 0.10
    return max(0.0, min(0.6, base))


# ══════════════════════════════════════════════════════════════════════════
# ORCHESTRATOR
# ══════════════════════════════════════════════════════════════════════════
def build_gestalt_plan(
    elements: list[GElement],
    *,
    intent: str = "",
    density: str = "balanced",
    slide_alignment: str = "left",
    has_background_media: bool = False,
) -> GestaltPlan:
    """Apply all six Gestalt laws to a slide's elements → a concrete layout plan."""
    by_id = {e.id: e for e in elements}

    # 1. PROXIMITY → groups, and the intra/inter spacing that makes them read.
    groups = group_by_proximity(elements)
    intra, inter = {
        "sparse": (SPACING["medium"], SPACING["xl"]),     # 24 / 48
        "balanced": (SPACING["small"], SPACING["large"]),  # 16 / 32
        "dense": (SPACING["micro"], SPACING["medium"]),    # 8 / 24
    }.get(density, (SPACING["small"], SPACING["large"]))
    ratio = inter / max(1, intra)

    # 2–5. per-group treatment.
    similarity_map: dict[str, str] = {}
    for g in groups:
        g.similarity_token = assign_similarity(g, by_id)
        g.container, g.container_style = decide_common_region(g, density)
        g.alignment = resolve_continuity(g, slide_alignment)
        for m in g.member_ids:
            role = by_id[m].role if m in by_id else "body"
            similarity_map.setdefault(role, _SIMILARITY_TOKENS.get(role, "type-body"))

    # FOCAL + 6. FIGURE/GROUND.
    focal_id = choose_focal(elements)
    focal_kind = by_id[focal_id].kind if focal_id in by_id else "text"
    figure_group_id = next((g.id for g in groups if focal_id in g.member_ids), "")
    for g in groups:
        g.is_figure = g.id == figure_group_id
    scrim = resolve_figure_ground(focal_kind, has_background_media)

    notes: list[str] = []
    if ratio < PROXIMITY_RATIO_TARGET:
        notes.append(f"proximity ratio {ratio:.1f} below target {PROXIMITY_RATIO_TARGET}")
    if len(groups) > MAX_GROUPS:
        notes.append(f"{len(groups)} groups exceeds Miller limit {MAX_GROUPS} — merge or split slide")
    if not focal_id:
        notes.append("no focal element — slide lacks a single dominant point")

    return GestaltPlan(
        groups=groups,
        intra_group_gap=intra,
        inter_group_gap=inter,
        proximity_ratio=ratio,
        similarity_map=similarity_map,
        alignment_axis=slide_alignment,
        focal_element_id=focal_id,
        figure_group_id=figure_group_id,
        scrim_intensity=scrim,
        notes=notes,
    )


# ══════════════════════════════════════════════════════════════════════════
# QA — score an existing layout/plan for Gestalt compliance
# ══════════════════════════════════════════════════════════════════════════
@dataclass
class GestaltAudit:
    proximity_ok: bool
    group_count: int
    group_count_ok: bool
    single_focal: bool
    alignment_consistent: bool      # CONTINUITY: ≤2 distinct axes
    figure_separated: bool          # FIGURE/GROUND scrim present when needed
    scores: dict[str, float]
    overall: float                  # 0..1
    violations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "proximity_ok": self.proximity_ok, "group_count": self.group_count,
            "group_count_ok": self.group_count_ok, "single_focal": self.single_focal,
            "alignment_consistent": self.alignment_consistent,
            "figure_separated": self.figure_separated, "scores": dict(self.scores),
            "overall": round(self.overall, 3), "violations": list(self.violations),
        }


def score_gestalt(plan: GestaltPlan, *, has_background_media: bool = False) -> GestaltAudit:
    """Audit a GestaltPlan against the six laws. Deterministic, no LLM."""
    violations: list[str] = []

    proximity_ok = plan.proximity_ratio >= 1.6
    if not proximity_ok:
        violations.append(f"proximity ratio {plan.proximity_ratio:.1f} < 1.6 (groups blur together)")

    n = len(plan.groups)
    group_count_ok = 1 <= n <= MAX_GROUPS
    if not group_count_ok:
        violations.append(f"group count {n} outside 1..{MAX_GROUPS} (clutter or emptiness)")

    figures = [g for g in plan.groups if g.is_figure]
    single_focal = bool(plan.focal_element_id) and len(figures) == 1
    if not single_focal:
        violations.append("not exactly one focal/figure group (competing focal points)")

    axes = {g.alignment for g in plan.groups}
    alignment_consistent = len(axes) <= 2
    if not alignment_consistent:
        violations.append(f"{len(axes)} alignment axes (CONTINUITY broken — eye can't run one line)")

    figure_separated = (not has_background_media) or plan.scrim_intensity >= 0.3
    if not figure_separated:
        violations.append("busy background but weak scrim — figure/ground not separated")

    checks = [proximity_ok, group_count_ok, single_focal, alignment_consistent, figure_separated]
    scores = {
        "proximity": 1.0 if proximity_ok else 0.0,
        "grouping": 1.0 if group_count_ok else 0.0,
        "focal": 1.0 if single_focal else 0.0,
        "continuity": 1.0 if alignment_consistent else 0.0,
        "figure_ground": 1.0 if figure_separated else 0.0,
    }
    overall = sum(checks) / len(checks)
    return GestaltAudit(
        proximity_ok=proximity_ok, group_count=n, group_count_ok=group_count_ok,
        single_focal=single_focal, alignment_consistent=alignment_consistent,
        figure_separated=figure_separated, scores=scores, overall=overall,
        violations=violations,
    )


# ══════════════════════════════════════════════════════════════════════════
# PIPELINE ADAPTER — audit real GeneratedSlide / compiled-slide objects
# ══════════════════════════════════════════════════════════════════════════
def _g(slide: Any, name: str, default: Any = None) -> Any:
    if isinstance(slide, Mapping):
        return slide.get(name, default)
    return getattr(slide, name, default)


# Intents whose hero is the HEADLINE (text-led) vs. a number/visual.
_TEXT_LED_INTENTS = {"title", "cover", "problem", "solution", "competition",
                     "team", "closing", "how_it_works", "vision"}


def slide_to_elements(slide: Any) -> list[GElement]:
    """Convert a GeneratedSlide / compiled-slide into semantic Gestalt elements."""
    intent = str(_g(slide, "intent", "") or "").lower()
    text_led = any(t in intent for t in _TEXT_LED_INTENTS)
    els: list[GElement] = []

    headline = str(_g(slide, "headline", "") or "")
    if headline:
        els.append(GElement("headline", "headline", "text", len(headline),
                            importance=0.9 if text_led else 0.55))
    sub = str(_g(slide, "subheadline", "") or "")
    if sub:
        els.append(GElement("sub", "subheadline", "text", len(sub), importance=0.3))

    for i, b in enumerate(_g(slide, "bullets", []) or []):
        txt = b.get("label") or b.get("text") or "" if isinstance(b, Mapping) else str(b)
        if str(txt).strip():
            els.append(GElement(f"b{i}", "bullet", "text", len(str(txt)), importance=0.4))

    stats = _g(slide, "stat_blocks", None) or _g(slide, "stats", None) or []
    for i, _s in enumerate(stats):
        els.append(GElement(f"st{i}", "stat", "number",
                            importance=(0.95 if not text_led else 0.6) - i * 0.05))

    chart = _g(slide, "chart", None)
    if isinstance(chart, Mapping) and chart.get("data"):
        els.append(GElement("chart", "chart", "chart", importance=0.7 if not text_led else 0.5))
    elif _g(slide, "chart_data", None):
        els.append(GElement("chart", "chart", "chart", importance=0.7 if not text_led else 0.5))

    quote = _g(slide, "quote", None)
    qtxt = quote.get("text") if isinstance(quote, Mapping) else quote
    if qtxt:
        els.append(GElement("quote", "quote", "text", len(str(qtxt)), importance=0.8))

    return els


def audit_slide_gestalt(slide: Any) -> dict[str, Any]:
    """Run the full Gestalt plan + audit on one slide. Never raises."""
    try:
        els = slide_to_elements(slide)
        if not els:
            return {"index": _g(slide, "index", 0), "overall": None, "empty": True}
        lp = _g(slide, "layout_params", {}) or {}
        lp = lp if isinstance(lp, Mapping) else {}
        density = str(lp.get("density_level") or "balanced")
        align = str(lp.get("headline_alignment") or "left")
        has_media = bool(lp.get("needs_image"))
        plan = build_gestalt_plan(els, intent=str(_g(slide, "intent", "") or ""),
                                  density=density, slide_alignment=align,
                                  has_background_media=has_media)
        audit = score_gestalt(plan, has_background_media=has_media)
        return {
            "index": _g(slide, "index", 0),
            "overall": round(audit.overall, 3),
            "groups": audit.group_count,
            "scores": audit.scores,
            "violations": audit.violations,
            "focal": plan.focal_element_id,
        }
    except Exception as exc:  # advisory — never break the pipeline
        return {"index": _g(slide, "index", 0), "overall": None, "error": str(exc)[:160]}


def audit_deck_gestalt(slides: list[Any]) -> dict[str, Any]:
    """Deck-level Gestalt grouping report. Advisory; never raises."""
    per = [audit_slide_gestalt(s) for s in (slides or [])]
    scored = [p for p in per if isinstance(p.get("overall"), (int, float))]
    avg = round(sum(p["overall"] for p in scored) / len(scored), 3) if scored else None
    weakest = min(scored, key=lambda p: p["overall"], default=None)
    return {
        "overall": avg,
        "slides_scored": len(scored),
        "weakest_slide": (weakest or {}).get("index"),
        "weakest_score": (weakest or {}).get("overall"),
        "per_slide": per,
    }


__all__ = [
    "GElement", "GestaltGroup", "GestaltPlan", "GestaltAudit",
    "group_by_proximity", "assign_similarity", "decide_common_region",
    "resolve_continuity", "choose_focal", "resolve_figure_ground",
    "build_gestalt_plan", "score_gestalt",
    "slide_to_elements", "audit_slide_gestalt", "audit_deck_gestalt",
    "MAX_GROUPS", "PROXIMITY_RATIO_TARGET",
]
