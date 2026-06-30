"""
V4 Editor Routes — production endpoints powering the Content/Display stage.

Lifecycle: V4 generation persists slides to `db.slides` (one doc per slide,
keyed by `project_id` + `index`) and stores a skeleton + slim research
snapshot on the presentation doc. This router is the single read/write
surface the frontend talks to during the Content stage.

Endpoints:
  GET    /api/v4/projects/{project_id}/slides
         List slides (ordered by index) with full DSL for the editor.

  PATCH  /api/v4/projects/{project_id}/slides/{slide_no}
         Partial update of a single slide. Snapshots prior state into
         `db.slide_versions` so undo is non-lossy.

  PATCH  /api/v4/projects/{project_id}/slides/reorder
      Persist a complete slide order, keeping `db.slides`, compiled
      sandbox artifacts, skeleton metadata, and live editor clients in sync.

  POST   /api/v4/projects/{project_id}/slides/{slide_no}/regenerate
         Re-run the writer for a single slide. Optionally accepts a free-form
         user instruction (Guided mode) and an explicit `target_model`
         (premium Variant mode). Reuses the cached skeleton + research
      snapshot to avoid re-running paid research APIs, then refreshes the
      compiled sandbox artifact for that slide.

  POST   /api/v4/projects/{project_id}/slides/regenerate-batch
      Re-run a bounded set of slide writers and refresh compiled artifacts
      in one deck-consistent pass.

  POST   /api/v4/projects/{project_id}/regenerate-deck
         Re-run all writers in parallel using the cached skeleton + research.
         Premium-only. Used when the user wants a fresh narrative pass.

  POST   /api/v4/projects/{project_id}/slides/{slide_no}/team-member
         Multipart: upsert a team member on a slide. Optional file upload
         for the photo; otherwise falls back to provided photo_url, then to
         a deterministic SVG initials avatar.

  DELETE /api/v4/projects/{project_id}/slides/{slide_no}/team-member/{member_idx}
         Remove a team member entry.

Ownership: every request is verified against `presentations.user_id`. The
"dev-test-user" sentinel is honored in dev to keep parity with other routers.
"""

from __future__ import annotations

import copy
import hashlib
import json
import re
import time
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

import structlog
from bson import ObjectId
from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    Response,
    UploadFile,
)
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, ConfigDict, Field

from app.database import get_db
from app.config import settings
from app.dependencies import optional_auth
from app.services.v4.image_search import make_default_candidate, search_person_image
from app.services.v4.research_collector import Citation, ResearchPacket
from app.services.v4.regen_engine import (
    MAX_BATCH_REGEN_SLIDES,
    MAX_REGEN_CONCURRENCY,
    RegenerationBusy,
    RegenerationRequest,
    RegenerationValidationError,
    regenerate_one_field,
    regenerate_slides,
)
from app.services.v4.parallel_writer import GeneratedSlide
from app.services.v4.render_tokens import resolve_render_tokens
from app.services.v4.quality_metrics import QualityEvent, record_quality_event
from app.services.v4.skeleton_planner import DeckSkeleton, SlideSkeleton
from app.services.v4.visual_qa_gate import (
    VISUAL_QA_MANIFEST_AUDIT_PROJECTION,
    VISUAL_QA_RELEASE_RETENTION_LIMIT,
    VISUAL_QA_PROJECT_PROJECTION,
    assert_visual_qa_allows_release,
    build_visual_qa_release_artifact,
    build_visual_qa_manifest,
    build_visual_qa_release_observability,
    cleanup_visual_qa_release_audit_records,
    find_visual_qa_manifest,
    list_visual_qa_manifests,
    list_visual_qa_release_artifacts,
    persist_visual_qa_manifest,
    visual_qa_gate_from_project,
    visual_qa_manifest_headers,
)

logger = structlog.get_logger()

router = APIRouter(prefix="/api/v4", tags=["V4 Editor"])


# ═══════════════════════════════════════════════════════════════════
# Constants


# ═══════════════════════════════════════════════════════════════════

_TEAM_PHOTO_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg"}
_TEAM_PHOTO_MAX_BYTES = 8 * 1024 * 1024  # 8 MB
_TEAM_PHOTO_DIR = Path("uploads") / "team_photos"
_SLIDE_MEDIA_ALLOWED_EXT = {".png", ".jpg", ".jpeg", ".webp", ".gif"}
_SLIDE_MEDIA_MAX_BYTES = 12 * 1024 * 1024  # 12 MB
_SLIDE_MEDIA_DIR = Path("uploads") / "slide_media"
_ALLOWED_IMAGE_POSITIONS = {"background", "foreground", "inline", "right", "left", "full"}
_MAX_TEAM_MEMBERS = 8
_OPERATION_LEDGER_COLLECTION = "v4_operation_ledger"
_OPERATION_HISTORY_LIMIT = 100
_CLIENT_OPERATION_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.:-]{0,119}$")

# Deck-level regen is heavy; allow at most one per minute per project.
_DECK_REGEN_COOLDOWN_SECONDS = 60
_DISPLAY_REPAIR_ATTEMPTS: dict[str, list[float]] = {}

_REGEN_PROJECT_PROJECTION = {
    "user_id": 1,
    "mode": 1,
    "title": 1,
    "narrative_arc": 1,
    "purpose": 1,
    "company_name": 1,

    "company_icon_url": 1,
    "industry": 1,
    "design_profile": 1,
    "design_tokens": 1,
    "design_system": 1,
    "brand_kit": 1,


    "structured_context": 1,
    "compiled_slides": 1,
    "v4_skeleton": 1,
    "v4_research_snapshot": 1,
    "v4_mode": 1,
    "deck_regenerated_at": 1,
}

_PROJECT_LIST_PROJECTION = {
    "user_id": 1,
    "title": 1,
    "mode": 1,
    "purpose": 1,
    "industry": 1,
    "company_name": 1,
    "slide_count": 1,
    "target_slide_count": 1,
    "template_id": 1,
    "design_profile": 1,
    "design_tokens": 1,
    "design_system": 1,
    "compiled_slides": {"$slice": 1},
    "generation_state": 1,
    "generation_error": 1,
    "created_at": 1,
    "updated_at": 1,
}


# ═══════════════════════════════════════════════════════════════════
# Auth + ownership helpers
# ═══════════════════════════════════════════════════════════════════



async def _load_owned_project(
    db: AsyncIOMotorDatabase,
    project_id: str,
    user: Optional[dict],
    *,
    projection: Optional[dict] = None,


) -> dict:
    user_id = user["user_id"] if user else "dev-test-user"
    proj = await db.presentations.find_one({"_id": project_id}, projection or None)
    if not proj:
        raise HTTPException(status_code=404, detail="project not found")
    owner = proj.get("user_id")
    if owner not in (user_id, "dev-test-user") and user_id != "dev-test-user":
        raise HTTPException(status_code=404, detail="project not found")
    return proj


def _is_premium_user(user: Optional[dict]) -> bool:
    if not user:
        return True  # dev-test-user is treated as premium for local dev
    role = (user or {}).get("role", "guest")
    return role in {"premium", "admin"}


def _project_has_premium_entitlement(project: Optional[dict]) -> bool:
    """True when the project was generated under a server-verified premium
    entitlement.

    ``payment`` is written ONLY by the generation route from a Server1 deck-token
    that ``entitlement_bridge.validate_generation_entitlement`` cryptographically
    verified — it is never client-settable (unlike ``mode`` in the generate
    payload). Gating premium-only capabilities on this is therefore safe (Plan
    gate G4) and matches the user's mental model: "I paid to generate a premium
    deck, so I can share it."
    """
    if not isinstance(project, dict):
        return False
    payment = project.get("payment")
    if not isinstance(payment, dict):
        return False
    return (
        str(payment.get("source") or "") == "server1_entitlement"
        and str(payment.get("mode") or "").strip().lower() == "premium"
    )


def _can_use_premium_features(user: Optional[dict], project: Optional[dict] = None) -> bool:
    """Unified premium gate for post-generation capabilities (share, analytics,
    appendix, variants, model selection).

    Mirrors the generation-time premium gate in ``generation_v4`` exactly so a
    deck a user was allowed to *create* in premium mode is also one they can
    *share*: premium role, OR a server-verified premium entitlement on the deck,
    OR a non-production (dev) environment. Never trusts a client-settable field.
    """
    if _is_premium_user(user):
        return True
    if _project_has_premium_entitlement(project):
        return True
    # Dev parity: generation lets any authenticated user use premium mode outside
    # production, so the post-generation gates must not contradict that.
    if str(getattr(settings, "ENVIRONMENT", "") or "").lower() != "production":
        return True
    return False


def _capture_auth_token_for_request(request: Optional[Request], project: Optional[dict] = None) -> str | None:
    """Return a token that lets the headless frontend pass its auth guard.

    Real user requests carry the caller's bearer token or auth cookie. Local
    dev/UAT can generate and inspect decks as ``dev-test-user`` without a JWT;
    for that case we provide a non-production capture marker so the frontend
    route stays open and Server4's optional-auth path keeps using dev scope.
    """

    auth_token = None
    if request is not None:
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            auth_token = auth_header.split(" ", 1)[1]
        else:
            auth_token = request.cookies.get("barise_auth")
    if auth_token:
        return auth_token

    owner = str((project or {}).get("user_id") or "")
    env = str(getattr(settings, "ENVIRONMENT", "") or "").lower()
    if env != "production" or owner in {"", "dev-test-user", "presentation-capture"}:
        return "dev-test-user-capture"
    return None


def _project_list_query(user: Optional[dict]) -> dict[str, Any]:
    """Return the same ownership scope used by project detail routes."""
    user_id = user["user_id"] if user else "dev-test-user"
    if (
        user
        and user_id != "dev-test-user"
        and str(settings.ENVIRONMENT or "").lower() != "production"
    ):
        return {"user_id": {"$in": [user_id, "dev-test-user"]}}
    return {"user_id": user_id}


def _datetime_to_iso(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, str) and value:
        return value
    return None


def _nested(data: Any, *path: str) -> Any:
    current = data
    for part in path:
        if isinstance(current, dict):
            current = current.get(part)
        else:
            return None
    return current


def _first_text(*values: Any) -> str | None:
    for value in values:
        if isinstance(value, str) and value.strip():
            return value.strip()
    return None


def _first_compiled_slide(doc: dict[str, Any]) -> dict[str, Any]:
    slides = doc.get("compiled_slides")
    if isinstance(slides, list) and slides and isinstance(slides[0], dict):
        return slides[0]
    return {}


def _project_status(doc: dict[str, Any]) -> str:
    state = str(doc.get("generation_state") or "").lower()
    if state == "failed" or doc.get("generation_error"):
        return "failed"
    if state in {"completed", "ready_for_editing"}:
        return "ready"
    if int(doc.get("slide_count") or 0) > 0:
        return "ready"
    return "draft"


def _project_doc_to_summary(doc: dict[str, Any]) -> dict[str, Any]:
    compiled = _first_compiled_slide(doc)
    props = (
        _nested(compiled, "artifacts", "kit_jsx", "props_json")
        or _nested(compiled, "artifacts", "render_props")
        or compiled.get("render_props")
        or {}
    )
    design_tokens = doc.get("design_tokens") or _nested(doc, "design_system", "tokens") or {}
    design_profile = doc.get("design_profile") or {}

    return {
        "project_id": str(doc.get("_id") or ""),
        "title": _first_text(doc.get("title"), doc.get("company_name"), "Untitled deck") or "Untitled deck",
        "company_name": _first_text(doc.get("company_name")),
        "mode": doc.get("mode") if doc.get("mode") in {"standard", "premium"} else "standard",
        "purpose": _first_text(doc.get("purpose")),
        "industry": _first_text(doc.get("industry")),
        "slide_count": int(doc.get("slide_count") or len(doc.get("compiled_slides") or []) or 0),
        "template_id": _first_text(doc.get("template_id"), design_profile.get("template_id")),
        "cover_headline": _first_text(
            compiled.get("headline"),
            props.get("headline") if isinstance(props, dict) else None,
            props.get("title") if isinstance(props, dict) else None,
            doc.get("title"),
        ),
        "cover_layout": _first_text(compiled.get("layout"), compiled.get("kit_component")),
        "accent": _first_text(
            _nested(design_tokens, "colors", "accent"),
            _nested(design_tokens, "color", "accent"),
            _nested(design_tokens, "palette", "accent"),
            compiled.get("accent"),
        ),
        "background": _first_text(
            _nested(design_tokens, "colors", "background"),
            _nested(design_tokens, "color", "background"),
            _nested(design_tokens, "palette", "background"),
            compiled.get("background"),
        ),
        "status": _project_status(doc),
        "created_at": _datetime_to_iso(doc.get("created_at")),
        "updated_at": _datetime_to_iso(doc.get("updated_at")),
    }


# ═══════════════════════════════════════════════════════════════════
# Slide serialization
# ═══════════════════════════════════════════════════════════════════



def _image_manifest_from_slide_docs(
    *,
    project_id: str,
    project: dict[str, Any],
    slides: list[dict[str, Any]],
) -> dict[str, Any]:
    entries: list[dict[str, Any]] = []
    required = 0
    resolved = 0
    for doc in slides:
        layout_params = doc.get("layout_params") if isinstance(doc.get("layout_params"), dict) else {}
        visual_plan = layout_params.get("visual_plan") if isinstance(layout_params.get("visual_plan"), dict) else {}
        render_decision = doc.get("render_decision") if isinstance(doc.get("render_decision"), dict) else {}
        needs_image = (
            bool(layout_params.get("needs_image"))
            or bool(visual_plan.get("needs_image"))
            or str(render_decision.get("modality") or "").lower() == "image"
        )
        image_url = str(doc.get("image_url") or doc.get("imageUrl") or "").strip()
        if needs_image:
            required += 1
            if image_url:
                resolved += 1
        entries.append({
            "slide_index": int(doc.get("index") or 0),
            "intent": doc.get("intent") or "",
            "needs_image": needs_image,
            "status": "resolved" if image_url else ("required_missing" if needs_image else "not_required"),
            "image_url": image_url or None,
            "image_source": doc.get("image_source"),
            "image_position": doc.get("image_position") or layout_params.get("image_position"),
            "image_intent": doc.get("image_intent") or layout_params.get("image_role"),
            "image_prompt": doc.get("image_prompt") or layout_params.get("image_prompt"),
        })
    return {
        "schema_version": "image-manifest.v1",
        "project_id": project_id,
        "mode": project.get("mode") or "standard",
        "source": "derived_from_persisted_slides",
        "generate_images_requested": required > 0,
        "required_count": required,
        "resolved_count": resolved,
        "missing_count": max(required - resolved, 0),
        "entries": entries,
    }


def _count_contract_from_slide_docs(
    *,
    project: dict[str, Any],
    slides: list[dict[str, Any]],
) -> dict[str, Any]:
    slide_count = int(project.get("slide_count") or len(slides) or 0)
    target_count = int(project.get("target_slide_count") or slide_count or len(slides) or 0)
    compiled = project.get("compiled_slides")
    compiled_count = len(compiled) if isinstance(compiled, list) else slide_count
    return {
        "schema_version": "deck-count-contract.v1",
        "source": "derived_from_persisted_slides",
        "target_slide_count": target_count,
        "skeleton_count": target_count,
        "writer_count": len(slides),
        "compiled_count": compiled_count,
        "status": "satisfied" if target_count == len(slides) == compiled_count else "mismatch",
    }


def _slide_doc_to_dto(doc: dict, design_tokens: dict | None = None) -> dict[str, Any]:
    """Public DTO sent to the frontend. Strips Mongo internals + raw.

    ``render_tokens`` is the single authoritative visual contract the
    frontend consumes verbatim (palette + fonts + background). It is resolved
    here, at serve time, from the deck's design_tokens + the slide's
    layout_params so EVERY served slide carries it — old, new, or regenerated —
    with no dependency on persistence timing. A persisted value (if any) wins.
    """
    # Extract compiled HTML artifact if available
    _artifacts = doc.get("artifacts") or {}
    _html_css_js = _artifacts.get("html_css_js") if isinstance(_artifacts, dict) else None
    _compiled_html = None
    _compiled_css = None
    _compiled_js = None
    if isinstance(_html_css_js, dict):
        _compiled_html = _html_css_js.get("html") or None
        _compiled_css = _html_css_js.get("css") or None
        _compiled_js = _html_css_js.get("js") or None

    # ── Resolve the single visual contract (authoritative) ──────────────
    _render_tokens = doc.get("render_tokens")
    if not _render_tokens:
        try:
            _render_tokens = resolve_render_tokens(
                layout_params=doc.get("layout_params"),
                design_tokens=design_tokens,
                intent=doc.get("intent") or "",
            )
        except Exception:  # noqa: BLE001 — never let token resolution break the read
            _render_tokens = None

    return {

        "id": str(doc["_id"]),
        "project_id": doc["project_id"],
        "index": doc["index"],
        "intent": doc.get("intent", ""),
        "layout": doc.get("layout", ""),
        "headline": doc.get("headline", ""),
        "subheadline": doc.get("subheadline", "") or "",
        "bullets": list(doc.get("bullets") or []),

        "body": doc.get("body", "") or "",
        "stat_blocks": list(doc.get("stat_blocks") or []),
        "quote": doc.get("quote") or None,
        "chart": doc.get("chart") or None,
        "table": doc.get("table") or None,
        "timeline": doc.get("timeline") or None,
        "comparison": doc.get("comparison") or None,
        "diagram": doc.get("diagram") or None,

        "image_prompt": doc.get("image_prompt") or "",
        "image_url": doc.get("image_url") or None,
        "image_source": doc.get("image_source") or None,
        "image_position": doc.get("image_position") or None,
        "image_intent": doc.get("image_intent") or None,
        "image_fit": doc.get("image_fit") or None,
        "speaker_notes": doc.get("speaker_notes") or "",
        "citations": list(doc.get("citations") or []),
        "links": list(doc.get("links") or []),
        "render_decision": doc.get("render_decision") or None,
        "team_members": list(doc.get("team_members") or []),
        "requires_user_input": bool(doc.get("requires_user_input", False)),
        "user_input_kind": doc.get("user_input_kind") or None,
        "user_input_reason": doc.get("user_input_reason") or None,
        "company_icon_url": doc.get("company_icon_url"),
        "company_icon_hidden": bool(doc.get("company_icon_hidden", False)),
        "company_icon_position": doc.get("company_icon_position") or None,
        "company_icon_opacity": doc.get("company_icon_opacity"),
        "rationale": doc.get("rationale") or "",

        "purpose": doc.get("purpose") or "",
        "source_model": doc.get("source_model") or None,
        "score": doc.get("score"),
        "version": int(doc.get("version", 1)),
        "updated_at": doc.get("updated_at"),
        "background_color": doc.get("background_color") or None,
        "background_gradient": doc.get("background_gradient") or None,
        "icons": list(doc.get("icons") or []),
        "layout_params": doc.get("layout_params") or None,
        # SINGLE authoritative visual contract — frontend consumes verbatim.
        "render_tokens": _render_tokens or None,
        "background_style": (doc.get("layout_params") or {}).get("background_style") if isinstance(doc.get("layout_params"), dict) else None,
        "background_layers": (doc.get("layout_params") or {}).get("background_layers") if isinstance(doc.get("layout_params"), dict) else None,
        "visual_plan": (doc.get("layout_params") or {}).get("visual_plan") if isinstance(doc.get("layout_params"), dict) else None,
        "image_manifest_honored": (doc.get("layout_params") or {}).get("image_manifest_honored") if isinstance(doc.get("layout_params"), dict) else None,
        "visual_plan_honored": (doc.get("layout_params") or {}).get("visual_plan_honored") if isinstance(doc.get("layout_params"), dict) else None,
        "slide_spec": doc.get("slide_spec") or None,
        "layout_ast": doc.get("layout_ast") or None,
        "presentation_ast": doc.get("presentation_ast") or None,
        "constraint_layout": doc.get("constraint_layout") or None,
        "qa_contract": doc.get("qa_contract") or None,
        "repair_actions": list(doc.get("repair_actions") or []),
        "last_repair_action": doc.get("last_repair_action") or None,
        "production_quality_gate": doc.get("production_quality_gate") or None,
        # Compiled HTML artifact — enables iframe render path in frontend
        "_compiled_html": _compiled_html,
        "_compiled_css": _compiled_css,
        "_compiled_js": _compiled_js,
        # Trust layer (Group 1): per-field provenance labels
        # (verified_data | founder_narrative) + fact refs, harvested from
        # raw["provenance"] which is otherwise stripped from the DTO.
        "provenance": _extract_provenance(doc),
    }


def _extract_provenance(doc: dict) -> dict[str, Any]:
    """Surface the trust-layer provenance annotations for the frontend
    TrustOverlay without leaking the rest of the raw writer payload."""
    raw = doc.get("raw")
    prov = (raw or {}).get("provenance", {}) if isinstance(raw, dict) else {}
    if not isinstance(prov, dict):
        return {}
    return {
        "labels": dict(prov.get("labels") or {}),
        "fact_refs": dict(prov.get("fact_refs") or {}),
        "critical_intent": bool(prov.get("critical_intent", False)),
        "unsupported_numeric_count": int(prov.get("unsupported_numeric_count") or 0),
    }


# ═══════════════════════════════════════════════════════════════════
# GET slides
# ═══════════════════════════════════════════════════════════════════




@router.get("/projects")
async def list_projects(
    limit: int = Query(default=60, ge=1, le=100),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Recent V4 decks for the Mode page gallery."""
    query = _project_list_query(user)
    cursor = db.presentations.find(query, _PROJECT_LIST_PROJECTION).sort("updated_at", -1).limit(limit)
    docs = await cursor.to_list(length=limit)
    projects = [_project_doc_to_summary(doc) for doc in docs]
    return {"projects": projects, "total": len(projects), "limit": limit}


@router.get("/projects/{project_id}/slides")
async def list_slides(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "mode": 1, "title": 1, "purpose": 1,
            "created_from": 1, "input_method": 1, "generation_state": 1,
            "completed_at": 1, "updated_at": 1, "target_slide_count": 1,

            "narrative_arc": 1, "slide_count": 1, "company_icon_url": 1,
            "intent_summary": 1, "company_name": 1,
            # Design system tokens for frontend rendering.
            "design_tokens": 1, "design_system": 1,
            # Slice 1 (Trust Honesty) export-readiness + Slice 3 provider
            # telemetry so the editor/export UI can gate without a second call.
            "export_ready": 1, "quality_state": 1, "export_blockers": 1,
            "failed_providers": 1, "degraded_evidence": 1,
            "evidence_density": 1, "provider_summary": 1,
            # Trust layer (Group 1, Task 4): fact ledger + provenance + verdict.
            "trust_data": 1,
            # Phase 8 (Design Quality Gate): deck-level visual verdict.
            "design_verdict": 1,
            # v2 architecture contract: Presentation AST + deck health.
            "deck_spec": 1,
            "deck_health": 1,
            "image_manifest": 1,
            "count_contract": 1,
            # M6/M7 rendered-pixel QA loop state for Studio console hydration.
            "visual_pixel_qa": 1,
            "visual_pixel_qa_status": 1,
            "visual_pixel_qa_score": 1,
            "visual_pixel_qa_loop_status": 1,
            "visual_pixel_qa_repair_count": 1,
            "visual_pixel_qa_iterations": 1,
        },
    )
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    _trust = proj.get("trust_data") or {}
    _citation_verdict = _trust.get("citation_verdict") if isinstance(_trust, dict) else None
    _image_manifest = proj.get("image_manifest") or _image_manifest_from_slide_docs(
        project_id=project_id,
        project=proj,
        slides=docs,
    )
    _count_contract = proj.get("count_contract") or _count_contract_from_slide_docs(
        project=proj,
        slides=docs,
    )
    return {
        "project": {
            "id": project_id,
            "title": proj.get("title", ""),
            "mode": proj.get("mode", "standard"),
            "purpose": proj.get("purpose", "") or "",
            "narrative_arc": proj.get("narrative_arc", "") or "",
            "slide_count": int(proj.get("slide_count", len(docs))),
            "target_slide_count": int(proj.get("target_slide_count") or proj.get("slide_count") or len(docs)),
            "created_from": proj.get("created_from"),
            "input_method": proj.get("input_method"),
            "generation_state": proj.get("generation_state"),
            "completed_at": _datetime_to_iso(proj.get("completed_at")),
            "updated_at": _datetime_to_iso(proj.get("updated_at")),
            "company_icon_url": proj.get("company_icon_url"),
            "company_name": proj.get("company_name") or None,
            "intent_summary": list(proj.get("intent_summary") or []),
            # Slice 1 export-readiness contract (pre-Slice-1 decks → None).
            "export_ready": proj.get("export_ready"),
            "quality_state": proj.get("quality_state"),
            "export_blockers": list(proj.get("export_blockers") or []),
            # Slice 3 provider telemetry.
            "failed_providers": list(proj.get("failed_providers") or []),
            "degraded_evidence": proj.get("degraded_evidence"),
            "evidence_density": proj.get("evidence_density"),
            "provider_summary": dict(proj.get("provider_summary") or {}),
            # Trust layer (Group 1): deck-level verdict + provenance summary.
            "citation_verdict": _citation_verdict,
            "provenance_summary": _trust.get("provenance_summary") if isinstance(_trust, dict) else None,
            "trust_export_ready": (_citation_verdict or {}).get("export_ready_trust") if isinstance(_citation_verdict, dict) else None,
            "verified_count": (_citation_verdict or {}).get("verified_count") if isinstance(_citation_verdict, dict) else None,
            # Phase 8 (Design Quality Gate): deck-level visual verdict.
            "design_verdict": proj.get("design_verdict"),
            "deck_spec": proj.get("deck_spec"),
            "deck_health": proj.get("deck_health"),
            "image_manifest": _image_manifest,
            "count_contract": _count_contract,
            "visual_pixel_qa": proj.get("visual_pixel_qa"),
            "visual_pixel_qa_status": proj.get("visual_pixel_qa_status"),
            "visual_pixel_qa_score": proj.get("visual_pixel_qa_score"),
            "visual_pixel_qa_loop_status": proj.get("visual_pixel_qa_loop_status"),
            "visual_pixel_qa_repair_count": proj.get("visual_pixel_qa_repair_count"),
            "visual_pixel_qa_iterations": list(proj.get("visual_pixel_qa_iterations") or []),
            # Design system tokens for frontend slide rendering.
            "design_tokens": proj.get("design_tokens") or None,
            "design_system": proj.get("design_system") or None,
        },
        "slides": [_slide_doc_to_dto(d, design_tokens=proj.get("design_tokens")) for d in docs],
    }


# ═══════════════════════════════════════════════════════════════════
# GET PPTX export (Phase 13 — 80% fidelity static export)
# ═══════════════════════════════════════════════════════════════════


def _safe_filename_slug(value: str, fallback: str = "presentation") -> str:
    """Sanitize a deck title for use in Content-Disposition.

    We strip every char that isn't alphanumeric, hyphen, or underscore
    so the filename is safe across Windows/macOS/Linux and won't
    require quoting. Empty result → fallback.
    """
    s = re.sub(r"[^A-Za-z0-9_\-]+", "_", (value or "").strip())
    s = s.strip("_")[:80]
    return s or fallback


async def _persist_export_visual_qa_manifest(
    db: AsyncIOMotorDatabase,
    project_id: str,
    project: dict[str, Any],
    *,
    artifact_format: str,
    artifact_filename: str,
    media_type: str,
    artifact_size_bytes: int | None = None,
) -> dict[str, Any]:
    manifest = build_visual_qa_manifest(
        project,
        action="export",
        artifact_format=artifact_format,
        artifact_size_bytes=artifact_size_bytes,
    )
    artifact = None
    if artifact_size_bytes is not None:
        artifact = build_visual_qa_release_artifact(
            project,
            manifest,
            artifact_format=artifact_format,
            filename=artifact_filename,
            media_type=media_type,
            artifact_size_bytes=artifact_size_bytes,
        )
    await persist_visual_qa_manifest(db, project_id, manifest, action="export", artifact=artifact)
    return manifest


async def _ensure_measured_visual_qa_before_export(
    db: AsyncIOMotorDatabase,
    project_id: str,
    project: dict[str, Any],
    *,
    request: Request | None = None,
    user: dict | None = None,
) -> dict[str, Any]:
    """Run browser pixel QA once before release when the deck is still unknown.

    Legacy decks remain exportable through the gate, but new generated decks
    should not produce release manifests with ``visual_qa_state=unknown`` when
    Server4 can capture the real Studio canvas and persist measured QA first.
    Explicitly blocked reports are not overwritten here; they continue to stop
    direct API exports until the user runs the repair flow.
    """

    gate = visual_qa_gate_from_project(project)
    if gate.state != "unknown":
        return project

    try:
        qa_result = await run_visual_pixel_qa_loop(
            project_id,
            _VisualPixelQaBody(
                auto_repair=True,
                repair_iterations=1,
                rerun_after_repair=True,
                per_slide_timeout_s=20.0,
            ),
            request=request,
            user=user,
            db=db,
        )
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "v4_pre_export_visual_qa_failed",
            project_id=project_id,
            error=str(exc)[:200],
        )
        raise HTTPException(
            status_code=409,
            detail={
                "code": "pre_export_visual_qa_failed",
                "message": "Browser visual QA could not run before export.",
                "error": str(exc)[:300],
            },
        ) from exc

    refreshed = await db.presentations.find_one(
        {"_id": project_id},
        VISUAL_QA_PROJECT_PROJECTION,
    )
    merged = {**project}
    if isinstance(refreshed, dict):
        merged.update(refreshed)
    report = qa_result.get("report") if isinstance(qa_result, dict) else None
    if isinstance(report, dict) and not isinstance(merged.get("visual_pixel_qa"), dict):
        merged["visual_pixel_qa"] = report
        merged["visual_pixel_qa_status"] = report.get("status")
        merged["visual_pixel_qa_score"] = report.get("score")
    loop_status = qa_result.get("loop_status") if isinstance(qa_result, dict) else None
    if loop_status and not merged.get("visual_pixel_qa_loop_status"):
        merged["visual_pixel_qa_loop_status"] = loop_status
    return merged


@router.get("/projects/{project_id}/export/pptx")
async def export_project_pptx(
    project_id: str,
    request: Request = None,
    force: bool = False,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Stream a .pptx export of the v4 deck.

    Sync only — for the typical 8-15 slide deck, building the file is
    well under one second. Larger decks may move to a Celery worker
    later.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "purpose": 1, "slide_count": 1,
            "export_ready": 1, "quality_state": 1, "export_blockers": 1,
            "production_quality_gate": 1,
            **VISUAL_QA_PROJECT_PROJECTION,
        },
    )
    is_premium = _is_premium_user(user)
    export_ready = proj.get("export_ready", True)
    if not export_ready:
        # Self-heal a stale "blocked" verdict (e.g. a decorative/background image
        # that older contract logic wrongly hard-required) before refusing export.
        from app.services.v4.export_readiness_refresh import refresh_export_readiness
        refreshed = await refresh_export_readiness(db, project_id, proj)
        if refreshed:
            proj.update(refreshed)
            export_ready = True
    if not export_ready and not (force and is_premium):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=409,
            content={
                "code": "export_blocked_quality_gate",
                "message": "This deck has unresolved production-quality blockers and cannot be exported.",
                "quality_state": proj.get("quality_state", "blocked"),
                "export_blockers": proj.get("export_blockers", []),
            },
        )
    proj = await _ensure_measured_visual_qa_before_export(
        db,
        project_id,
        proj,
        request=request,
        user=user,
    )
    assert_visual_qa_allows_release(proj)

    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    auth_token = _capture_auth_token_for_request(request, proj)
    frontend_origin = getattr(settings, "FRONTEND_ORIGIN", None) or "http://localhost:8080"

    # Fidelity: PPTX is built from screenshots of the CANONICAL premium_renderer
    # output (the same HTML served at /render.html) — NOT the React editor route.
    # This is what the investor sees: our OKLab backgrounds, typography, and
    # composition. Pure CSS/SVG → deterministic, reliable capture at 2x (4K).
    from app.services.v4.slide_screenshot import (
        capture_premium_deck_screenshots_strict,
        DeckRenderIncompleteError,
    )
    from app.services.v4.screenshot_exports import build_pptx_from_screenshots
    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

    _tokens = proj.get("design_tokens") if isinstance(proj.get("design_tokens"), dict) else {}
    _company = str(proj.get("company_name") or proj.get("title") or "")
    _industry = str(proj.get("industry") or _tokens.get("industry") or _tokens.get("category") or "")

    try:
        deck_html = render_premium_deck(
            slides=docs, company_name=_company, industry=_industry,
            description=str(proj.get("title") or ""),
        )
        pngs = await capture_premium_deck_screenshots_strict(
            html=deck_html,
            slide_count=len(docs),
            per_slide_timeout_s=20.0,
            device_scale_factor=2.0,
        )
        pptx_bytes = build_pptx_from_screenshots(pngs, proj.get("title") or "presentation")
        if not pptx_bytes:
            raise ValueError("PPTX assembly produced no output")
    except DeckRenderIncompleteError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "export_render_incomplete",
                "message": "Some slides could not be rendered, so the PPTX would not match your deck. Please retry; if it persists, ensure the deck preview is loading.",
                "failed_slides": exc.failed_indices,
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "v4_pptx_export_failed",
            project_id=project_id,
            error=str(exc)[:200],
        )
        raise HTTPException(status_code=500, detail="PPTX export failed") from exc

    fname = _safe_filename_slug(proj.get("title") or "presentation") + ".pptx"
    media_type = (
        "application/vnd.openxmlformats-officedocument."
        "presentationml.presentation"
    )
    visual_manifest = await _persist_export_visual_qa_manifest(
        db,
        project_id,
        proj,
        artifact_format="pptx",
        artifact_filename=fname,
        media_type=media_type,
        artifact_size_bytes=len(pptx_bytes),
    )
    return Response(
        content=pptx_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Length": str(len(pptx_bytes)),
            **visual_qa_manifest_headers(visual_manifest),
        },
    )


@router.get("/projects/{project_id}/render.html")
async def render_project_html(
    project_id: str,
    request: Request = None,
    slide: int | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Serve the deck as the canonical premium HTML (the deterministic
    ``premium_renderer``). This is the single source of truth for display,
    export (PDF/PPTX/DOCX screenshot+vector), and the visual-QA gate — so what
    the user sees equals what they download. Append ``?export=1`` for a stacked,
    animation-frozen layout suitable for per-slide capture. Append ``?slide=N``
    to render ONLY slide N (full-size, no nav) — what the live editor embeds per
    slide so its preview is byte-identical to that slide in the export.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "industry": 1, "purpose": 1,
        },
    )
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    tokens = proj.get("design_tokens") if isinstance(proj.get("design_tokens"), dict) else {}
    industry = str(proj.get("industry") or tokens.get("industry") or tokens.get("category") or "")
    company = str(proj.get("company_name") or proj.get("title") or "")
    description = str(proj.get("title") or "")
    chosen_palette = str(tokens.get("palette_name") or "")

    try:
        from app.services.v4.rendering_engine.premium_renderer import render_premium_deck
        _only = None
        if slide is not None and 0 <= slide < len(docs):
            _only = slide
        html = render_premium_deck(
            slides=docs,
            company_name=company,
            industry=industry,
            description=description,
            palette_name=chosen_palette,
            only_index=_only,
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("v4_render_html_failed", project_id=project_id, error=str(exc)[:200])
        raise HTTPException(status_code=500, detail="Deck render failed") from exc

    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Cache-Control": "no-store"},
    )


@router.post("/projects/{project_id}/render-slides")
async def render_project_slides(
    project_id: str,
    body: dict | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict:
    """Render EVERY slide as standalone premium HTML in ONE render pass — the
    same engine (``premium_renderer``) that produces the exported PDF/PPTX. The
    live editor embeds these per slide so the preview is byte-identical to the
    download, with a single render for the whole deck (not one per slide).

    If the body carries ``slides`` (the live, in-editor slide data) those are
    rendered directly — so edits appear instantly with no DB-write race. Else
    the persisted slides are loaded from the DB.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "industry": 1, "purpose": 1,
        },
    )

    incoming = body.get("slides") if isinstance(body, dict) else None
    if isinstance(incoming, list) and incoming:
        docs = sorted(
            [s for s in incoming if isinstance(s, dict)],
            key=lambda s: s.get("index", 0),
        )
    else:
        cursor = db.slides.find({
            "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
        }).sort("index", 1)
        docs = await cursor.to_list(length=200)

    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    tokens = proj.get("design_tokens") if isinstance(proj.get("design_tokens"), dict) else {}
    industry = str(proj.get("industry") or tokens.get("industry") or tokens.get("category") or "")
    company = str(proj.get("company_name") or proj.get("title") or "")
    description = str(proj.get("title") or "")
    chosen_palette = str(tokens.get("palette_name") or "")

    try:
        from app.services.v4.rendering_engine.premium_renderer import render_premium_deck
        html_list = render_premium_deck(
            slides=docs, company_name=company, industry=industry,
            description=description, palette_name=chosen_palette, per_slide=True,
        )
    except Exception as exc:  # noqa: BLE001
        logger.error("v4_render_slides_failed", project_id=project_id, error=str(exc)[:200])
        raise HTTPException(status_code=500, detail="Deck render failed") from exc

    if not isinstance(html_list, list):
        html_list = [html_list]
    return {"slides": html_list, "count": len(html_list)}


@router.get("/palettes")
async def list_palettes() -> dict:
    """The deck theme catalog — every palette the engine can render, for the
    editor's theme/background picker. Each entry: name, mood, domains, accent."""
    try:
        from app.services.v4.rendering_engine.color_intelligence import get_palette_names
        return {"palettes": get_palette_names()}
    except Exception as exc:  # noqa: BLE001
        logger.error("v4_list_palettes_failed", error=str(exc)[:160])
        return {"palettes": []}


class _ThemeBody(BaseModel):
    palette_name: str


@router.post("/projects/{project_id}/theme")
async def set_project_theme(
    project_id: str,
    body: _ThemeBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict:
    """Pin the deck's palette/theme. Persisted on the project's design_tokens and
    honored by the render endpoints, so picking a theme re-skins the whole deck
    (canvas + export) consistently."""
    await _load_owned_project(db, project_id, user, projection={"user_id": 1})

    name = (body.palette_name or "").strip()
    # Validate against the catalog (empty name == revert to auto-selection).
    if name:
        try:
            from app.services.v4.rendering_engine.color_intelligence import get_palette_names
            valid = {p["name"] for p in get_palette_names()}
            if name not in valid:
                raise HTTPException(status_code=400, detail=f"Unknown palette: {name}")
        except HTTPException:
            raise
        except Exception:  # noqa: BLE001
            pass

    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"design_tokens.palette_name": name}},
    )
    return {"ok": True, "palette_name": name}


@router.get("/projects/{project_id}/export/pdf")
async def export_project_pdf(
    project_id: str,
    request: Request = None,
    force: bool = False,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Stream a .pdf export of the v4 deck.

    Renders the canonical ``premium_renderer`` HTML (the same output served at
    /render.html and designed against) and captures each slide via Playwright,
    then wraps the pages into a PDF. This guarantees the investor's download is
    our real premium output — OKLab backgrounds, typography, composition — not
    the React editor's WebGL render.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "purpose": 1, "slide_count": 1,
            "export_ready": 1, "quality_state": 1, "export_blockers": 1,
            "production_quality_gate": 1,
            **VISUAL_QA_PROJECT_PROJECTION,
        },
    )
    is_premium = _is_premium_user(user)
    export_ready = proj.get("export_ready", True)
    if not export_ready:
        # Self-heal a stale "blocked" verdict before refusing export (see pptx).
        from app.services.v4.export_readiness_refresh import refresh_export_readiness
        refreshed = await refresh_export_readiness(db, project_id, proj)
        if refreshed:
            proj.update(refreshed)
            export_ready = True
    if not export_ready and not (force and is_premium):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=409,
            content={
                "code": "export_blocked_quality_gate",
                "message": "This deck has unresolved production-quality blockers and cannot be exported.",
                "quality_state": proj.get("quality_state", "blocked"),
                "export_blockers": proj.get("export_blockers", []),
            },
        )
    proj = await _ensure_measured_visual_qa_before_export(
        db,
        project_id,
        proj,
        request=request,
        user=user,
    )
    assert_visual_qa_allows_release(proj)

    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    auth_token = _capture_auth_token_for_request(request, proj)
    frontend_origin = getattr(settings, "FRONTEND_ORIGIN", None) or "http://localhost:8080"

    from app.services.v4.slide_screenshot import (
        capture_premium_deck_screenshots_strict,
        DeckRenderIncompleteError,
    )
    from app.services.v4.screenshot_exports import build_pdf_from_screenshots
    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

    _tokens = proj.get("design_tokens") if isinstance(proj.get("design_tokens"), dict) else {}
    _company = str(proj.get("company_name") or proj.get("title") or "")
    _industry = str(proj.get("industry") or _tokens.get("industry") or _tokens.get("category") or "")

    try:
        deck_html = render_premium_deck(
            slides=docs, company_name=_company, industry=_industry,
            description=str(proj.get("title") or ""),
        )
        pngs = await capture_premium_deck_screenshots_strict(
            html=deck_html,
            slide_count=len(docs),
            per_slide_timeout_s=20.0,
            device_scale_factor=2.0,
        )
        pdf_bytes = build_pdf_from_screenshots(pngs, proj.get("title") or "presentation")
    except DeckRenderIncompleteError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "export_render_incomplete",
                "message": "Some slides could not be rendered, so the PDF would not match your deck. Please retry; if it persists, ensure the deck preview is loading.",
                "failed_slides": exc.failed_indices,
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "v4_pdf_export_failed",
            project_id=project_id,
            error=str(exc)[:200],
        )
        raise HTTPException(status_code=500, detail="PDF export failed") from exc

    fname = _safe_filename_slug(proj.get("title") or "presentation") + ".pdf"
    visual_manifest = await _persist_export_visual_qa_manifest(
        db,
        project_id,
        proj,
        artifact_format="pdf",
        artifact_filename=fname,
        media_type="application/pdf",
        artifact_size_bytes=len(pdf_bytes),
    )
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Length": str(len(pdf_bytes)),
            **visual_qa_manifest_headers(visual_manifest),
        },
    )


@router.get("/projects/{project_id}/export/docx")
async def export_project_docx(
    project_id: str,
    request: Request,
    force: bool = False,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Stream a .docx export of the v4 deck.

    Renders screenshots of the compiled slides via Playwright and wraps them
    into a Word document.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "purpose": 1, "slide_count": 1,
            "export_ready": 1, "quality_state": 1, "export_blockers": 1,
            "production_quality_gate": 1,
            **VISUAL_QA_PROJECT_PROJECTION,
        },
    )
    is_premium = _is_premium_user(user)
    export_ready = proj.get("export_ready", True)
    if not export_ready:
        # Self-heal a stale "blocked" verdict before refusing export (see pptx).
        from app.services.v4.export_readiness_refresh import refresh_export_readiness
        refreshed = await refresh_export_readiness(db, project_id, proj)
        if refreshed:
            proj.update(refreshed)
            export_ready = True
    if not export_ready and not (force and is_premium):
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=409,
            content={
                "code": "export_blocked_quality_gate",
                "message": "This deck has unresolved production-quality blockers and cannot be exported.",
                "quality_state": proj.get("quality_state", "blocked"),
                "export_blockers": proj.get("export_blockers", []),
            },
        )
    proj = await _ensure_measured_visual_qa_before_export(
        db,
        project_id,
        proj,
        request=request,
        user=user,
    )
    assert_visual_qa_allows_release(proj)

    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    # Extract auth token from request to pass to the headless frontend.
    auth_token = _capture_auth_token_for_request(request, proj)

    # Capture screenshots of the CANONICAL premium_renderer output (same as
    # PDF/PPTX) — not the React editor route.
    from app.services.v4.slide_screenshot import (
        capture_premium_deck_screenshots_strict,
        DeckRenderIncompleteError,
    )
    from app.services.v4.screenshot_exports import build_docx_from_screenshots
    from app.services.v4.rendering_engine.premium_renderer import render_premium_deck

    slide_count = len(docs)
    _tokens = proj.get("design_tokens") if isinstance(proj.get("design_tokens"), dict) else {}
    _company = str(proj.get("company_name") or proj.get("title") or "")
    _industry = str(proj.get("industry") or _tokens.get("industry") or _tokens.get("category") or "")

    try:
        deck_html = render_premium_deck(
            slides=docs, company_name=_company, industry=_industry,
            description=str(proj.get("title") or ""),
        )
        pngs = await capture_premium_deck_screenshots_strict(
            html=deck_html,
            slide_count=slide_count,
            per_slide_timeout_s=20.0,
            device_scale_factor=2.0,
        )
        docx_bytes = build_docx_from_screenshots(pngs, proj.get("title") or "presentation")
    except DeckRenderIncompleteError as exc:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "export_render_incomplete",
                "message": "Some slides could not be rendered, so the DOCX would not match your deck. Please retry; if it persists, ensure the deck preview is loading.",
                "failed_slides": exc.failed_indices,
            },
        ) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except Exception as exc:  # noqa: BLE001
        logger.error(
            "v4_docx_export_failed",
            project_id=project_id,
            error=str(exc)[:200],
        )
        raise HTTPException(status_code=500, detail="DOCX export failed") from exc

    fname = _safe_filename_slug(proj.get("title") or "presentation") + ".docx"
    media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    visual_manifest = await _persist_export_visual_qa_manifest(
        db,
        project_id,
        proj,
        artifact_format="docx",
        artifact_filename=fname,
        media_type=media_type,
        artifact_size_bytes=len(docx_bytes),
    )
    return Response(
        content=docx_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Length": str(len(docx_bytes)),
            **visual_qa_manifest_headers(visual_manifest),
        },
    )


@router.get("/projects/{project_id}/export/json")
async def export_project_json(
    project_id: str,
    request: Request = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> Response:
    """Export the full v4 deck as lossless JSON.

    Useful for backups, migration, and version control. Returns every
    slide DTO plus project metadata as a single JSON document.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1, "title": 1, "design_tokens": 1,
            "company_name": 1, "purpose": 1, "slide_count": 1,
            "narrative_arc": 1, "industry": 1,
            # Trust + design artifacts so the JSON export is lossless (Req 16.4).
            "trust_data": 1, "design_verdict": 1,
            **VISUAL_QA_PROJECT_PROJECTION,
        },
    )
    proj = await _ensure_measured_visual_qa_before_export(
        db,
        project_id,
        proj,
        request=request,
        user=user,
    )
    assert_visual_qa_allows_release(proj)
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    docs = await cursor.to_list(length=200)
    if not docs:
        raise HTTPException(
            status_code=409,
            detail="No slides exist for this project yet — generate the deck first.",
        )

    slide_dtos = [_slide_doc_to_dto(d) for d in docs]
    # Lossless export via the shared serialization contract — includes
    # per-field provenance labels + Fact-Ledger refs (Property 7 / Req 16.4).
    from app.services.v4.deck_serialization import build_deck_export, deck_to_json
    export_payload = build_deck_export(
        project={**dict(proj), "project_id": project_id},
        slide_dtos=slide_dtos,
    )
    visual_manifest = build_visual_qa_manifest(
        proj,
        action="export",
        artifact_format="json",
    )
    export_payload["visual_qa_manifest"] = visual_manifest

    export_json = deck_to_json(export_payload)
    fname = _safe_filename_slug(proj.get("title") or "presentation") + ".barise.json"
    export_bytes = export_json.encode("utf-8")
    artifact = build_visual_qa_release_artifact(
        proj,
        visual_manifest,
        artifact_format="json",
        filename=fname,
        media_type="application/json",
        artifact_size_bytes=len(export_bytes),
    )
    await persist_visual_qa_manifest(db, project_id, visual_manifest, action="export", artifact=artifact)
    return Response(
        content=export_bytes,
        media_type="application/json",
        headers={
            "Content-Disposition": f'attachment; filename="{fname}"',
            "Content-Length": str(len(export_bytes)),
            **visual_qa_manifest_headers(visual_manifest),
        },
    )


# ═══════════════════════════════════════════════════════════════════
# PATCH slide (partial edit)
# ═══════════════════════════════════════════════════════════════════


async def _load_visual_qa_audit_project(
    db: AsyncIOMotorDatabase,
    project_id: str,
    user: Optional[dict],
) -> dict[str, Any]:
    projection = VISUAL_QA_MANIFEST_AUDIT_PROJECTION
    if user and user.get("role") == "admin":
        proj = await db.presentations.find_one({"_id": project_id}, projection)
        if not proj:
            raise HTTPException(status_code=404, detail="project not found")
        return proj
    return await _load_owned_project(db, project_id, user, projection=projection)


def _visual_qa_action(value: str) -> str:
    action = str(value or "all").strip().lower()
    if action not in {"all", "export", "share"}:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_visual_qa_action",
                "message": "action must be one of: all, export, share",
            },
        )
    return action


def _visual_qa_limit(value: Any) -> int:
    try:
        limit = int(value)
    except Exception:
        limit = 50
    return max(1, min(limit, 200))


@router.get("/projects/{project_id}/visual-qa/audit")
async def get_visual_qa_release_audit(
    project_id: str,
    action: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=200),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Return release-manifest and artifact provenance for export/share audit."""
    project = await _load_visual_qa_audit_project(db, project_id, user)
    action = _visual_qa_action(action)
    limit = _visual_qa_limit(limit)
    manifests = list_visual_qa_manifests(project, action=action, limit=limit)
    artifacts = list_visual_qa_release_artifacts(project, action=action, limit=limit)
    return {
        "ok": True,
        "project_id": project_id,
        "owner_user_id": project.get("user_id"),
        "project": {
            "title": project.get("title"),
            "mode": project.get("mode"),
            "company_name": project.get("company_name"),
            "slide_count": int(project.get("slide_count") or 0),
        },
        "current_visual_qa_gate": asdict(visual_qa_gate_from_project(project)),
        "action": action,
        "counts": {
            "manifests": len(manifests),
            "artifacts": len(artifacts),
        },
        "latest": {
            "export_manifest": project.get("last_visual_qa_export_manifest"),
            "share_manifest": project.get("last_visual_qa_share_manifest"),
        },
        "manifests": manifests,
        "artifacts": artifacts,
        "retention": {
            "max_export_manifests_per_project": VISUAL_QA_RELEASE_RETENTION_LIMIT,
            "max_share_manifests_per_project": VISUAL_QA_RELEASE_RETENTION_LIMIT,
            "max_export_artifacts_per_project": VISUAL_QA_RELEASE_RETENTION_LIMIT,
            "max_share_artifacts_per_project": VISUAL_QA_RELEASE_RETENTION_LIMIT,
        },
    }


@router.get("/projects/{project_id}/visual-qa/manifests")
async def list_visual_qa_release_manifests(
    project_id: str,
    action: str = Query(default="all"),
    limit: int = Query(default=50, ge=1, le=200),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_visual_qa_audit_project(db, project_id, user)
    action = _visual_qa_action(action)
    limit = _visual_qa_limit(limit)
    return {
        "ok": True,
        "project_id": project_id,
        "action": action,
        "manifests": list_visual_qa_manifests(project, action=action, limit=limit),
    }


@router.get("/projects/{project_id}/visual-qa/manifests/{manifest_id}")
async def get_visual_qa_release_manifest(
    project_id: str,
    manifest_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_visual_qa_audit_project(db, project_id, user)
    manifest = find_visual_qa_manifest(project, manifest_id)
    if not manifest:
        raise HTTPException(
            status_code=404,
            detail={
                "code": "visual_qa_manifest_not_found",
                "message": "No visual QA release manifest exists for this project with that id.",
            },
        )
    return {
        "ok": True,
        "project_id": project_id,
        "manifest_id": manifest_id,
        "manifest": manifest,
        "artifacts": list_visual_qa_release_artifacts(project, action="all", manifest_id=manifest_id, limit=50),
    }


@router.get("/projects/{project_id}/visual-qa/observability")
async def get_visual_qa_release_observability(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_visual_qa_audit_project(db, project_id, user)
    return {
        "ok": True,
        "project_id": project_id,
        "owner_user_id": project.get("user_id"),
        "observability": build_visual_qa_release_observability(project),
    }


@router.post("/projects/{project_id}/visual-qa/cleanup")
async def cleanup_visual_qa_release_audit(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_visual_qa_audit_project(db, project_id, user)
    cleanup = await cleanup_visual_qa_release_audit_records(db, project_id, project)
    return {
        "ok": True,
        "project_id": project_id,
        "owner_user_id": project.get("user_id"),
        **cleanup,
    }


class _ReorderSlidesBody(BaseModel):
    # Existing slide indexes in the desired visual order. Indexes are
    # stable identifiers for the current persisted deck during this call;
    # the route rewrites them to 0..N-1 after validation.
    order: list[int] = Field(..., min_length=1, max_length=200)


def _validated_reorder(order: list[int], existing_indices: list[int]) -> list[int]:
    normalized = [int(i) for i in order]
    expected = set(existing_indices)
    actual = set(normalized)
    if len(normalized) != len(existing_indices):
        raise ValueError("order must include every slide exactly once")
    if len(actual) != len(normalized):
        raise ValueError("order contains duplicate slide indexes")
    if actual != expected:
        unknown = sorted(actual - expected)
        missing = sorted(expected - actual)
        detail = []
        if unknown:
            detail.append(f"unknown={unknown[:8]}")
        if missing:
            detail.append(f"missing={missing[:8]}")
        suffix = f" ({'; '.join(detail)})" if detail else ""
        raise ValueError(f"order does not match current slides{suffix}")
    return normalized


def _reindex_skeleton(v4_skeleton: Any, order: list[int]) -> Any:
    if not isinstance(v4_skeleton, dict) or not isinstance(v4_skeleton.get("slides"), list):
        return v4_skeleton
    slides = v4_skeleton.get("slides") or []
    by_index: dict[int, dict[str, Any]] = {}
    for fallback_index, slide in enumerate(slides):
        if not isinstance(slide, dict):
            continue
        raw_index = slide.get("index", fallback_index)
        if isinstance(raw_index, bool):
            continue
        try:
            by_index[int(raw_index)] = slide
        except (TypeError, ValueError):
            continue
    if set(by_index) != set(order):
        return v4_skeleton

    next_skeleton = copy.deepcopy(v4_skeleton)
    next_skeleton["slides"] = [
        {**copy.deepcopy(by_index[old_index]), "index": new_index}
        for new_index, old_index in enumerate(order)
    ]
    return next_skeleton


def _reindex_compiled_slides(compiled_slides: list[Any], order: list[int]) -> list[dict[str, Any]]:
    by_index: dict[int, dict[str, Any]] = {}
    for fallback_index, slide in enumerate(compiled_slides):
        if not isinstance(slide, dict):
            continue
        raw_index = slide.get("slide_index", fallback_index)
        if isinstance(raw_index, bool):
            continue
        try:
            by_index[int(raw_index)] = slide
        except (TypeError, ValueError):
            continue
    if set(by_index) != set(order):
        raise ValueError("compiled slide order is out of sync with slide documents")

    reordered: list[dict[str, Any]] = []
    for new_index, old_index in enumerate(order):
        slide = copy.deepcopy(by_index[old_index])
        slide["slide_index"] = new_index
        reordered.append(slide)
    return reordered


@router.patch("/projects/{project_id}/slides/reorder")
async def reorder_slides(
    project_id: str,
    body: _ReorderSlidesBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={
            "user_id": 1,
            "compiled_slides": 1,
            "v4_skeleton": 1,
            "intent_summary": 1,
        },
    )
    slide_docs = await db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1).to_list(length=200)
    if not slide_docs:
        raise HTTPException(status_code=409, detail="No slides exist for this project yet.")

    existing_indices = [int(doc.get("index", i)) for i, doc in enumerate(slide_docs)]
    try:
        order = _validated_reorder(body.order, existing_indices)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    old_position = {old_index: new_index for new_index, old_index in enumerate(order)}
    if all(old_position.get(idx) == pos for pos, idx in enumerate(existing_indices)):
        return {
            "ok": True,
            "order": order,
            "slides": [_slide_doc_to_dto(doc) for doc in slide_docs],
            "noop": True,
        }

    compiled_slides = list(proj.get("compiled_slides") or [])
    if compiled_slides:
        try:
            next_compiled_slides = _reindex_compiled_slides(compiled_slides, order)
        except ValueError as exc:
            raise HTTPException(status_code=409, detail=str(exc)) from exc
    else:
        next_compiled_slides = []

    now = datetime.now(timezone.utc)
    by_index = {int(doc.get("index", i)): doc for i, doc in enumerate(slide_docs)}
    updated_docs: list[dict[str, Any]] = []
    for new_index, old_index in enumerate(order):
        doc = by_index[old_index]
        await db.slides.update_one(
            {"_id": doc["_id"]},
            {"$set": {"index": new_index, "updated_at": now}},
        )
        updated_docs.append({**doc, "index": new_index, "updated_at": now})

    set_doc: dict[str, Any] = {
        "updated_at": now,
        "slide_count": len(updated_docs),
    }
    if compiled_slides:
        set_doc["compiled_slides"] = next_compiled_slides
    next_skeleton = _reindex_skeleton(proj.get("v4_skeleton"), order)
    if next_skeleton is not proj.get("v4_skeleton"):
        set_doc["v4_skeleton"] = next_skeleton
    intent_summary = list(proj.get("intent_summary") or [])
    if len(intent_summary) == len(order) and all(0 <= old_index < len(intent_summary) for old_index in order):
        set_doc["intent_summary"] = [intent_summary[old_index] for old_index in order]

    await db.presentations.update_one({"_id": project_id}, {"$set": set_doc})

    try:
        from app.services.v4.content_pipeline import make_redis_progress_emitter
        emit = make_redis_progress_emitter(project_id)
        await emit("slides_reordered", {
            "order": order,
            "slide_count": len(updated_docs),
            "compiled": bool(compiled_slides),
        })
    except Exception as e:  # noqa: BLE001
        logger.warning("v4_reorder_emit_failed", project_id=project_id, error=str(e))

    logger.info("v4_editor.reorder_slides", project_id=project_id, order=order)
    return {
        "ok": True,
        "order": order,
        "slides": [_slide_doc_to_dto(doc) for doc in updated_docs],
        "noop": False,
    }


class _SlidePatch(BaseModel):
    expected_slide_version: Optional[int] = Field(default=None, ge=1)
    headline: Optional[str] = None
    subheadline: Optional[str] = None
    bullets: Optional[list[str]] = None
    body: Optional[str] = None
    speaker_notes: Optional[str] = None
    layout: Optional[str] = None
    image_prompt: Optional[str] = None
    image_url: Optional[str] = None
    image_source: Optional[str] = None
    image_position: Optional[str] = None
    image_intent: Optional[str] = None
    image_fit: Optional[str] = None
    background_color: Optional[str] = None
    background_gradient: Optional[str] = None
    icons: Optional[list[str]] = None
    links: Optional[list[dict[str, Any]]] = None
    stat_blocks: Optional[list[dict[str, Any]]] = None
    quote: Optional[dict[str, Any]] = None
    chart: Optional[dict[str, Any]] = None
    table: Optional[dict[str, Any]] = None
    timeline: Optional[dict[str, Any]] = None
    comparison: Optional[dict[str, Any]] = None
    diagram: Optional[dict[str, Any]] = None
    team_members: Optional[list[dict[str, Any]]] = None
    requires_user_input: Optional[bool] = None
    user_input_kind: Optional[str] = None
    user_input_reason: Optional[str] = None
    company_icon_url: Optional[str] = None
    company_icon_hidden: Optional[bool] = None
    company_icon_position: Optional[str] = None
    company_icon_opacity: Optional[float] = Field(default=None, ge=0, le=1)
    # Frontend-friendly aliases (mapped to canonical names below).
    title: Optional[str] = None
    notes: Optional[str] = None


class _SlideBatchItem(BaseModel):
    slide_no: int = Field(..., ge=0, le=300)
    operation_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    patch: _SlidePatch


class _SlideBatchBody(BaseModel):
    items: list[_SlideBatchItem] = Field(..., min_length=1, max_length=50)


class _SlideImageGenerateBody(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=1200)
    image_position: Optional[str] = Field(default="inline", max_length=32)
    image_fit: Optional[str] = Field(default="cover", max_length=32)
    expected_slide_version: Optional[int] = Field(default=None, ge=1)


# Editor-side layout vocabulary. MUST stay aligned with
# `skeleton_planner._CANONICAL_LAYOUTS` so any layout the V4 generator
# legitimately emits can also be set via PATCH. We additionally accept
# a few legacy aliases (`title`, `bullets`, `chart`, `stat-grid`,
# `three-column`, `image-left`, `image-right`, `team`) that older
# frontends still send.
_ALLOWED_LAYOUTS = {
    # Canonical V4 layouts (skeleton_planner._CANONICAL_LAYOUTS)
    "title-only", "two-column", "stat-hero", "grid-3", "chart-focus",
    "image-full", "quote", "comparison", "timeline", "table",
    "diagram", "process", "bullet-points", "auto",
    # Legacy aliases kept for backward compatibility with older
    # frontend callers and editor UIs.
    "title", "three-column", "bullets", "stat-grid", "chart",
    "image-left", "image-right", "team",
}


def _slide_version_conflict_detail(
    *,
    project_id: str,
    slide_no: int,
    expected_slide_version: int | None,
    current_slide: dict[str, Any] | None,
) -> dict[str, Any]:
    current_version = None
    current_slide_id = None
    current_slide_dto = None
    if current_slide:
        current_version = int(current_slide.get("version", 1))
        current_slide_id = str(current_slide.get("_id"))
        current_slide_dto = _slide_doc_to_dto(current_slide)
    return {
        "code": "stale_slide_version",
        "message": "Slide changed since this edit started. Reload the latest slide before saving again.",
        "project_id": project_id,
        "slide_index": slide_no,
        "slide_id": current_slide_id,
        "expected_slide_version": expected_slide_version,
        "current_slide_version": current_version,
        "current_slide": current_slide_dto,
    }


def _artifact_version_conflict_detail(
    *,
    project_id: str,
    slide_no: int,
    expected_artifact_version: int | None,
    current_slide: dict[str, Any] | None,
) -> dict[str, Any]:
    current_version = None
    current_slide_id = None
    if isinstance(current_slide, dict):
        value = current_slide.get("artifact_version")
        current_version = value if isinstance(value, int) else None
        current_slide_id = current_slide.get("slide_id")
    return {
        "code": "stale_artifact_version",
        "message": "Preview changed since this edit started. Reload the latest slide before saving again.",
        "project_id": project_id,
        "slide_index": slide_no,
        "current_slide_id": current_slide_id,
        "expected_artifact_version": expected_artifact_version,
        "current_artifact_version": current_version,
        "current_slide": current_slide if isinstance(current_slide, dict) else None,
    }


async def _snapshot_slide(db: AsyncIOMotorDatabase, slide: dict, change_type: str) -> None:
    try:
        await db.slide_versions.insert_one({
            "_id": str(ObjectId()),
            "slide_id": str(slide["_id"]),
            "project_id": slide["project_id"],
            "index": slide.get("index"),
            "version": int(slide.get("version", 1)),
            "snapshot": {
                k: slide.get(k)
                for k in (
                    "headline", "subheadline", "bullets", "body", "stat_blocks",
                    "quote", "chart", "table", "timeline", "comparison", "diagram",
                    "image_prompt", "image_url", "image_source", "image_position",
                    "image_intent", "image_fit", "speaker_notes", "citations", "layout",
                    "background_color", "background_gradient", "icons", "links",
                    "team_members", "requires_user_input", "user_input_kind",
                    "user_input_reason", "company_icon_url", "company_icon_hidden",
                    "company_icon_position", "company_icon_opacity", "rationale", "purpose",
                )
            },
            "change_type": change_type,
            "created_at": datetime.now(timezone.utc),
        })
    except Exception as e:  # noqa: BLE001 — never let snapshotting kill the write
        logger.warning("v4_editor.snapshot_failed", error=str(e))


async def _apply_slide_batch(
    *,
    db: AsyncIOMotorDatabase,
    project_id: str,
    body: _SlideBatchBody,
    user: dict | None,
) -> dict[str, Any]:
    """Apply autosave batch items independently."""
    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    results: list[dict[str, Any]] = []
    for item in body.items:
        operation_id = _validate_client_operation_id(item.operation_id, field="operation_id")
        if operation_id:
            existing = await _ledger_collection(db).find_one({"_id": operation_id}, {"_id": 1, "slide": 1})
            if existing:
                results.append({
                    "slide_no": item.slide_no,
                    "operation_id": operation_id,
                    "ok": True,
                    "status": 200,
                    "noop": True,
                    "slide": existing.get("slide"),
                })
                continue
        try:
            applied = await patch_slide(project_id, item.slide_no, item.patch, user, db)
            slide = applied.get("slide")
            if operation_id:
                try:
                    await _ledger_collection(db).insert_one({
                        "_id": operation_id,
                        "operation_id": operation_id,
                        "project_id": project_id,
                        "slide_index": item.slide_no,
                        "trigger": "slide_patch_batch",
                        "slide": slide,
                        "created_at": datetime.now(timezone.utc),
                    })
                except Exception as exc:  # noqa: BLE001
                    logger.warning(
                        "v4_batch_operation_ledger_insert_failed",
                        project_id=project_id,
                        operation_id=operation_id,
                        error=str(exc),
                    )
            results.append({
                "slide_no": item.slide_no,
                "operation_id": operation_id,
                "ok": True,
                "status": 200,
                "slide": slide,
            })
        except HTTPException as exc:
            result: dict[str, Any] = {
                "slide_no": item.slide_no,
                "operation_id": operation_id,
                "ok": False,
                "status": exc.status_code,
                "error": exc.detail if isinstance(exc.detail, str) else None,
            }
            if exc.status_code == 409 and isinstance(exc.detail, dict):
                result["conflict"] = exc.detail
            elif not isinstance(exc.detail, str):
                result["detail"] = exc.detail
            results.append(result)
        except Exception as exc:  # noqa: BLE001
            logger.exception(
                "v4_batch_slide_patch_failed",
                project_id=project_id,
                slide_no=item.slide_no,
                error=str(exc),
            )
            results.append({
                "slide_no": item.slide_no,
                "operation_id": operation_id,
                "ok": False,
                "status": 500,
                "error": "slide patch failed",
            })
    return {
        "ok": all(bool(item.get("ok")) for item in results),
        "results": results,
    }


@router.patch("/projects/{project_id}/slides/batch")
async def patch_slides_batch(
    project_id: str,
    body: _SlideBatchBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    return await _apply_slide_batch(db=db, project_id=project_id, body=body, user=user)


@router.post("/projects/{project_id}/slides/batch")
async def post_slides_batch(
    project_id: str,
    body: _SlideBatchBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    return await _apply_slide_batch(db=db, project_id=project_id, body=body, user=user)


@router.patch("/projects/{project_id}/slides/{slide_no}")
async def patch_slide(
    project_id: str,
    slide_no: int,
    body: _SlidePatch,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={
            "user_id": 1,
            "mode": 1,
            "compiled_slides": 1,
            "title": 1,
            "company_icon_url": 1,
        },
    )

    slide = await db.slides.find_one({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
        "index": slide_no,
    })
    if not slide:
        raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")

    expected_slide_version = body.expected_slide_version
    current_slide_version = int(slide.get("version", 1))
    # NOTE: `expected_slide_version` is an optimistic-concurrency HINT, not a hard
    # gate. A deck is single-owner and is edited by one session that runs both a
    # debounced autosave and explicit Save/visual-repair writes concurrently —
    # those benignly bump `version` between the editor's read and its next write.
    # Hard-rejecting a stale hint here produced the `stale_slide_version` 409 that
    # blocked saving/editing. Instead we reconcile below with a bounded
    # last-write-wins retry against the latest version, so the owner's own edits
    # always land. (A genuinely impossible, sustained race still surfaces a 409
    # after the retry budget is exhausted.)
    version_hint_stale = (
        expected_slide_version is not None and expected_slide_version != current_slide_version
    )
    if version_hint_stale:
        logger.info(
            "v4_editor.slide_version_hint_stale_reconciling",
            project_id=project_id,
            slide_no=slide_no,
            expected=expected_slide_version,
            current=current_slide_version,
        )

    patch: dict[str, Any] = body.model_dump(exclude_none=True)
    patch.pop("expected_slide_version", None)
    # Frontend aliases → canonical
    if "title" in patch and "headline" not in patch:
        patch["headline"] = patch.pop("title")
    else:
        patch.pop("title", None)
    if "notes" in patch and "speaker_notes" not in patch:
        patch["speaker_notes"] = patch.pop("notes")
    else:
        patch.pop("notes", None)

    if not patch:
        raise HTTPException(status_code=400, detail="empty patch")

    # Defensive validation
    if "headline" in patch:
        patch["headline"] = str(patch["headline"]).strip()[:240]
    if "subheadline" in patch:
        patch["subheadline"] = str(patch["subheadline"]).strip()[:320]
    if "bullets" in patch:
        bs = [str(b).strip()[:280] for b in (patch["bullets"] or []) if str(b).strip()]
        patch["bullets"] = bs[:8]
    if "body" in patch:
        patch["body"] = str(patch["body"])[:4000]
    if "speaker_notes" in patch:
        patch["speaker_notes"] = str(patch["speaker_notes"])[:4000]
    if "layout" in patch and patch["layout"] not in _ALLOWED_LAYOUTS:
        raise HTTPException(
            status_code=422,
            detail=f"invalid layout; allowed={sorted(_ALLOWED_LAYOUTS)}",
        )
    if "image_url" in patch and patch["image_url"] is not None:
        patch["image_url"] = str(patch["image_url"]).strip()[:2048]
    if "image_source" in patch and patch["image_source"] is not None:
        patch["image_source"] = str(patch["image_source"]).strip()[:120]
    if "image_position" in patch and patch["image_position"] is not None:
        if patch["image_position"] not in _ALLOWED_IMAGE_POSITIONS:
            raise HTTPException(status_code=422, detail=f"image_position must be one of {sorted(_ALLOWED_IMAGE_POSITIONS)}")
    if "image_fit" in patch and patch["image_fit"] is not None:
        patch["image_fit"] = str(patch["image_fit"]).strip()[:32]
    if "image_intent" in patch and patch["image_intent"] is not None:
        patch["image_intent"] = str(patch["image_intent"]).strip()[:80]
    if "background_color" in patch and patch["background_color"] is not None:
        patch["background_color"] = str(patch["background_color"]).strip()[:64]
    if "background_gradient" in patch and patch["background_gradient"] is not None:
        patch["background_gradient"] = str(patch["background_gradient"]).strip()[:240]
    if "icons" in patch:
        patch["icons"] = [str(icon).strip()[:64] for icon in (patch["icons"] or []) if str(icon).strip()][:12]
    if "links" in patch:
        if not isinstance(patch["links"], list):
            raise HTTPException(status_code=422, detail="links must be a list")
        patch["links"] = patch["links"][:12]
    if "company_icon_position" in patch and patch["company_icon_position"] is not None:
        if patch["company_icon_position"] not in {"top-left", "top-right", "bottom-left", "bottom-right"}:
            raise HTTPException(status_code=422, detail="invalid company_icon_position")
    if "team_members" in patch:
        if not isinstance(patch["team_members"], list):
            raise HTTPException(status_code=422, detail="team_members must be a list")
        patch["team_members"] = patch["team_members"][:_MAX_TEAM_MEMBERS]
        if patch["team_members"]:
            patch["requires_user_input"] = False
            patch["user_input_kind"] = None
            patch["user_input_reason"] = None
    if patch.get("requires_user_input") is False:
        patch.setdefault("user_input_kind", None)
        patch.setdefault("user_input_reason", None)

    from app.services.v4.slide_compiler import compile_slide

    compiled_refresh: dict[str, Any] | None = None
    compiled_artifact_version: int | None = None
    compiled_slides = list(proj.get("compiled_slides") or [])
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    existing_compiled = (
        compiled_slides[target_pos]
        if target_pos >= 0 and isinstance(compiled_slides[target_pos], dict)
        else {}
    )

    # Content fields the caller is changing; version/updated_at are control
    # fields recomputed on every attempt.
    content_patch = {k: v for k, v in patch.items() if k not in {"version", "updated_at"}}

    # Bounded last-write-wins reconciliation (replaces the brittle single-shot
    # optimistic write that produced spurious `stale_slide_version` 409s). Each
    # attempt targets the *current* latest version; a benign concurrent bump from
    # the owner's own autosave / visual-repair simply makes us re-read the latest
    # slide and re-apply the field patch on top, so the owner's save always lands.
    base_slide = slide
    base_version = current_slide_version
    updated = None
    new_version = base_version + 1
    for _attempt in range(5):
        new_version = base_version + 1
        attempt_patch = dict(content_patch)
        attempt_patch["updated_at"] = datetime.now(timezone.utc)
        attempt_patch["version"] = new_version

        if target_pos >= 0:
            candidate_slide = {**base_slide, **attempt_patch}
            compiled_refresh = compile_slide(
                slide=_generated_slide_from_doc(candidate_slide),
                image_url=candidate_slide.get("image_url") or None,
                deck_title=proj.get("title") or None,
                company_icon_url=proj.get("company_icon_url") or candidate_slide.get("company_icon_url") or None,
            )
            compiled_refresh["artifact_version"] = _next_artifact_version(existing_compiled)
            if isinstance(existing_compiled, dict) and existing_compiled.get("design_system_version"):
                compiled_refresh["design_system_version"] = existing_compiled.get("design_system_version")
            compiled_artifact_version = (
                compiled_refresh.get("artifact_version")
                if isinstance(compiled_refresh.get("artifact_version"), int)
                else None
            )

        updated = await db.slides.find_one_and_update(
            {"_id": base_slide["_id"], "version": base_version},
            {"$set": attempt_patch},
            return_document=True,
        )
        if updated:
            patch = attempt_patch
            break

        # Benign race: re-read the latest slide + compiled base and re-apply.
        latest = await db.slides.find_one({"_id": base_slide["_id"]})
        if not latest:
            raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")
        base_slide = latest
        base_version = int(latest.get("version", base_version + 1))
        latest_proj = await db.presentations.find_one({"_id": project_id}, {"compiled_slides": 1})
        latest_compiled = list((latest_proj or {}).get("compiled_slides") or [])
        latest_pos = _compiled_slide_position(latest_compiled, slide_no)
        if latest_pos >= 0 and isinstance(latest_compiled[latest_pos], dict):
            existing_compiled = latest_compiled[latest_pos]
            target_pos = latest_pos

    if not updated:
        latest = await db.slides.find_one({"_id": base_slide["_id"]})
        raise HTTPException(
            status_code=409,
            detail=_slide_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_slide_version=expected_slide_version or current_slide_version,
                current_slide=latest,
            ),
        )

    await _snapshot_slide(db, slide, "patch")

    if compiled_refresh is not None and target_pos >= 0:
        await db.presentations.update_one(
            {"_id": project_id},
            {"$set": {
                f"compiled_slides.{target_pos}": compiled_refresh,
                "updated_at": datetime.now(timezone.utc),
            }},
        )

    # Bump presentation updated_at so list views re-render.
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"updated_at": datetime.now(timezone.utc)}},
    )

    logger.info(
        "v4_editor.patch_slide",
        project_id=project_id, slide_no=slide_no, fields=list(patch.keys()),
        version=new_version, artifact_version=compiled_artifact_version,
    )
    try:
        from app.services.v4.content_pipeline import make_redis_progress_emitter
        emit = make_redis_progress_emitter(project_id)
        await emit("slide_updated", {
            "slide_id": f"slide-{int(updated.get('index', slide_no)):03d}",
            "slide_index": updated.get("index", slide_no),
            "version": new_version,
            "artifact_version": compiled_artifact_version,
            "fields_changed": sorted(k for k in patch.keys() if k not in {"updated_at", "version"}),
            "trigger": "slide_patch",
        })
    except Exception as e:  # noqa: BLE001
        logger.warning("v4_slide_patch_emit_failed", project_id=project_id, error=str(e))
    return {"ok": True, "slide": _slide_doc_to_dto(updated)}


# ═══════════════════════════════════════════════════════════════════
# Phase 8 — thin-slice edit ops on compiled artifacts
# ═══════════════════════════════════════════════════════════════════
#
# The classic PATCH above mutates the GeneratedSlide-shaped doc in
# `db.slides` and requires a downstream re-compile to refresh the
# rendered artifacts. The slice endpoint below is the fast path: it
# edits a single leaf inside the already-compiled `kit_jsx.props_json`
# stored on `presentations.compiled_slides[i]`, recompiles only the
# four artifacts for that one slide, re-scores quality, bumps
# `artifact_version`, and emits a `slide_updated` WS event so the
# editor refreshes in place.
#
# No LLM call. No paid API. The user's value is preserved verbatim.


@router.post("/projects/{project_id}/slides/{slide_no}/image-upload")
async def upload_slide_image(
    project_id: str,
    slide_no: int,
    file: UploadFile = File(...),
    image_position: str = Form("inline"),
    image_fit: str = Form("cover"),
    expected_slide_version: Optional[int] = Form(default=None),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    if image_position not in _ALLOWED_IMAGE_POSITIONS:
        raise HTTPException(status_code=422, detail=f"image_position must be one of {sorted(_ALLOWED_IMAGE_POSITIONS)}")
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename required")
    ext = Path(file.filename).suffix.lower()
    if ext not in _SLIDE_MEDIA_ALLOWED_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"unsupported slide image type {ext}; allowed={sorted(_SLIDE_MEDIA_ALLOWED_EXT)}",
        )
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="empty file")
    if len(raw) > _SLIDE_MEDIA_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"slide image exceeds {_SLIDE_MEDIA_MAX_BYTES // (1024 * 1024)}MB limit",
        )

    _SLIDE_MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()[:16]
    filename = f"{project_id}-slide-{slide_no:03d}-{digest}{ext}"
    out_path = _SLIDE_MEDIA_DIR / filename
    out_path.write_bytes(raw)
    image_url = f"/uploads/slide_media/{filename}"

    applied = await patch_slide(
        project_id,
        slide_no,
        _SlidePatch(
            expected_slide_version=expected_slide_version,
            image_url=image_url,
            image_source="upload",
            image_position=image_position,
            image_fit=image_fit,
            image_intent="user_upload",
        ),
        user,
        db,
    )
    return {
        "ok": True,
        "image_url": image_url,
        "bytes": len(raw),
        "slide": applied["slide"],
    }


@router.post("/projects/{project_id}/slides/{slide_no}/image-generate")
async def generate_slide_image_asset(
    project_id: str,
    slide_no: int,
    body: _SlideImageGenerateBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    user_id = user["user_id"] if user else "dev-test-user"
    try:
        from app.services.image_service import ImageService

        image_url = await ImageService().generate_slide_image(
            content={"title": body.prompt, "body": body.prompt},
            layout="image-full",
            theme={},
            presentation_id=project_id,
            slide_index=slide_no,
            user_id=user_id,
        )
    except Exception as exc:  # noqa: BLE001
        logger.warning("v4_slide_image_generate_failed", project_id=project_id, slide_no=slide_no, error=str(exc))
        image_url = None

    if not image_url:
        raise HTTPException(
            status_code=503,
            detail="image generation provider is unavailable; upload an image or retry later",
        )

    applied = await patch_slide(
        project_id,
        slide_no,
        _SlidePatch(
            expected_slide_version=body.expected_slide_version,
            image_prompt=body.prompt,
            image_url=image_url,
            image_source="generated",
            image_position=body.image_position or "inline",
            image_fit=body.image_fit or "cover",
            image_intent="ai_generated",
        ),
        user,
        db,
    )
    return {
        "ok": True,
        "image_url": image_url,
        "slide": applied["slide"],
    }


class _SliceOp(BaseModel):
    model_config = ConfigDict(populate_by_name=True)

    path: str = Field(..., min_length=1, max_length=200)
    value: Any = None
    op: Optional[str] = Field(default="replace", max_length=32)
    from_path: Optional[str] = Field(default=None, alias="from", max_length=200)


class _SlicePatch(BaseModel):
    expected_artifact_version: Optional[int] = Field(default=None, ge=1)
    operation_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    client_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    ops: list[_SliceOp] = Field(..., min_length=1, max_length=25)


class _ElementRegenerateBody(BaseModel):
    expected_artifact_version: Optional[int] = Field(default=None, ge=1)
    operation_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    client_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    path: str = Field(..., min_length=1, max_length=200)
    kind: Optional[str] = Field(default=None, max_length=40)
    instruction: Optional[str] = Field(default=None, max_length=600)


class _CompiledHistoryMoveBody(BaseModel):
    expected_artifact_version: Optional[int] = Field(default=None, ge=1)
    operation_id: Optional[str] = Field(default=None, min_length=1, max_length=120)
    client_id: Optional[str] = Field(default=None, min_length=1, max_length=120)


class _DisplayRepairBody(BaseModel):
    issue_code: Optional[str] = Field(default=None, max_length=80)
    source: Optional[str] = Field(default="preview", max_length=80)
    layout_params: dict[str, Any] = Field(default_factory=dict)
    content_payload: dict[str, Any] = Field(default_factory=dict)


class _VisualPixelQaBody(BaseModel):
    frontend_origin: Optional[str] = Field(default=None, max_length=300)
    auth_token: Optional[str] = Field(default=None, max_length=2000)
    auto_repair: bool = False
    per_slide_timeout_s: float = Field(default=8.0, ge=1.0, le=45.0)
    repair_iterations: int = Field(default=1, ge=0, le=3)
    rerun_after_repair: bool = True


def _compiled_slide_position(compiled_slides: list[Any], slide_no: int) -> int:
    for i, cs in enumerate(compiled_slides):
        if not isinstance(cs, dict):
            continue
        idx = cs.get("slide_index")
        if isinstance(idx, int) and idx == slide_no:
            return i
    if 0 <= slide_no < len(compiled_slides):
        return slide_no
    return -1


def _operation_user_id(user: dict | None) -> str:
    if not user:
        return "dev-test-user"
    value = user.get("user_id") or user.get("sub") or user.get("id")
    return str(value or "anonymous")[:160]


def _validate_client_operation_id(value: str | None, *, field: str) -> str | None:
    if value is None:
        return None
    trimmed = value.strip()
    if not _CLIENT_OPERATION_ID_RE.match(trimmed):
        raise HTTPException(
            status_code=422,
            detail={
                "code": "invalid_operation_id",
                "field": field,
                "message": f"{field} must start with an alphanumeric character and contain only letters, numbers, '.', ':', '_' or '-'.",
            },
        )
    return trimmed


def _new_operation_id(prefix: str, supplied: str | None = None) -> str:
    checked = _validate_client_operation_id(supplied, field="operation_id")
    return checked or f"{prefix}:{ObjectId()}"


def _ledger_collection(db: AsyncIOMotorDatabase):
    return db[_OPERATION_LEDGER_COLLECTION]


async def _ensure_operation_id_available(db: AsyncIOMotorDatabase, operation_id: str) -> None:
    existing = await _ledger_collection(db).find_one({"_id": operation_id}, {"_id": 1})
    if existing:
        raise HTTPException(
            status_code=409,
            detail={
                "code": "duplicate_operation_id",
                "operation_id": operation_id,
                "message": "This edit operation was already recorded. Reload history before retrying.",
            },
        )


def _compiled_snapshot_hash(slide: dict[str, Any]) -> str:
    raw = json.dumps(slide, sort_keys=True, default=str, separators=(",", ":")).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _summarize_operation(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "operation_id": doc.get("_id") or doc.get("operation_id"),
        "trigger": doc.get("trigger"),
        "project_id": doc.get("project_id"),
        "slide_id": doc.get("slide_id"),
        "slide_index": doc.get("slide_index"),
        "client_id": doc.get("client_id"),
        "user_id": doc.get("user_id"),
        "fields_changed": list(doc.get("fields_changed") or []),
        "before_artifact_version": doc.get("before_artifact_version"),
        "after_artifact_version": doc.get("after_artifact_version"),
        "before_hash": doc.get("before_hash"),
        "after_hash": doc.get("after_hash"),
        "undo_of": doc.get("undo_of"),
        "redo_of": doc.get("redo_of"),
        "undone_at": doc.get("undone_at"),
        "redone_at": doc.get("redone_at"),
        "invalidated_at": doc.get("invalidated_at"),
        "created_at": doc.get("created_at"),
    }


async def _insert_operation_ledger_entry(
    db: AsyncIOMotorDatabase,
    *,
    operation_id: str,
    project_id: str,
    slide_id: str | None,
    slide_index: int | None,
    before_slide: dict[str, Any],
    after_slide: dict[str, Any],
    trigger: str,
    user_id: str,
    client_id: str,
    fields_changed: list[str],
    ops: list[dict[str, Any]] | None = None,
    undo_of: str | None = None,
    redo_of: str | None = None,
) -> dict[str, Any]:
    before_version = before_slide.get("artifact_version") if isinstance(before_slide, dict) else None
    after_version = after_slide.get("artifact_version") if isinstance(after_slide, dict) else None
    doc = {
        "_id": operation_id,
        "operation_id": operation_id,
        "project_id": project_id,
        "slide_id": slide_id,
        "slide_index": slide_index,
        "trigger": trigger,
        "user_id": user_id,
        "client_id": client_id,
        "fields_changed": fields_changed,
        "ops": ops or [],
        "before_artifact_version": before_version,
        "after_artifact_version": after_version,
        "before_hash": _compiled_snapshot_hash(before_slide),
        "after_hash": _compiled_snapshot_hash(after_slide),
        "before_compiled_slide": copy.deepcopy(before_slide),
        "after_compiled_slide": copy.deepcopy(after_slide),
        "undo_of": undo_of,
        "redo_of": redo_of,
        "created_at": datetime.now(timezone.utc),
    }
    await _ledger_collection(db).insert_one(doc)
    return doc


async def _invalidate_redo_stack(
    db: AsyncIOMotorDatabase,
    *,
    project_id: str,
    slide_id: str | None,
    slide_index: int | None,
    operation_id: str,
) -> None:
    query: dict[str, Any] = {
        "project_id": project_id,
        "trigger": "undo",
        "redone_at": {"$exists": False},
        "invalidated_at": {"$exists": False},
    }
    if slide_id:
        query["slide_id"] = slide_id
    elif slide_index is not None:
        query["slide_index"] = slide_index
    await _ledger_collection(db).update_many(
        query,
        {"$set": {
            "invalidated_at": datetime.now(timezone.utc),
            "invalidated_by": operation_id,
        }},
    )


async def _find_last_undoable_operation(
    db: AsyncIOMotorDatabase,
    *,
    project_id: str,
    slide_id: str | None,
    slide_index: int | None,
) -> dict[str, Any] | None:
    query: dict[str, Any] = {
        "project_id": project_id,
        "trigger": {"$in": ["slice_edit", "element_regenerate", "redo"]},
        "undone_at": {"$exists": False},
    }
    if slide_id:
        query["slide_id"] = slide_id
    elif slide_index is not None:
        query["slide_index"] = slide_index
    docs = await _ledger_collection(db).find(query).sort("created_at", -1).limit(1).to_list(length=1)
    return docs[0] if docs else None


async def _find_last_redoable_operation(
    db: AsyncIOMotorDatabase,
    *,
    project_id: str,
    slide_id: str | None,
    slide_index: int | None,
) -> dict[str, Any] | None:
    query: dict[str, Any] = {
        "project_id": project_id,
        "trigger": "undo",
        "redone_at": {"$exists": False},
        "invalidated_at": {"$exists": False},
    }
    if slide_id:
        query["slide_id"] = slide_id
    elif slide_index is not None:
        query["slide_index"] = slide_index
    docs = await _ledger_collection(db).find(query).sort("created_at", -1).limit(1).to_list(length=1)
    return docs[0] if docs else None


async def _compiled_history_flags(
    db: AsyncIOMotorDatabase,
    *,
    project_id: str,
    slide_id: str | None,
    slide_index: int | None,
) -> dict[str, bool]:
    undoable = await _find_last_undoable_operation(
        db,
        project_id=project_id,
        slide_id=slide_id,
        slide_index=slide_index,
    )
    redoable = await _find_last_redoable_operation(
        db,
        project_id=project_id,
        slide_id=slide_id,
        slide_index=slide_index,
    )
    return {"can_undo": undoable is not None, "can_redo": redoable is not None}


def _history_position_conflict_detail(
    *,
    project_id: str,
    slide_no: int,
    expected_artifact_version: int | None,
    required_artifact_version: int | None,
    current_slide: dict[str, Any] | None,
    action: str,
) -> dict[str, Any]:
    detail = _artifact_version_conflict_detail(
        project_id=project_id,
        slide_no=slide_no,
        expected_artifact_version=expected_artifact_version,
        current_slide=current_slide,
    )
    detail["code"] = "stale_history_position"
    detail["message"] = f"Cannot {action}; the slide has changed since that history entry was created."
    detail["required_artifact_version"] = required_artifact_version
    return detail


async def _emit_compiled_history_update(
    project_id: str,
    *,
    slide: dict[str, Any],
    fields_changed: list[str],
    trigger: str,
) -> None:
    try:
        from app.services.v4.content_pipeline import make_redis_progress_emitter
        emit = make_redis_progress_emitter(project_id)
        await emit("slide_updated", {
            "slide_id": slide.get("slide_id"),
            "slide_index": slide.get("slide_index"),
            "artifact_version": slide.get("artifact_version"),
            "fields_changed": fields_changed,
            "quality_score": slide.get("quality_score"),
            "trigger": trigger,
        })
    except Exception as e:  # noqa: BLE001
        logger.warning("v4_compiled_history_emit_failed", project_id=project_id, error=str(e))


async def _repair_attempt_allowed(
    db: AsyncIOMotorDatabase,
    key: str,
    *,
    max_attempts: int = 1,
    window_s: float = 300.0,
    project_id: str | None = None,
    slide_no: int | None = None,
    issue_code: str | None = None,
    repair_type: str | None = None,
) -> bool:
    try:
        collection = db[settings.QUALITY_METRICS_COLLECTION]
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=window_s)
        count = await collection.count_documents({
            "event": "display_repair_attempt",
            "tags.circuit_key": key,
            "created_at": {"$gte": cutoff},
        })
        if count >= max_attempts:
            return False
        await collection.insert_one({
            "event": "display_repair_attempt",
            "project_id": project_id,
            "gate": "display_runtime",
            "severity": "info",
            "metric_value": float(count + 1),
            "tags": {
                "circuit_key": key,
                "slide_index": slide_no,
                "issue_code": issue_code or "manual",
                "repair_type": repair_type or "unknown",
            },
            "payload": {},
            "created_at": datetime.now(timezone.utc),
        })
        return True
    except Exception as exc:  # noqa: BLE001
        logger.warning("v4_display_repair_attempt_metric_failed", key=key, error=str(exc))

    now = time.monotonic()
    entries = [t for t in _DISPLAY_REPAIR_ATTEMPTS.get(key, []) if now - t <= window_s]
    if len(entries) >= max_attempts:
        _DISPLAY_REPAIR_ATTEMPTS[key] = entries
        return False
    entries.append(now)
    _DISPLAY_REPAIR_ATTEMPTS[key] = entries
    return True


def _generated_slide_from_doc(doc: dict[str, Any]) -> GeneratedSlide:
    return GeneratedSlide(
        index=int(doc.get("index", 0)),
        intent=str(doc.get("intent", "")),
        layout=str(doc.get("layout", "")),
        headline=str(doc.get("headline", "")),
        subheadline=doc.get("subheadline") or None,
        bullets=list(doc.get("bullets") or []),
        body=doc.get("body") or None,
        stat_blocks=list(doc.get("stat_blocks") or []),
        quote=doc.get("quote") or None,
        chart=doc.get("chart") or None,
        table=doc.get("table") or None,
        timeline=doc.get("timeline") or None,
        comparison=doc.get("comparison") or None,
        diagram=doc.get("diagram") or None,
        image_prompt=doc.get("image_prompt") or None,
        image_url=doc.get("image_url") or None,
        image_source=doc.get("image_source") or None,
        image_position=doc.get("image_position") or None,
        image_intent=doc.get("image_intent") or None,
        speaker_notes=doc.get("speaker_notes") or None,
        citations=list(doc.get("citations") or []),
        raw=dict(doc.get("raw") or {}),
        render_decision=doc.get("render_decision") or None,
        team_members=list(doc.get("team_members") or []),
        requires_user_input=bool(doc.get("requires_user_input", False)),
        user_input_kind=doc.get("user_input_kind") or None,
        user_input_reason=doc.get("user_input_reason") or None,
        company_icon_url=doc.get("company_icon_url") or None,
        rationale=str(doc.get("rationale") or ""),
        purpose=str(doc.get("purpose") or ""),
        layout_params=dict(doc.get("layout_params") or {}),
        background_color=doc.get("background_color") or None,
        background_gradient=doc.get("background_gradient") or None,
        icons=list(doc.get("icons") or []),
        artifacts=dict(doc.get("artifacts") or {}),
        slide_spec=dict(doc.get("slide_spec") or {}),
        layout_ast=dict(doc.get("layout_ast") or {}),
        presentation_ast=dict(doc.get("presentation_ast") or {}),
        constraint_layout=dict(doc.get("constraint_layout") or {}),
        qa_contract=dict(doc.get("qa_contract") or {}),
        repair_actions=list(doc.get("repair_actions") or []),
    )


async def _emit_display_repair(
    project_id: str,
    stage: str,
    payload: dict[str, Any],
) -> None:
    try:
        from app.services.v4.content_pipeline import make_redis_progress_emitter
        emit = make_redis_progress_emitter(project_id)
        await emit(stage, payload)
    except Exception as e:  # noqa: BLE001
        logger.warning("v4_display_repair_emit_failed", project_id=project_id, stage=stage, error=str(e))


async def _persist_recompiled_slide(
    *,
    db: AsyncIOMotorDatabase,
    project_id: str,
    compiled_slides: list[Any],
    target_pos: int,
    compiled: dict[str, Any],
) -> None:
    array_key = f"compiled_slides.{target_pos}"
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {array_key: compiled, "updated_at": datetime.now(timezone.utc)}},
    )
    if 0 <= target_pos < len(compiled_slides):
        compiled_slides[target_pos] = compiled


def _next_artifact_version(existing: dict[str, Any] | None) -> int:
    current = existing.get("artifact_version") if isinstance(existing, dict) else None
    if not isinstance(current, int) or current < 1:
        current = 1
    return current + 1


def _deep_merge_dicts(*items: dict[str, Any] | None) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for item in items:
        if not isinstance(item, dict):
            continue
        for key, value in item.items():
            if isinstance(value, dict) and isinstance(merged.get(key), dict):
                merged[key] = _deep_merge_dicts(merged[key], value)
            elif isinstance(value, dict):
                merged[key] = copy.deepcopy(value)
            else:
                merged[key] = value
    return merged


def _pixel_repair_layout_patch(issue_code: str) -> dict[str, Any]:
    if issue_code == "director_background_edge_clipping_risk":
        return {
            "headline_max_width_pct": 58,
            "overlay_opacity": 0.18,
            "density_level": "balanced",
            "constraint_layout": {
                "safe_area": {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.80},
            },
            "background_style": "editorial-clean",
            "background_pattern": "gradient-mesh",
            "gradient_angle": 118,
            "background_layers": [
                {"type": "solid", "color": "#06111F", "opacity": 1},
                {"type": "radial-mesh", "color": "#38BDF8", "x": 0.18, "y": 0.22, "opacity": 0.18},
                {"type": "edge-vignette", "color": "#030712", "opacity": 0.38},
            ],
            "background_layer_repair": "safe_area_pullback",
            "repair_hint": "increase_safe_area_padding",
        }
    if issue_code == "possible_content_cropped_at_edge":
        return {
            "headline_max_width_pct": 58,
            "overlay_opacity": 0.16,
            "density_level": "balanced",
            "constraint_layout": {
                "safe_area": {"x": 0.08, "y": 0.10, "w": 0.84, "h": 0.80},
            },
            "background_layer_repair": "safe_area_pullback",
            "repair_hint": "increase_safe_area_padding",
        }
    if issue_code == "possible_right_edge_artifact":
        return {
            "headline_max_width_pct": 60,
            "overlay_opacity": 0.14,
            "constraint_layout": {
                "safe_area": {"x": 0.07, "y": 0.09, "w": 0.82, "h": 0.82},
            },
            "repair_hint": "pull_content_from_right_edge",
        }
    if issue_code in {
        "possible_low_text_contrast",
        "too_dark_low_detail",
        "too_light_low_detail",
        "director_background_contrast_risk",
        "director_background_low_detail",
    }:
        patch = {
            "image_treatment": "gradient-scrim",
            "background_image_opacity": 0.58 if issue_code != "too_light_low_detail" else 0.68,
            "overlay_opacity": 0.24 if issue_code.startswith("director_background") else 0.20,
            "text_scrim": True,
            "contrast_repair": "add_backdrop_scrim",
            "background_layer_repair": "increase_text_background_separation",
            "repair_hint": "increase_text_background_separation",
        }
        if issue_code.startswith("director_background"):
            patch.update({
                "background_style": "editorial-clean",
                "background_pattern": "gradient-mesh",
                "background_layers": [
                    {"type": "solid", "color": "#050B14", "opacity": 1},
                    {"type": "radial-mesh", "color": "#38BDF8", "x": 0.18, "y": 0.22, "opacity": 0.18},
                    {"type": "radial-mesh", "color": "#7C3AED", "x": 0.82, "y": 0.78, "opacity": 0.12},
                    {"type": "edge-vignette", "color": "#030712", "opacity": 0.34},
                ],
            })
        return patch
    if issue_code == "missing_generated_background_image":
        return {
            "needs_image": True,
            "image_policy": "background_only",
            "image_role": "atmospheric_support",
            "image_fit": "cover",
            "image_position": "background",
            "repair_hint": "rerun_image_generation_for_background",
        }
    if issue_code == "repeated_director_background":
        return {
            "background_layer_repair": "rotate_repeated_director_background",
            "repair_hint": "rotate_director_background",
        }
    if issue_code in {"near_blank_render", "capture_size_mismatch", "low_capture_resolution"}:
        return {
            "background_image_opacity": 0.72,
            "overlay_opacity": 0.12,
            "headline_max_width_pct": 64,
            "density_level": "balanced",
            "repair_hint": "rebuild_render_artifact_at_full_hd",
        }
    return {}


def _merge_display_repair_layout_params(
    *,
    issue_code: str,
    existing_props: dict[str, Any],
    body: _DisplayRepairBody | None,
) -> tuple[dict[str, Any], list[str]]:
    existing_layout_params = (
        existing_props.get("layoutParams")
        if isinstance(existing_props.get("layoutParams"), dict)
        else {}
    )
    supplied_layout_params = body.layout_params if body and isinstance(body.layout_params, dict) else {}
    patch = _pixel_repair_layout_patch(issue_code)
    merged = _deep_merge_dicts(existing_layout_params, supplied_layout_params, patch)
    fixes: list[str] = []
    if supplied_layout_params:
        fixes.append("accepted_pixel_qa_layout_params")
    if patch:
        fixes.append(str(patch.get("repair_hint") or "applied_display_repair_patch"))
    return merged, fixes


@router.patch("/projects/{project_id}/slides/{slide_no}/slice")
async def patch_slide_slice(
    project_id: str,
    slide_no: int,
    body: _SlicePatch,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1,
            "compiled_slides": 1,
            "design_tokens": 1,
        },
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    if not compiled_slides:
        raise HTTPException(status_code=409, detail="deck has not been compiled yet")

    # Resolve the slide by either `slide_index` or `index`. We accept
    # numeric `slide_no` as the public API; underlying compiled_slides
    # index by `slide_index`.
    target_pos = -1
    for i, cs in enumerate(compiled_slides):
        if not isinstance(cs, dict):
            continue
        idx = cs.get("slide_index")
        if isinstance(idx, int) and idx == slide_no:
            target_pos = i
            break
    if target_pos == -1 and 0 <= slide_no < len(compiled_slides):
        target_pos = slide_no
    if target_pos == -1:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")

    target_slide = compiled_slides[target_pos]
    current_artifact_version = target_slide.get("artifact_version") if isinstance(target_slide, dict) else None
    if not isinstance(current_artifact_version, int) or current_artifact_version < 1:
        current_artifact_version = 1
    before_slide = copy.deepcopy(target_slide) if isinstance(target_slide, dict) else {}
    expected_artifact_version = body.expected_artifact_version
    if expected_artifact_version is not None and expected_artifact_version != current_artifact_version:
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=expected_artifact_version,
                current_slide=target_slide if isinstance(target_slide, dict) else None,
            ),
        )
    operation_id = _new_operation_id("slice", body.operation_id)
    await _ensure_operation_id_available(db, operation_id)
    client_id = _validate_client_operation_id(body.client_id, field="client_id") or "server"
    ops_dicts = [op.model_dump(exclude_none=False) for op in body.ops]
    design_tokens = proj.get("design_tokens") or {}

    # Local import — keeps the router cheap to import in tests that
    # don't hit this endpoint.
    from app.services.v4.slice_editor import apply_slice_ops, SliceEditError

    try:
        result = apply_slice_ops(
            slide=target_slide,
            ops=ops_dicts,
            design_tokens=design_tokens,
        )
    except SliceEditError as e:
        raise HTTPException(
            status_code=422,
            detail={"code": e.code, "path": e.path, "message": str(e)},
        )

    # Persist the mutated slide back into the array. We use a
    # positional `$set` on the exact array index so concurrent edits
    # to other slides don't get clobbered. The artifact_version predicate
    # is the race-after-check guard recommended by MongoDB's atomic update
    # docs: if another editor changed this same compiled artifact after we
    # read it, this write no longer matches and becomes a 409.
    array_key = f"compiled_slides.{target_pos}"
    update_result = await db.presentations.update_one(
        {
            "_id": project_id,
            f"compiled_slides.{target_pos}.slide_id": target_slide.get("slide_id"),
            f"compiled_slides.{target_pos}.artifact_version": current_artifact_version,
        },
        {"$set": {
            array_key: target_slide,
            "updated_at": datetime.now(timezone.utc),
        }},
    )
    if getattr(update_result, "matched_count", 1) == 0:
        latest_proj = await db.presentations.find_one(
            {"_id": project_id},
            {"compiled_slides": 1},
        )
        latest_slides = list((latest_proj or {}).get("compiled_slides") or [])
        latest_pos = _compiled_slide_position(latest_slides, slide_no)
        latest_slide = latest_slides[latest_pos] if latest_pos >= 0 else None
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=expected_artifact_version or current_artifact_version,
                current_slide=latest_slide if isinstance(latest_slide, dict) else None,
            ),
        )

    if not result.get("noop"):
        await _invalidate_redo_stack(
            db,
            project_id=project_id,
            slide_id=target_slide.get("slide_id"),
            slide_index=target_slide.get("slide_index"),
            operation_id=operation_id,
        )
        await _insert_operation_ledger_entry(
            db,
            operation_id=operation_id,
            project_id=project_id,
            slide_id=target_slide.get("slide_id"),
            slide_index=target_slide.get("slide_index"),
            before_slide=before_slide,
            after_slide=copy.deepcopy(target_slide),
            trigger="slice_edit",
            user_id=_operation_user_id(user),
            client_id=client_id,
            fields_changed=list(result.get("fields_changed") or []),
            ops=ops_dicts,
        )

    # Emit `slide_updated` over the existing v4 progress channel so
    # any open editor sandbox refreshes in place.
    if not result.get("noop"):
        try:
            from app.services.v4.content_pipeline import make_redis_progress_emitter
            emit = make_redis_progress_emitter(project_id)
            await emit("slide_updated", {
                "slide_id": target_slide.get("slide_id"),
                "slide_index": target_slide.get("slide_index"),
                "artifact_version": result["artifact_version"],
                "fields_changed": result["fields_changed"],
                "quality_score": result["quality_score"],
                "trigger": "slice_edit",
            })
        except Exception as e:  # noqa: BLE001
            logger.warning("v4_slice_emit_failed", project_id=project_id, error=str(e))

    logger.info(
        "v4_editor.patch_slide_slice",
        project_id=project_id, slide_no=slide_no,
        fields_changed=result["fields_changed"],
        artifact_version=result["artifact_version"],
        noop=result.get("noop", False),
    )
    return {
        "ok": True,
        "slide_id": target_slide.get("slide_id"),
        "slide_index": target_slide.get("slide_index"),
        "fields_changed": result["fields_changed"],
        "artifact_version": result["artifact_version"],
        "quality_score": result["quality_score"],
        "noop": result.get("noop", False),
        "operation_id": operation_id,
    }


@router.post("/projects/{project_id}/slides/{slide_no}/elements/regenerate")
async def regenerate_slide_element(
    project_id: str,
    slide_no: int,
    body: _ElementRegenerateBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection=_REGEN_PROJECT_PROJECTION,
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    if not compiled_slides:
        raise HTTPException(status_code=409, detail="deck has not been compiled yet")
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")
    target_slide = compiled_slides[target_pos]
    if not isinstance(target_slide, dict):
        raise HTTPException(status_code=409, detail="compiled slide is malformed")

    current_artifact_version = target_slide.get("artifact_version") if isinstance(target_slide.get("artifact_version"), int) else 1
    if body.expected_artifact_version is not None and body.expected_artifact_version != current_artifact_version:
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                current_slide=target_slide,
            ),
        )

    artifacts = target_slide.get("artifacts") if isinstance(target_slide.get("artifacts"), dict) else {}
    kit_jsx = artifacts.get("kit_jsx") if isinstance(artifacts, dict) else {}
    props = kit_jsx.get("props_json") if isinstance(kit_jsx, dict) else None
    if not isinstance(props, dict):
        raise HTTPException(status_code=409, detail="compiled slide is missing editable props")
    slide_doc = await db.slides.find_one({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
        "index": slide_no,
    })
    if not slide_doc:
        raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")

    operation_id = _new_operation_id("element-regenerate", body.operation_id)
    await _ensure_operation_id_available(db, operation_id)
    client_id = _validate_client_operation_id(body.client_id, field="client_id") or "server"
    before_slide = copy.deepcopy(target_slide)

    try:
        regen = await regenerate_one_field(
            project_id=project_id,
            project=proj,
            slide_doc=slide_doc,
            compiled_props=props,
            path=body.path,
            instruction=body.instruction,
            kind=body.kind,
        )
    except RegenerationValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": "element_regeneration_invalid", "path": body.path, "message": str(exc)},
        ) from exc
    except Exception as exc:  # noqa: BLE001
        logger.warning("v4_element_regen_failed", project_id=project_id, slide_no=slide_no, path=body.path, error=str(exc)[:300])
        raise HTTPException(status_code=502, detail="element regeneration failed") from exc

    if not regen.ok:
        # A considered refusal (e.g. an image/asset element cannot be *text*-
        # regenerated, or the model declined) is a valid processed outcome, not a
        # malformed request. Return 200 with ok=false + the reason so the editor
        # can surface actionable guidance instead of an opaque 422 failure.
        # Genuinely malformed requests (path does not resolve, bad JSON, shape
        # mismatch) still raise 422 via RegenerationValidationError above.
        logger.info(
            "v4_editor.element_regen_refused",
            project_id=project_id,
            slide_no=slide_no,
            path=body.path,
            task_type=regen.task_type,
        )
        return {
            "ok": False,
            "code": "element_regeneration_refused",
            "slide_id": target_slide.get("slide_id"),
            "slide_index": target_slide.get("slide_index"),
            "path": body.path,
            "task_type": regen.task_type,
            "reason": regen.reason or "element regeneration was refused",
            "message": regen.reason or "element regeneration was refused",
            "fields_changed": [],
            "artifact_version": current_artifact_version,
            "noop": True,
            "operation_id": operation_id,
        }

    from app.services.v4.slice_editor import SliceEditError, apply_slice_ops

    op = {"path": body.path, "value": regen.value, "op": "replace"}
    try:
        result = apply_slice_ops(
            slide=target_slide,
            ops=[op],
            design_tokens=proj.get("design_tokens") or {},
        )
    except SliceEditError as exc:
        raise HTTPException(
            status_code=422,
            detail={"code": exc.code, "path": exc.path, "message": str(exc)},
        ) from exc

    array_key = f"compiled_slides.{target_pos}"
    update_result = await db.presentations.update_one(
        {
            "_id": project_id,
            f"compiled_slides.{target_pos}.slide_id": target_slide.get("slide_id"),
            f"compiled_slides.{target_pos}.artifact_version": current_artifact_version,
        },
        {"$set": {
            array_key: target_slide,
            "updated_at": datetime.now(timezone.utc),
            "last_element_regenerated_at": datetime.now(timezone.utc),
        }},
    )
    if getattr(update_result, "matched_count", 1) == 0:
        latest_proj = await db.presentations.find_one({"_id": project_id}, {"compiled_slides": 1})
        latest_slides = list((latest_proj or {}).get("compiled_slides") or [])
        latest_pos = _compiled_slide_position(latest_slides, slide_no)
        latest_slide = latest_slides[latest_pos] if latest_pos >= 0 else None
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version or current_artifact_version,
                current_slide=latest_slide if isinstance(latest_slide, dict) else None,
            ),
        )

    if not result.get("noop"):
        await _invalidate_redo_stack(
            db,
            project_id=project_id,
            slide_id=target_slide.get("slide_id"),
            slide_index=target_slide.get("slide_index"),
            operation_id=operation_id,
        )
        await _insert_operation_ledger_entry(
            db,
            operation_id=operation_id,
            project_id=project_id,
            slide_id=target_slide.get("slide_id"),
            slide_index=target_slide.get("slide_index"),
            before_slide=before_slide,
            after_slide=copy.deepcopy(target_slide),
            trigger="element_regenerate",
            user_id=_operation_user_id(user),
            client_id=client_id,
            fields_changed=list(result.get("fields_changed") or []),
            ops=[{**op, "task_type": regen.task_type, "instruction": body.instruction}],
        )
        await _emit_compiled_history_update(
            project_id,
            slide=target_slide,
            fields_changed=list(result.get("fields_changed") or []),
            trigger="element_regenerate",
        )
        try:
            from app.services.v4.content_pipeline import make_redis_progress_emitter
            emit = make_redis_progress_emitter(project_id)
            await emit("slide_element_regenerated", {
                "slide_id": target_slide.get("slide_id"),
                "slide_index": target_slide.get("slide_index"),
                "artifact_version": result.get("artifact_version"),
                "path": body.path,
                "task_type": regen.task_type,
            })
        except Exception as exc:  # noqa: BLE001
            logger.warning("v4_element_regen_emit_failed", project_id=project_id, error=str(exc)[:200])

    logger.info(
        "v4_editor.regenerate_slide_element",
        project_id=project_id,
        slide_no=slide_no,
        path=body.path,
        task_type=regen.task_type,
        artifact_version=result.get("artifact_version"),
        noop=result.get("noop", False),
    )
    return {
        "ok": True,
        "slide_id": target_slide.get("slide_id"),
        "slide_index": target_slide.get("slide_index"),
        "path": body.path,
        "value": regen.value,
        "task_type": regen.task_type,
        "fields_changed": result.get("fields_changed") or [],
        "artifact_version": result.get("artifact_version"),
        "quality_score": result.get("quality_score"),
        "noop": result.get("noop", False),
        "operation_id": operation_id,
    }


@router.get("/projects/{project_id}/slides/{slide_no}/history")
async def get_compiled_slide_history(
    project_id: str,
    slide_no: int,
    limit: int = Query(default=50, ge=1, le=_OPERATION_HISTORY_LIMIT),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={"user_id": 1, "compiled_slides": 1},
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")
    target_slide = compiled_slides[target_pos]
    if not isinstance(target_slide, dict):
        raise HTTPException(status_code=409, detail="compiled slide is malformed")

    slide_id = target_slide.get("slide_id")
    slide_index = target_slide.get("slide_index") if isinstance(target_slide.get("slide_index"), int) else slide_no
    query: dict[str, Any] = {"project_id": project_id}
    if slide_id:
        query["slide_id"] = slide_id
    else:
        query["slide_index"] = slide_index
    docs = await _ledger_collection(db).find(query).sort("created_at", -1).limit(limit).to_list(length=limit)
    flags = await _compiled_history_flags(
        db,
        project_id=project_id,
        slide_id=slide_id,
        slide_index=slide_index,
    )
    return {
        "ok": True,
        "project_id": project_id,
        "slide_id": slide_id,
        "slide_index": slide_index,
        "artifact_version": target_slide.get("artifact_version"),
        "history": [_summarize_operation(doc) for doc in docs],
        **flags,
    }


@router.post("/projects/{project_id}/slides/{slide_no}/undo")
async def undo_compiled_slide_operation(
    project_id: str,
    slide_no: int,
    body: _CompiledHistoryMoveBody | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    body = body or _CompiledHistoryMoveBody()
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={"user_id": 1, "compiled_slides": 1},
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")
    current_slide = compiled_slides[target_pos]
    if not isinstance(current_slide, dict):
        raise HTTPException(status_code=409, detail="compiled slide is malformed")

    current_version = current_slide.get("artifact_version") if isinstance(current_slide.get("artifact_version"), int) else 1
    if body.expected_artifact_version is not None and body.expected_artifact_version != current_version:
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                current_slide=current_slide,
            ),
        )

    slide_id = current_slide.get("slide_id")
    slide_index = current_slide.get("slide_index") if isinstance(current_slide.get("slide_index"), int) else slide_no
    operation = await _find_last_undoable_operation(
        db,
        project_id=project_id,
        slide_id=slide_id,
        slide_index=slide_index,
    )
    if not operation:
        raise HTTPException(status_code=409, detail={"code": "nothing_to_undo", "message": "No saved compiled edit is available to undo."})
    required_version = operation.get("after_artifact_version")
    if isinstance(required_version, int) and current_version != required_version:
        raise HTTPException(
            status_code=409,
            detail=_history_position_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                required_artifact_version=required_version,
                current_slide=current_slide,
                action="undo",
            ),
        )

    restored = copy.deepcopy(operation.get("before_compiled_slide") or {})
    if not isinstance(restored, dict) or not restored.get("slide_id"):
        raise HTTPException(status_code=409, detail={"code": "history_snapshot_missing", "message": "Undo snapshot is missing for this edit."})
    restored["artifact_version"] = _next_artifact_version(current_slide)
    restored["slide_id"] = current_slide.get("slide_id")
    restored["slide_index"] = current_slide.get("slide_index")
    now = datetime.now(timezone.utc)
    update_result = await db.presentations.update_one(
        {
            "_id": project_id,
            f"compiled_slides.{target_pos}.slide_id": current_slide.get("slide_id"),
            f"compiled_slides.{target_pos}.artifact_version": current_version,
        },
        {"$set": {f"compiled_slides.{target_pos}": restored, "updated_at": now}},
    )
    if getattr(update_result, "matched_count", 1) == 0:
        latest_proj = await db.presentations.find_one({"_id": project_id}, {"compiled_slides": 1})
        latest_slides = list((latest_proj or {}).get("compiled_slides") or [])
        latest_pos = _compiled_slide_position(latest_slides, slide_no)
        latest_slide = latest_slides[latest_pos] if latest_pos >= 0 else None
        raise HTTPException(
            status_code=409,
            detail=_history_position_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                required_artifact_version=required_version if isinstance(required_version, int) else None,
                current_slide=latest_slide if isinstance(latest_slide, dict) else None,
                action="undo",
            ),
        )

    operation_id = _new_operation_id("undo", body.operation_id)
    await _ensure_operation_id_available(db, operation_id)
    client_id = _validate_client_operation_id(body.client_id, field="client_id") or "server"
    await _ledger_collection(db).update_one(
        {"_id": operation.get("_id")},
        {"$set": {"undone_at": now, "undo_operation_id": operation_id}},
    )
    undo_doc = await _insert_operation_ledger_entry(
        db,
        operation_id=operation_id,
        project_id=project_id,
        slide_id=restored.get("slide_id"),
        slide_index=restored.get("slide_index"),
        before_slide=copy.deepcopy(current_slide),
        after_slide=copy.deepcopy(restored),
        trigger="undo",
        user_id=_operation_user_id(user),
        client_id=client_id,
        fields_changed=list(operation.get("fields_changed") or []),
        ops=list(operation.get("ops") or []),
        undo_of=str(operation.get("_id") or operation.get("operation_id")),
    )
    await _emit_compiled_history_update(
        project_id,
        slide=restored,
        fields_changed=list(operation.get("fields_changed") or []),
        trigger="undo",
    )
    flags = await _compiled_history_flags(
        db,
        project_id=project_id,
        slide_id=restored.get("slide_id"),
        slide_index=restored.get("slide_index"),
    )
    return {
        "ok": True,
        "operation_id": operation_id,
        "undone_operation_id": operation.get("_id") or operation.get("operation_id"),
        "slide_id": restored.get("slide_id"),
        "slide_index": restored.get("slide_index"),
        "artifact_version": restored.get("artifact_version"),
        "history_entry": _summarize_operation(undo_doc),
        **flags,
    }


@router.post("/projects/{project_id}/slides/{slide_no}/redo")
async def redo_compiled_slide_operation(
    project_id: str,
    slide_no: int,
    body: _CompiledHistoryMoveBody | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    body = body or _CompiledHistoryMoveBody()
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={"user_id": 1, "compiled_slides": 1},
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")
    current_slide = compiled_slides[target_pos]
    if not isinstance(current_slide, dict):
        raise HTTPException(status_code=409, detail="compiled slide is malformed")
    current_version = current_slide.get("artifact_version") if isinstance(current_slide.get("artifact_version"), int) else 1
    if body.expected_artifact_version is not None and body.expected_artifact_version != current_version:
        raise HTTPException(
            status_code=409,
            detail=_artifact_version_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                current_slide=current_slide,
            ),
        )

    slide_id = current_slide.get("slide_id")
    slide_index = current_slide.get("slide_index") if isinstance(current_slide.get("slide_index"), int) else slide_no
    operation = await _find_last_redoable_operation(
        db,
        project_id=project_id,
        slide_id=slide_id,
        slide_index=slide_index,
    )
    if not operation:
        raise HTTPException(status_code=409, detail={"code": "nothing_to_redo", "message": "No undone compiled edit is available to redo."})
    required_version = operation.get("after_artifact_version")
    if isinstance(required_version, int) and current_version != required_version:
        raise HTTPException(
            status_code=409,
            detail=_history_position_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                required_artifact_version=required_version,
                current_slide=current_slide,
                action="redo",
            ),
        )

    restored = copy.deepcopy(operation.get("before_compiled_slide") or {})
    if not isinstance(restored, dict) or not restored.get("slide_id"):
        raise HTTPException(status_code=409, detail={"code": "history_snapshot_missing", "message": "Redo snapshot is missing for this edit."})
    restored["artifact_version"] = _next_artifact_version(current_slide)
    restored["slide_id"] = current_slide.get("slide_id")
    restored["slide_index"] = current_slide.get("slide_index")
    now = datetime.now(timezone.utc)
    update_result = await db.presentations.update_one(
        {
            "_id": project_id,
            f"compiled_slides.{target_pos}.slide_id": current_slide.get("slide_id"),
            f"compiled_slides.{target_pos}.artifact_version": current_version,
        },
        {"$set": {f"compiled_slides.{target_pos}": restored, "updated_at": now}},
    )
    if getattr(update_result, "matched_count", 1) == 0:
        latest_proj = await db.presentations.find_one({"_id": project_id}, {"compiled_slides": 1})
        latest_slides = list((latest_proj or {}).get("compiled_slides") or [])
        latest_pos = _compiled_slide_position(latest_slides, slide_no)
        latest_slide = latest_slides[latest_pos] if latest_pos >= 0 else None
        raise HTTPException(
            status_code=409,
            detail=_history_position_conflict_detail(
                project_id=project_id,
                slide_no=slide_no,
                expected_artifact_version=body.expected_artifact_version,
                required_artifact_version=required_version if isinstance(required_version, int) else None,
                current_slide=latest_slide if isinstance(latest_slide, dict) else None,
                action="redo",
            ),
        )

    operation_id = _new_operation_id("redo", body.operation_id)
    await _ensure_operation_id_available(db, operation_id)
    client_id = _validate_client_operation_id(body.client_id, field="client_id") or "server"
    await _ledger_collection(db).update_one(
        {"_id": operation.get("_id")},
        {"$set": {"redone_at": now, "redo_operation_id": operation_id}},
    )
    redo_doc = await _insert_operation_ledger_entry(
        db,
        operation_id=operation_id,
        project_id=project_id,
        slide_id=restored.get("slide_id"),
        slide_index=restored.get("slide_index"),
        before_slide=copy.deepcopy(current_slide),
        after_slide=copy.deepcopy(restored),
        trigger="redo",
        user_id=_operation_user_id(user),
        client_id=client_id,
        fields_changed=list(operation.get("fields_changed") or []),
        ops=list(operation.get("ops") or []),
        redo_of=str(operation.get("undo_of") or operation.get("_id") or operation.get("operation_id")),
    )
    await _emit_compiled_history_update(
        project_id,
        slide=restored,
        fields_changed=list(operation.get("fields_changed") or []),
        trigger="redo",
    )
    flags = await _compiled_history_flags(
        db,
        project_id=project_id,
        slide_id=restored.get("slide_id"),
        slide_index=restored.get("slide_index"),
    )
    return {
        "ok": True,
        "operation_id": operation_id,
        "redone_operation_id": operation.get("_id") or operation.get("operation_id"),
        "slide_id": restored.get("slide_id"),
        "slide_index": restored.get("slide_index"),
        "artifact_version": restored.get("artifact_version"),
        "history_entry": _summarize_operation(redo_doc),
        **flags,
    }


@router.post("/projects/{project_id}/slides/{slide_no}/recompile")
async def recompile_slide_display_artifact(
    project_id: str,
    slide_no: int,
    body: _DisplayRepairBody | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(
        db, project_id, user,
        projection={
            "user_id": 1,
            "compiled_slides": 1,
            "title": 1,
            "company_icon_url": 1,
        },
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    if not compiled_slides:
        raise HTTPException(status_code=409, detail="deck has not been compiled yet")
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")

    existing = compiled_slides[target_pos] if isinstance(compiled_slides[target_pos], dict) else {}
    slide_doc = await db.slides.find_one({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
        "index": slide_no,
    })
    if not slide_doc:
        raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")

    circuit_key = f"recompile:{project_id}:{slide_no}:{(body.issue_code if body else None) or 'manual'}"
    if not await _repair_attempt_allowed(
        db,
        circuit_key,
        max_attempts=1,
        project_id=project_id,
        slide_no=slide_no,
        issue_code=(body.issue_code if body else None),
        repair_type="recompile",
    ):
        await _emit_display_repair(project_id, "slide_needs_regeneration", {
            "slide_id": existing.get("slide_id"),
            "slide_index": slide_no,
            "issue_code": (body.issue_code if body else None),
            "reason": "display_recompile_circuit_open",
        })
        raise HTTPException(status_code=409, detail="display repair circuit open")

    from app.services.v4.slide_compiler import compile_slide

    compiled = compile_slide(
        slide=_generated_slide_from_doc(slide_doc),
        image_url=slide_doc.get("image_url") or None,
        deck_title=proj.get("title") or None,
        company_icon_url=proj.get("company_icon_url") or slide_doc.get("company_icon_url") or None,
    )
    compiled["artifact_version"] = _next_artifact_version(existing)
    if isinstance(existing, dict) and existing.get("design_system_version"):
        compiled["design_system_version"] = existing.get("design_system_version")

    await _persist_recompiled_slide(
        db=db,
        project_id=project_id,
        compiled_slides=compiled_slides,
        target_pos=target_pos,
        compiled=compiled,
    )
    await _emit_display_repair(project_id, "slide_recompiled", {
        "slide_id": compiled.get("slide_id"),
        "slide_index": compiled.get("slide_index"),
        "artifact_version": compiled.get("artifact_version"),
        "issue_code": (body.issue_code if body else None),
        "source": (body.source if body else "preview"),
    })
    await record_quality_event(QualityEvent(
        event="display_recompile",
        project_id=project_id,
        severity="info",
        tags={"issue_code": (body.issue_code if body else None) or "manual"},
        payload={"slide_index": slide_no, "artifact_version": compiled.get("artifact_version")},
    ))
    logger.info("v4_editor.display_recompile", project_id=project_id, slide_no=slide_no, artifact_version=compiled.get("artifact_version"))
    return {
        "ok": True,
        "slide_id": compiled.get("slide_id"),
        "slide_index": compiled.get("slide_index"),
        "artifact_version": compiled.get("artifact_version"),
    }


@router.post("/projects/{project_id}/slides/{slide_no}/repair")
async def repair_slide_display_artifact(
    project_id: str,
    slide_no: int,
    body: _DisplayRepairBody | None = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    disallowed = {"data_empty_required", "asset_image_pending_timeout"}
    issue_code = (body.issue_code if body else None) or "manual"
    if issue_code in disallowed:
        raise HTTPException(status_code=422, detail="display repair cannot fabricate missing content or image assets")

    proj = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "compiled_slides": 1, "design_tokens": 1},
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    if not compiled_slides:
        raise HTTPException(status_code=409, detail="deck has not been compiled yet")
    target_pos = _compiled_slide_position(compiled_slides, slide_no)
    if target_pos < 0:
        raise HTTPException(status_code=404, detail=f"compiled slide {slide_no} not found")
    target_slide = compiled_slides[target_pos]
    if not isinstance(target_slide, dict):
        raise HTTPException(status_code=409, detail="compiled slide is not repairable")

    circuit_key = f"repair:{project_id}:{slide_no}:{issue_code}"
    if not await _repair_attempt_allowed(
        db,
        circuit_key,
        max_attempts=1,
        project_id=project_id,
        slide_no=slide_no,
        issue_code=issue_code,
        repair_type="structural_artifact",
    ):
        await _emit_display_repair(project_id, "slide_needs_regeneration", {
            "slide_id": target_slide.get("slide_id"),
            "slide_index": slide_no,
            "issue_code": issue_code,
            "reason": "display_repair_circuit_open",
        })
        raise HTTPException(status_code=409, detail="display repair circuit open")

    artifacts = target_slide.get("artifacts") if isinstance(target_slide.get("artifacts"), dict) else {}
    kit_jsx = artifacts.get("kit_jsx") if isinstance(artifacts, dict) else None
    props = kit_jsx.get("props_json") if isinstance(kit_jsx, dict) else None
    kit = (kit_jsx.get("kit_component") if isinstance(kit_jsx, dict) else None) or target_slide.get("kit_component")
    if not isinstance(props, dict) or not isinstance(kit, str) or not kit:
        await _emit_display_repair(project_id, "slide_repair_failed", {
            "slide_id": target_slide.get("slide_id"),
            "slide_index": slide_no,
            "issue_code": issue_code,
            "reason": "missing_kit_artifact_props",
        })
        raise HTTPException(status_code=409, detail="slide requires content-preserving recompile")

    from app.services.v4.slice_editor import _rebuild_artifacts
    from app.services.v4.quality_scorer import score_slide

    repaired = copy.deepcopy(target_slide)
    repaired_props = copy.deepcopy(props)
    merged_layout_params, applied_fixes = _merge_display_repair_layout_params(
        issue_code=issue_code,
        existing_props=repaired_props,
        body=body,
    )
    if merged_layout_params:
        repaired_props["layoutParams"] = merged_layout_params
        repaired["layout_params"] = merged_layout_params
    _rebuild_artifacts(slide=repaired, kit=kit, props=repaired_props)
    repaired["quality_score"] = score_slide(
        kit=kit,
        props=repaired_props,
        design_tokens=proj.get("design_tokens") or {},
    )
    repaired["artifact_version"] = _next_artifact_version(target_slide)
    changed_fields = ["artifacts", "quality_score", "artifact_version"]
    if applied_fixes:
        changed_fields.append("layout_params")
    repair_action = {
        "schema_version": 2,
        "issue_code": issue_code,
        "source": (body.source if body else "preview"),
        "repair_type": "structural_artifact",
        "changed_fields": changed_fields,
        "applied_fixes": applied_fixes,
        "pixel_metrics": (
            ((body.content_payload or {}).get("pixel_metrics"))
            if body and isinstance(body.content_payload, dict)
            else None
        ),
        "artifact_version": repaired.get("artifact_version"),
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    previous_actions = repaired.get("repair_actions") if isinstance(repaired.get("repair_actions"), list) else []
    repaired["repair_actions"] = [*previous_actions, repair_action][-20:]
    source_slide = repaired.get("source_slide")
    if isinstance(source_slide, dict):
        source_actions = source_slide.get("repair_actions") if isinstance(source_slide.get("repair_actions"), list) else []
        source_slide["repair_actions"] = [*source_actions, repair_action][-20:]
    kit_source = (((repaired.get("artifacts") or {}).get("kit_jsx") or {}).get("source_slide"))
    if isinstance(kit_source, dict):
        kit_actions = kit_source.get("repair_actions") if isinstance(kit_source.get("repair_actions"), list) else []
        kit_source["repair_actions"] = [*kit_actions, repair_action][-20:]

    await _persist_recompiled_slide(
        db=db,
        project_id=project_id,
        compiled_slides=compiled_slides,
        target_pos=target_pos,
        compiled=repaired,
    )
    await db.slides.update_one(
        {
            "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
            "index": slide_no,
        },
        {
            "$set": {
                "last_repair_action": repair_action,
                **({"layout_params": merged_layout_params} if merged_layout_params else {}),
                "updated_at": datetime.now(timezone.utc),
            },
            "$push": {"repair_actions": {"$each": [repair_action], "$slice": -20}},
        },
    )
    await _emit_display_repair(project_id, "slide_recompiled", {
        "slide_id": repaired.get("slide_id"),
        "slide_index": repaired.get("slide_index"),
        "artifact_version": repaired.get("artifact_version"),
        "issue_code": issue_code,
        "source": (body.source if body else "preview"),
        "repair_type": "structural_artifact",
    })
    await record_quality_event(QualityEvent(
        event="display_repair",
        project_id=project_id,
        severity="info",
        tags={"issue_code": issue_code},
        payload={"slide_index": slide_no, "artifact_version": repaired.get("artifact_version")},
    ))
    logger.info("v4_editor.display_repair", project_id=project_id, slide_no=slide_no, issue_code=issue_code, artifact_version=repaired.get("artifact_version"))
    return {
        "ok": True,
        "slide_id": repaired.get("slide_id"),
        "slide_index": repaired.get("slide_index"),
        "artifact_version": repaired.get("artifact_version"),
        "recompiled_layout_params": merged_layout_params,
        "applied_fixes": applied_fixes,
    }


# ═══════════════════════════════════════════════════════════════════
# Skeleton + research reconstruction (for regen)
# ═══════════════════════════════════════════════════════════════════


@router.post("/projects/{project_id}/visual-pixel-qa")
async def run_visual_pixel_qa_loop(
    project_id: str,
    body: _VisualPixelQaBody | None = None,
    request: Request = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Run Playwright screenshot QA and optionally feed failures to repair."""

    body = body or _VisualPixelQaBody()
    proj = await _load_owned_project(
        db,
        project_id,
        user,
        projection={"user_id": 1, "compiled_slides": 1, "slide_count": 1},
    )
    compiled_slides = list(proj.get("compiled_slides") or [])
    slide_count = len(compiled_slides) or int(proj.get("slide_count") or 0)
    if slide_count <= 0:
        raise HTTPException(status_code=409, detail="deck has no compiled slides to inspect")

    from app.services.v4.visual_pixel_qa import run_project_visual_pixel_qa

    auth_token = body.auth_token or _capture_auth_token_for_request(request, proj)

    repairs: list[dict[str, Any]] = []
    iterations: list[dict[str, Any]] = []
    report_doc: dict[str, Any] = {}
    initial_report_doc: dict[str, Any] | None = None
    repair_passes_done = 0
    max_repair_passes = body.repair_iterations if body.auto_repair else 0
    loop_status = "not_started"
    attempted_repair_keys: set[tuple[int, str]] = set()

    while True:
        loop_iteration = len(iterations)
        report = await run_project_visual_pixel_qa(
            project_id=project_id,
            slide_count=slide_count,
            frontend_origin=body.frontend_origin,
            auth_token=auth_token,
            per_slide_timeout_s=body.per_slide_timeout_s,
            compiled_slides=[slide for slide in compiled_slides if isinstance(slide, dict)],
        )
        report_doc = report.to_dict()
        report_doc["loop_iteration"] = loop_iteration
        if initial_report_doc is None:
            initial_report_doc = copy.deepcopy(report_doc)

        iteration_entry: dict[str, Any] = {
            "iteration": loop_iteration,
            "report_status": report_doc.get("status"),
            "report_score": report_doc.get("score"),
            "passed": bool(report_doc.get("passed")),
            "issue_count": len(report_doc.get("issues") or []),
            "repair_count": 0,
            "repairs": [],
        }
        iterations.append(iteration_entry)

        repair_payloads = [p for p in (report_doc.get("repair_payloads") or []) if isinstance(p, dict)]
        new_repair_payloads: list[dict[str, Any]] = []
        for payload in repair_payloads:
            slide_index = payload.get("slide_index")
            request_body = payload.get("body")
            if not isinstance(slide_index, int) or not isinstance(request_body, dict):
                continue
            issue_code = str(request_body.get("issue_code") or payload.get("issue_code") or "")
            if not issue_code:
                continue
            if (slide_index, issue_code) in attempted_repair_keys:
                continue
            new_repair_payloads.append(payload)
        visual_warning_repair_payloads = [
            p for p in new_repair_payloads
            if str(((p.get("body") if isinstance(p.get("body"), dict) else {}) or {}).get("issue_code") or "").startswith("director_background_")
            or str(((p.get("body") if isinstance(p.get("body"), dict) else {}) or {}).get("issue_code") or "") == "repeated_director_background"
            or str(((p.get("body") if isinstance(p.get("body"), dict) else {}) or {}).get("issue_code") or "") in {
                "text_region_low_contrast",
                "director_text_region_contrast_risk",
            }
        ]
        if report_doc.get("passed") and not (
            body.auto_repair
            and repair_passes_done < max_repair_passes
            and visual_warning_repair_payloads
        ):
            loop_status = "passed_without_repair" if repair_passes_done == 0 else "repaired_and_passed"
            break
        if not body.auto_repair:
            loop_status = "needs_review"
            break
        if repair_passes_done >= max_repair_passes:
            loop_status = "needs_review_after_repair" if repair_passes_done else "needs_review"
            break

        if not new_repair_payloads:
            loop_status = "needs_review_no_repair_payloads"
            break

        batched_repair_payloads_by_slide: dict[int, dict[str, Any]] = {}
        for payload in new_repair_payloads:
            if not isinstance(payload, dict):
                continue
            slide_index = payload.get("slide_index")
            request_body = payload.get("body")
            if not isinstance(slide_index, int) or not isinstance(request_body, dict):
                continue
            issue_code = str(request_body.get("issue_code") or payload.get("issue_code") or "")
            if issue_code:
                attempted_repair_keys.add((slide_index, issue_code))
            batch = batched_repair_payloads_by_slide.setdefault(slide_index, {
                "slide_index": slide_index,
                "body": {
                    "issue_code": "batched_visual_pixel_qa_repair",
                    "source": "visual_pixel_qa_batch",
                    "layout_params": {},
                    "content_payload": {
                        "issue_codes": [],
                        "issues": [],
                        "pixel_metrics": {},
                    },
                },
            })
            batch_body = batch["body"]
            supplied_layout_params = (
                request_body.get("layout_params")
                if isinstance(request_body.get("layout_params"), dict)
                else {}
            )
            batch_body["layout_params"] = _deep_merge_dicts(
                batch_body.get("layout_params") if isinstance(batch_body.get("layout_params"), dict) else {},
                supplied_layout_params,
            )
            content_payload = (
                request_body.get("content_payload")
                if isinstance(request_body.get("content_payload"), dict)
                else {}
            )
            batch_body["content_payload"]["issue_codes"].append(issue_code)
            batch_body["content_payload"]["issues"].append({
                "issue_code": issue_code,
                "original_body": request_body,
            })
            if isinstance(content_payload.get("pixel_metrics"), dict):
                batch_body["content_payload"]["pixel_metrics"] = content_payload["pixel_metrics"]

        iteration_repairs: list[dict[str, Any]] = []
        for payload in batched_repair_payloads_by_slide.values():
            slide_index = payload.get("slide_index")
            request_body = payload.get("body")
            if not isinstance(slide_index, int) or not isinstance(request_body, dict):
                continue
            issue_codes = list(((request_body.get("content_payload") or {}).get("issue_codes") or []))
            try:
                repair_result = await repair_slide_display_artifact(
                    project_id,
                    slide_index,
                    _DisplayRepairBody(**request_body),
                    user=user,
                    db=db,
                )
                repairs.append({
                    "slide_index": slide_index,
                    "issue_code": request_body.get("issue_code"),
                    "issue_codes": issue_codes,
                    "ok": True,
                    "result": repair_result,
                })
                iteration_repairs.append(repairs[-1])
            except HTTPException as exc:
                repairs.append({
                    "slide_index": slide_index,
                    "issue_code": request_body.get("issue_code"),
                    "issue_codes": issue_codes,
                    "ok": False,
                    "status_code": exc.status_code,
                    "detail": exc.detail,
                })
                iteration_repairs.append(repairs[-1])

        iteration_entry["repair_count"] = len(iteration_repairs)
        iteration_entry["repairs"] = iteration_repairs
        repair_passes_done += 1
        if body.rerun_after_repair and any(item.get("ok") for item in iteration_repairs):
            refreshed = await db.presentations.find_one(
                {"_id": project_id},
                {"compiled_slides": 1, "slide_count": 1},
            )
            if refreshed:
                compiled_slides = list(refreshed.get("compiled_slides") or compiled_slides)
                slide_count = len(compiled_slides) or int(refreshed.get("slide_count") or slide_count)

        await _emit_display_repair(project_id, "visual_pixel_qa_repair_pass", {
            "project_id": project_id,
            "iteration": loop_iteration,
            "repair_count": len(iteration_repairs),
            "ok_count": sum(1 for item in iteration_repairs if item.get("ok")),
            "remaining_repair_passes": max(0, max_repair_passes - repair_passes_done),
        })

        if not body.rerun_after_repair:
            loop_status = "repair_applied_not_rechecked"
            break
        if not any(item.get("ok") for item in iteration_repairs):
            loop_status = "needs_review_repair_failed"
            break

    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {
            "visual_pixel_qa": report_doc,
            "visual_pixel_qa_initial": initial_report_doc or report_doc,
            "visual_pixel_qa_iterations": iterations,
            "visual_pixel_qa_status": report_doc.get("status"),
            "visual_pixel_qa_score": report_doc.get("score"),
            "visual_pixel_qa_loop_status": loop_status,
            "visual_pixel_qa_repair_count": len(repairs),
            "updated_at": datetime.now(timezone.utc),
        }},
    )

    await _emit_display_repair(project_id, "visual_pixel_qa_complete", {
        "project_id": project_id,
        "status": report_doc.get("status"),
        "score": report_doc.get("score"),
        "loop_status": loop_status,
        "repair_count": len(repairs),
        "iterations": len(iterations),
    })

    return {
        "ok": True,
        "project_id": project_id,
        "report": report_doc,
        "initial_report": initial_report_doc or report_doc,
        "auto_repair": body.auto_repair,
        "repair_iterations": max_repair_passes,
        "repair_passes_done": repair_passes_done,
        "rerun_after_repair": body.rerun_after_repair,
        "loop_status": loop_status,
        "iterations": iterations,
        "repairs": repairs,
    }


def _rebuild_skeleton(proj: dict, slides_docs: list[dict]) -> Optional[DeckSkeleton]:
    """Rebuild a DeckSkeleton from the persisted v4_skeleton dict, falling
    back to reconstructing one from live slide docs if the snapshot is
    missing (older generations)."""
    skel = proj.get("v4_skeleton")
    if isinstance(skel, dict) and isinstance(skel.get("slides"), list):
        return DeckSkeleton(
            project_id=proj["_id"],
            title=skel.get("title", proj.get("title", "")),
            narrative_arc=skel.get("narrative_arc", proj.get("narrative_arc", "")),
            slides=[
                SlideSkeleton(
                    index=int(s.get("index", i)),
                    intent=str(s.get("intent", "")),
                    purpose=str(s.get("purpose", "")),
                    headline_target=str(s.get("headline_target", "")),
                    key_points=list(s.get("key_points", []) or []),
                    density_target=str(s.get("density_target", "medium")),
                    layout_hint=str(s.get("layout_hint", "")),
                    evidence_refs=list(s.get("evidence_refs", []) or []),
                    visual_cue=str(s.get("visual_cue", "")),
                )
                for i, s in enumerate(skel["slides"])
            ],
            raw_planner_output={},
        )
    if not slides_docs:
        return None
    return DeckSkeleton(
        project_id=proj["_id"],
        title=proj.get("title", ""),
        narrative_arc=proj.get("narrative_arc", ""),
        slides=[
            SlideSkeleton(
                index=int(d.get("index", i)),
                intent=str(d.get("intent", "")),
                purpose=str(d.get("rationale") or d.get("purpose", "")),
                headline_target=str(d.get("headline", "")),
                key_points=list(d.get("bullets", []) or [])[:5],
                density_target="medium",
                layout_hint=str(d.get("layout", "")),
                evidence_refs=[c.get("url", "") for c in (d.get("citations") or []) if c.get("url")],
                visual_cue="",
            )
            for i, d in enumerate(slides_docs)
        ],
        raw_planner_output={},
    )


def _rebuild_research(proj: dict) -> ResearchPacket:
    snap = proj.get("v4_research_snapshot") or {}

    def _cite(d: dict[str, Any]) -> Citation:
        return Citation(
            title=str(d.get("title", ""))[:240],
            url=str(d.get("url", "")),
            snippet=str(d.get("snippet", ""))[:600],
            source=str(d.get("source", "snapshot")),
            source_authority=float(d.get("source_authority", 0.5) or 0.5),
            published_at=d.get("published_at"),
        )

    return ResearchPacket(
        query=str(snap.get("query", proj.get("title", ""))),
        industry=snap.get("industry"),
        company_name=snap.get("company_name") or proj.get("company_name"),
        citations=[_cite(c) for c in (snap.get("citations") or [])],
        news_citations=[_cite(c) for c in (snap.get("news_citations") or [])],
        financial_data=dict(snap.get("financial_data") or {}),
        social_signals=dict(snap.get("social_signals") or {}),
        duration_ms=0,
        cache_hit=True,
    )


def _augment_skeleton_with_instruction(
    skel_slide: SlideSkeleton, instruction: Optional[str],
) -> SlideSkeleton:
    if not instruction or not instruction.strip():
        return skel_slide
    extra = instruction.strip()[:400]
    new_purpose = (skel_slide.purpose or "").strip()
    if extra:
        new_purpose = f"{new_purpose}\n\nUSER REVISION REQUEST: {extra}".strip()
    return SlideSkeleton(
        index=skel_slide.index,
        intent=skel_slide.intent,
        purpose=new_purpose,
        headline_target=skel_slide.headline_target,
        key_points=list(skel_slide.key_points),
        density_target=skel_slide.density_target,
        layout_hint=skel_slide.layout_hint,
        evidence_refs=list(skel_slide.evidence_refs),
        visual_cue=skel_slide.visual_cue,
    )


# ═══════════════════════════════════════════════════════════════════
# POST regenerate single slide
# ═══════════════════════════════════════════════════════════════════


class _RegenBody(BaseModel):
    instruction: Optional[str] = Field(default=None, max_length=600)
    target_model: Optional[str] = Field(default=None, max_length=120)


class _BatchRegenBody(_RegenBody):
    slide_indices: list[int] = Field(..., min_length=1, max_length=MAX_BATCH_REGEN_SLIDES)
    per_slide_instructions: dict[int, str] = Field(default_factory=dict)
    preserve_images: bool = True
    concurrency: int = Field(default=2, ge=1, le=MAX_REGEN_CONCURRENCY)


def _regen_error_to_http(exc: Exception) -> HTTPException:
    if isinstance(exc, RegenerationBusy):
        return HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, RegenerationValidationError):
        return HTTPException(status_code=422, detail=str(exc))
    return HTTPException(status_code=500, detail="regeneration failed")


class _VisualRegenBody(BaseModel):
    """Frontend visual-regenerate payload (instruction + optional layout hint)."""
    instruction: Optional[str] = Field(default=None, max_length=600)
    layout: Optional[str] = Field(default=None, max_length=80)
    target_model: Optional[str] = Field(default=None, max_length=120)
    expected_slide_version: Optional[int] = None


@router.post("/projects/{project_id}/slides/{slide_no}/visual-regenerate")
async def visual_regenerate_slide(
    project_id: str,
    slide_no: int,
    body: _VisualRegenBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Regenerate a single slide while PRESERVING its images (visual-aware).

    This is the route the Studio editor's "regenerate slide" / "regenerate
    selection" actions call. It was missing — the frontend hit a 404, which is
    why slide regeneration appeared broken. It delegates to the same
    regeneration engine as ``/regenerate`` with ``preserve_images=True`` and
    returns the shape the frontend expects (incl. ``visual_only``).
    """
    proj = await _load_owned_project(db, project_id, user, projection=_REGEN_PROJECT_PROJECTION)
    if body.target_model and not _is_premium_user(user):
        raise HTTPException(status_code=403, detail="model selection requires premium")
    try:
        result = await regenerate_slides(
            db=db,
            project_id=project_id,
            project=proj,
            request=RegenerationRequest(
                slide_indices=[slide_no],
                instruction=body.instruction,
                target_model=body.target_model,
                preserve_images=True,
                concurrency=1,
                change_type="regenerate",
            ),
        )
    except (RegenerationBusy, RegenerationValidationError) as exc:
        raise _regen_error_to_http(exc) from exc

    outcome = next((o for o in result.outcomes if o.index == slide_no), None)
    if not outcome or not outcome.ok or not outcome.slide_doc:
        detail = outcome.error if outcome and outcome.error else "slide regeneration failed"
        raise HTTPException(status_code=502, detail=detail)

    logger.info(
        "v4_editor.visual_regenerate_slide",
        project_id=project_id, slide_no=slide_no,
        has_instruction=bool(body.instruction), artifact_version=outcome.artifact_version,
    )
    return {
        "ok": True,
        "slide": _slide_doc_to_dto(outcome.slide_doc),
        "slide_id": outcome.slide_id,
        "artifact_version": outcome.artifact_version,
        "visual_only": True,
    }


@router.post("/projects/{project_id}/slides/{slide_no}/regenerate")
async def regenerate_slide(
    project_id: str,
    slide_no: int,
    body: _RegenBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(db, project_id, user, projection=_REGEN_PROJECT_PROJECTION)
    if body.target_model and not _is_premium_user(user):
        raise HTTPException(status_code=403, detail="model selection requires premium")
    try:
        result = await regenerate_slides(
            db=db,
            project_id=project_id,
            project=proj,
            request=RegenerationRequest(
                slide_indices=[slide_no],
                instruction=body.instruction,
                target_model=body.target_model,
                preserve_images=True,
                concurrency=1,
                change_type="regenerate",
            ),
        )
    except (RegenerationBusy, RegenerationValidationError) as exc:
        raise _regen_error_to_http(exc) from exc

    outcome = next((o for o in result.outcomes if o.index == slide_no), None)
    if not outcome or not outcome.ok or not outcome.slide_doc:
        detail = outcome.error if outcome and outcome.error else "slide regeneration failed"
        raise HTTPException(status_code=502, detail=detail)

    logger.info(
        "v4_editor.regenerate_slide",
        project_id=project_id, slide_no=slide_no,
        forced_model=body.target_model, has_instruction=bool(body.instruction),
        artifact_version=outcome.artifact_version,
    )
    return {
        "ok": True,
        "slide": _slide_doc_to_dto(outcome.slide_doc),
        "slide_id": outcome.slide_id,
        "artifact_version": outcome.artifact_version,
    }


@router.post("/projects/{project_id}/slides/regenerate-batch")
async def regenerate_slide_batch(
    project_id: str,
    body: _BatchRegenBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(db, project_id, user, projection=_REGEN_PROJECT_PROJECTION)
    if body.target_model and not _is_premium_user(user):
        raise HTTPException(status_code=403, detail="model selection requires premium")
    try:
        result = await regenerate_slides(
            db=db,
            project_id=project_id,
            project=proj,
            request=RegenerationRequest(
                slide_indices=body.slide_indices,
                instruction=body.instruction,
                per_slide_instructions=body.per_slide_instructions,
                target_model=body.target_model,
                preserve_images=body.preserve_images,
                concurrency=body.concurrency,
                change_type="regenerate-batch",
            ),
        )
    except (RegenerationBusy, RegenerationValidationError) as exc:
        raise _regen_error_to_http(exc) from exc

    regenerated_docs = [o.slide_doc for o in result.outcomes if o.ok and o.slide_doc]
    logger.info(
        "v4_editor.regenerate_slide_batch",
        project_id=project_id,
        succeeded=result.succeeded_indices,
        failed=result.failed_indices,
    )
    return {
        "ok": result.ok,
        "slides": [_slide_doc_to_dto(doc) for doc in regenerated_docs],
        "results": [o.to_public() for o in result.outcomes],
        "succeeded_indices": result.succeeded_indices,
        "failed_indices": result.failed_indices,
    }


# ═══════════════════════════════════════════════════════════════════
# POST regenerate full deck (premium only, rate-limited)
# ═══════════════════════════════════════════════════════════════════


@router.post("/projects/{project_id}/regenerate-deck")
async def regenerate_deck(
    project_id: str,
    body: _RegenBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    proj = await _load_owned_project(db, project_id, user, projection=_REGEN_PROJECT_PROJECTION)
    if proj.get("mode") != "premium":
        raise HTTPException(status_code=403, detail="deck regeneration is premium-only")
    if not _is_premium_user(user):
        raise HTTPException(status_code=403, detail="premium subscription required")

    last = proj.get("deck_regenerated_at")
    if last:
        delta = (datetime.now(timezone.utc) - last).total_seconds()
        if delta < _DECK_REGEN_COOLDOWN_SECONDS:
            raise HTTPException(
                status_code=429,
                detail=f"deck regeneration cooldown — retry in {int(_DECK_REGEN_COOLDOWN_SECONDS - delta)}s",
            )

    docs = await db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1).to_list(length=200)
    if not docs:
        raise HTTPException(status_code=409, detail="project has no slides to regenerate")
    indices = [int(doc.get("index", i)) for i, doc in enumerate(docs)]
    try:
        result = await regenerate_slides(
            db=db,
            project_id=project_id,
            project=proj,
            request=RegenerationRequest(
                slide_indices=indices,
                instruction=body.instruction,
                target_model=body.target_model,
                preserve_images=True,
                concurrency=MAX_REGEN_CONCURRENCY,
                change_type="regenerate-deck",
                update_deck_regenerated_at=True,
            ),
        )
    except (RegenerationBusy, RegenerationValidationError) as exc:
        raise _regen_error_to_http(exc) from exc

    logger.info(
        "v4_editor.regenerate_deck",
        project_id=project_id,
        n_slides=len(result.refreshed_docs),
        forced_model=body.target_model,
        succeeded=result.succeeded_indices,
        failed=result.failed_indices,
    )
    return {
        "ok": result.ok,
        "slides": [_slide_doc_to_dto(d) for d in sorted(result.refreshed_docs, key=lambda x: int(x.get("index", 0)))],
        "results": [o.to_public() for o in result.outcomes],
        "succeeded_indices": result.succeeded_indices,
        "failed_indices": result.failed_indices,
    }


# ═══════════════════════════════════════════════════════════════════
# Team-member upsert / delete
# ═══════════════════════════════════════════════════════════════════


_NAME_RE = re.compile(r"[^\w\s\-'.]")


def _safe_name_part(name: str, max_len: int = 24) -> str:
    s = _NAME_RE.sub("", name).strip().replace(" ", "-")
    return (s or "member")[:max_len]


async def _save_team_photo(
    project_id: str, slide_no: int, member_name: str, file: UploadFile,
) -> str:
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename required")
    ext = Path(file.filename).suffix.lower()
    if ext not in _TEAM_PHOTO_ALLOWED_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"unsupported photo type {ext}; allowed={sorted(_TEAM_PHOTO_ALLOWED_EXT)}",
        )
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="empty file")
    if len(raw) > _TEAM_PHOTO_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"photo exceeds {_TEAM_PHOTO_MAX_BYTES // (1024*1024)}MB limit",
        )
    _TEAM_PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()[:12]
    safe = _safe_name_part(member_name)
    out = _TEAM_PHOTO_DIR / f"{project_id}-{slide_no}-{safe}-{digest}{ext}"
    out.write_bytes(raw)
    return f"/uploads/team_photos/{out.name}"


async def _save_project_team_photo(
    project_id: str, member_name: str, file: UploadFile,
) -> str:
    """Same as `_save_team_photo` but not tied to a slide — used for the
    pre-generation prefill endpoint.  Saved files are namespaced by project
    id so that the parallel writer can later look them up by name."""
    if not file.filename:
        raise HTTPException(status_code=400, detail="filename required")
    ext = Path(file.filename).suffix.lower()
    if ext not in _TEAM_PHOTO_ALLOWED_EXT:
        raise HTTPException(
            status_code=415,
            detail=f"unsupported photo type {ext}; allowed={sorted(_TEAM_PHOTO_ALLOWED_EXT)}",
        )
    raw = await file.read()
    if not raw:
        raise HTTPException(status_code=400, detail="empty file")
    if len(raw) > _TEAM_PHOTO_MAX_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"photo exceeds {_TEAM_PHOTO_MAX_BYTES // (1024*1024)}MB limit",
        )
    _TEAM_PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    digest = hashlib.sha256(raw).hexdigest()[:12]
    safe = _safe_name_part(member_name)
    out = _TEAM_PHOTO_DIR / f"{project_id}-prefill-{safe}-{digest}{ext}"
    out.write_bytes(raw)
    return f"/uploads/team_photos/{out.name}"


@router.post("/projects/{project_id}/team-prefill")
async def prefill_team_members(
    project_id: str,
    # Parallel arrays — the frontend submits `names[]`, `roles[]`, `files[]`.
    # Each index must line up; empty file slots are allowed (user can mix
    # uploaded and auto-scraped headshots).
    names: list[str] = Form(default=[]),
    roles: list[str] = Form(default=[]),
    credentials: list[str] = Form(default=[]),
    files: list[UploadFile] = File(default=[]),
    user: Optional[dict] = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(get_db),
):
    """Attach user-uploaded team photos + metadata to a project BEFORE the
    parallel writer runs.

    The writer reads `presentations.team_prefill` and, for each entry that
    has a `photo_url`, skips the person-image search and uses the uploaded
    image directly.  Entries without a photo still get auto-scraped.
    """
    await _load_owned_project(db, project_id, user, projection={"_id": 1, "user_id": 1})

    if len(names) > _MAX_TEAM_MEMBERS:
        raise HTTPException(
            status_code=400,
            detail=f"at most {_MAX_TEAM_MEMBERS} team members allowed",
        )

    members: list[dict[str, Any]] = []
    for i, raw_name in enumerate(names):
        name = (raw_name or "").strip()
        if not name:
            continue
        role = roles[i].strip() if i < len(roles) and roles[i] else ""
        creds = credentials[i].strip() if i < len(credentials) and credentials[i] else ""
        photo_url: str = ""
        upload = files[i] if i < len(files) else None
        if upload is not None and getattr(upload, "filename", ""):
            photo_url = await _save_project_team_photo(project_id, name, upload)
        members.append({
            "name": name[:80],
            "role": role[:80],
            "credentials": creds[:240],
            "photo_url": photo_url,
            "user_supplied_photo": bool(photo_url),
        })

    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"team_prefill": members, "team_prefill_updated_at": datetime.now(timezone.utc)}},
    )
    logger.info(
        "v4_team_prefill_saved",
        project_id=project_id,
        member_count=len(members),
        with_photos=sum(1 for m in members if m["photo_url"]),
    )
    return {"ok": True, "members": members, "count": len(members)}


@router.post("/projects/{project_id}/slides/{slide_no}/team-member")
async def upsert_team_member(
    project_id: str,
    slide_no: int,
    name: str = Form(..., max_length=80),
    role: Optional[str] = Form(default=None, max_length=80),
    bio: Optional[str] = Form(default=None, max_length=240),
    linkedin_url: Optional[str] = Form(default=None, max_length=400),
    photo_url: Optional[str] = Form(default=None, max_length=1000),
    member_index: Optional[int] = Form(default=None, ge=0, le=_MAX_TEAM_MEMBERS - 1),
    file: Optional[UploadFile] = File(default=None),
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Upsert a single team member on a slide.

    - If `member_index` is provided AND in range, replace that entry; else
      append (capped at `_MAX_TEAM_MEMBERS`).
    - Photo resolution order: uploaded `file` → provided `photo_url`
      (re-resolved to verify reachability) → search by name → SVG initials
      default avatar. Stock photos are NEVER used.
    """
    proj = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "mode": 1, "company_name": 1},
    )
    slide_doc = await db.slides.find_one({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
        "index": slide_no,
    })
    if not slide_doc:
        raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")

    clean_name = (name or "").strip()
    if not clean_name:
        raise HTTPException(status_code=400, detail="name required")

    final_photo_url: Optional[str] = None
    photo_source: Optional[str] = None
    is_default = False

    if file is not None:
        final_photo_url = await _save_team_photo(project_id, slide_no, clean_name, file)
        photo_source = "user_upload"
    elif photo_url and photo_url.strip():
        # Trust user-provided URL; light validation only.
        url = photo_url.strip()
        if not url.lower().startswith(("http://", "https://", "/uploads/")):
            raise HTTPException(status_code=422, detail="photo_url must be http(s) or /uploads path")
        final_photo_url = url
        photo_source = "user_url"
    else:
        # Auto-resolve via image_search for a real headshot.
        try:
            cand = await search_person_image(
                name=clean_name,
                role_hint=role,
                company=proj.get("company_name"),
                company_domain=None,
                timeout_s=8.0,
            )
            final_photo_url = cand.image_url
            photo_source = cand.source_domain
            is_default = cand.is_default_avatar
        except Exception as e:  # noqa: BLE001
            logger.warning("v4_editor.photo_resolve_failed", error=str(e))
            cand = make_default_candidate(clean_name)
            final_photo_url = cand.image_url
            photo_source = "default"
            is_default = True

    new_member = {
        "name": clean_name[:80],
        "role": (role or "").strip()[:80] or None,
        "bio": (bio or "").strip()[:240] or None,
        "linkedin_url": (linkedin_url or "").strip() or None,
        "photo_url": final_photo_url,
        "photo_source": photo_source,
        "photo_attribution": None,
        "is_default_avatar": is_default,
        "source": "user",
        "confidence": 1.0,
    }

    members = list(slide_doc.get("team_members") or [])
    if member_index is not None and 0 <= member_index < len(members):
        members[member_index] = new_member
    else:
        if len(members) >= _MAX_TEAM_MEMBERS:
            raise HTTPException(status_code=409, detail=f"max {_MAX_TEAM_MEMBERS} team members per slide")
        members.append(new_member)

    await _snapshot_slide(db, slide_doc, "team-member-upsert")
    new_version = int(slide_doc.get("version", 1)) + 1
    updated = await db.slides.find_one_and_update(
        {"_id": slide_doc["_id"]},
        {"$set": {
            "team_members": members,
            "requires_user_input": False,
            "user_input_kind": None,
            "user_input_reason": None,
            "version": new_version,
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    return {"ok": True, "slide": _slide_doc_to_dto(updated), "member": new_member}


@router.delete("/projects/{project_id}/slides/{slide_no}/team-member/{member_idx}")
async def delete_team_member(
    project_id: str,
    slide_no: int,
    member_idx: int,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    await _load_owned_project(db, project_id, user, projection={"user_id": 1, "mode": 1})
    slide_doc = await db.slides.find_one({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}],
        "index": slide_no,
    })
    if not slide_doc:
        raise HTTPException(status_code=404, detail=f"slide {slide_no} not found")
    members = list(slide_doc.get("team_members") or [])
    if not (0 <= member_idx < len(members)):
        raise HTTPException(status_code=404, detail="team member index out of range")

    await _snapshot_slide(db, slide_doc, "team-member-delete")
    members.pop(member_idx)
    requires_input = len(members) == 0 and (slide_doc.get("intent") or "").lower() == "team"
    new_version = int(slide_doc.get("version", 1)) + 1
    updated = await db.slides.find_one_and_update(
        {"_id": slide_doc["_id"]},
        {"$set": {
            "team_members": members,
            "requires_user_input": requires_input,
            "user_input_kind": "team_members" if requires_input else None,
            "user_input_reason": "team_members_unresolved" if requires_input else None,
            "version": new_version,
            "updated_at": datetime.now(timezone.utc),
        }},
        return_document=True,
    )
    return {"ok": True, "slide": _slide_doc_to_dto(updated)}


# ═══════════════════════════════════════════════════════════════════
# Phase 2 — Investor-Aware Variants (Task 8 / 9.1)
# ═══════════════════════════════════════════════════════════════════


@router.get("/projects/{project_id}/variants")
async def list_variants(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """List supported investor types + any persisted variants for this deck.

    Read-only and available to all owners; building a variant (POST) is the
    premium-gated action.
    """
    from app.services.v4.investor_variant_engine import INVESTOR_TYPES

    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    cursor = db.deck_variants.find({"project_id": project_id})
    docs = await cursor.to_list(length=50)
    built = {
        str(d.get("investor_type")): {
            "investor_type": d.get("investor_type"),
            "label": d.get("label"),
            "slide_order": d.get("slide_order") or [],
            "emphasis": d.get("emphasis") or {},
            "fact_refs": d.get("fact_refs") or [],
            "created_at": d.get("created_at"),
        }
        for d in docs
        if isinstance(d, dict)
    }
    return {
        "project_id": project_id,
        "supported_investor_types": list(INVESTOR_TYPES),
        "variants": built,
    }


@router.post("/projects/{project_id}/variants/{investor_type}")
async def build_investor_variant(
    project_id: str,
    investor_type: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Build (or rebuild) an investor-specific variant of the master deck.

    Backend-enforced premium gate (Req 19.1): investor variants beyond the
    master narrative are a premium capability. Derives the variant by
    reordering + re-emphasizing the master slides; never adds a new hard fact
    (Property 5). Persists to ``deck_variants`` and returns the variant.
    """
    from app.services.v4.investor_variant_engine import (
        INVESTOR_TYPES,
        build_variant,
    )
    from app.services.v4.fact_ledger import FactLedger

    if investor_type not in INVESTOR_TYPES:
        raise HTTPException(
            status_code=422,
            detail={
                "code": "unknown_investor_type",
                "message": f"investor_type must be one of {list(INVESTOR_TYPES)}",
            },
        )

    proj = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "mode": 1, "trust_data": 1},
    )
    # Premium gate — variants are a premium capability, enforced in the backend.
    if not _is_premium_user(user):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "variants_premium_only",
                "message": "Investor-specific deck variants require a premium subscription.",
            },
        )

    # Load master slides (ordered) + rebuild the Fact Ledger from trust_data.
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    if not slide_docs:
        raise HTTPException(
            status_code=409,
            detail={"code": "no_slides_yet", "message": "Deck has no slides to build a variant from."},
        )

    fact_ledger = None
    trust = proj.get("trust_data") or {}
    if isinstance(trust, dict) and isinstance(trust.get("fact_ledger"), dict):
        try:
            fact_ledger = FactLedger.from_doc(trust["fact_ledger"])
        except Exception:
            fact_ledger = None

    try:
        variant = build_variant(slide_docs, fact_ledger, investor_type)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail={"code": "variant_build_failed", "message": str(exc)})

    doc = variant.to_doc()
    doc["project_id"] = project_id
    await db.deck_variants.update_one(
        {"project_id": project_id, "investor_type": investor_type},
        {"$set": doc},
        upsert=True,
    )
    return {"ok": True, "project_id": project_id, "variant": variant.to_doc()}


# ═══════════════════════════════════════════════════════════════════
# Phase 3 — Narrative Stress-Test + Pre-Mortem (Tasks 10 / 11)
# ═══════════════════════════════════════════════════════════════════


@router.get("/projects/{project_id}/premortem")
async def get_premortem(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Return the stress-test + pre-mortem produced at generation time.

    Reads from the deck's persisted trust_data (set by the pipeline). Returns
    nulls for pre-Phase-3 decks; the frontend renders an empty state.
    """
    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "trust_data": 1}
    )
    trust = proj.get("trust_data") or {}
    return {
        "project_id": project_id,
        "stress_test": trust.get("stress_test") if isinstance(trust, dict) else None,
        "pre_mortem": trust.get("pre_mortem") if isinstance(trust, dict) else None,
    }


@router.post("/projects/{project_id}/premortem")
async def rebuild_premortem(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Regenerate the stress-test + pre-mortem from the deck's current slides.

    Deterministic + grounded in the Fact Ledger (rebuilt from trust_data). Owner
    only (enforced by _load_owned_project). Persists to ``deck_premortems`` and
    refreshes the deck's trust_data so the editor/export stay consistent.
    """
    from app.services.v4.fact_ledger import FactLedger
    from app.services.v4.narrative_stress_tester import stress_test_deck
    from app.services.v4.pre_mortem_generator import generate_pre_mortem
    from app.services.v4.parallel_writer import GeneratedSlide

    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "trust_data": 1}
    )
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    if not slide_docs:
        raise HTTPException(
            status_code=409,
            detail={"code": "no_slides_yet", "message": "Deck has no slides."},
        )

    # Reconstruct GeneratedSlide objects so the deterministic analyzers see
    # real attributes (intent, citations, bullets, stat_blocks, raw).
    slides = [GeneratedSlide(**{k: v for k, v in d.items() if k != "_id"}) for d in slide_docs]

    fact_ledger = None
    trust = proj.get("trust_data") or {}
    if isinstance(trust, dict) and isinstance(trust.get("fact_ledger"), dict):
        try:
            fact_ledger = FactLedger.from_doc(trust["fact_ledger"])
        except Exception:
            fact_ledger = None

    stress_report = stress_test_deck(slides, fact_ledger)
    premortem_report = generate_pre_mortem(slides, fact_ledger, stress_report)
    stress_doc = stress_report.to_dict()
    premortem_doc = premortem_report.to_dict()

    # Persist to the dedicated collection (design data model) + refresh trust_data.
    now = datetime.now(timezone.utc)
    await db.deck_premortems.update_one(
        {"project_id": project_id},
        {"$set": {
            "project_id": project_id,
            "stress_test": stress_doc,
            "pre_mortem": premortem_doc,
            "updated_at": now,
        }},
        upsert=True,
    )
    new_trust = dict(trust) if isinstance(trust, dict) else {}
    new_trust["stress_test"] = stress_doc
    new_trust["pre_mortem"] = premortem_doc
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"trust_data": new_trust, "updated_at": now}},
    )
    return {
        "ok": True,
        "project_id": project_id,
        "stress_test": stress_doc,
        "pre_mortem": premortem_doc,
    }


# ═══════════════════════════════════════════════════════════════════
# Phase 7 — Appendix Intelligence (Task 18 / 18.1) — premium-gated
# ═══════════════════════════════════════════════════════════════════


@router.get("/projects/{project_id}/appendix")
async def get_appendix(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Return the persisted appendix for a deck (or null if not built)."""
    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "appendix": 1}
    )
    return {"project_id": project_id, "appendix": proj.get("appendix")}


@router.post("/projects/{project_id}/appendix")
async def build_appendix_endpoint(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Build the post-meeting appendix (financial scenarios, cap-table, tech
    deep-dive, customer voice, diligence Q&A) from real inputs only.

    Backend-enforced premium gate (Req 13.5 / 19.1/19.2). Registers quantitative
    appendix claims into the deck's Fact Ledger (Req 13.4) and persists the
    appendix on the presentation document.
    """
    from app.services.v4.appendix_intelligence_engine import (
        build_appendix,
        register_claims_in_ledger,
    )
    from app.services.v4.fact_ledger import FactLedger
    from app.services.v4.parallel_writer import GeneratedSlide

    proj = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "mode": 1, "trust_data": 1, "v4_input": 1},
    )
    # Premium gate — appendix is a premium capability, enforced in the backend.
    if not _is_premium_user(user):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "appendix_premium_only",
                "message": "Appendix intelligence requires a premium subscription.",
            },
        )

    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    if not slide_docs:
        raise HTTPException(
            status_code=409,
            detail={"code": "no_slides_yet", "message": "Deck has no slides."},
        )
    slides = [GeneratedSlide(**{k: v for k, v in d.items() if k != "_id"}) for d in slide_docs]

    # Rebuild the Fact Ledger so appendix claims register into the real ledger.
    trust = proj.get("trust_data") or {}
    fact_ledger = None
    if isinstance(trust, dict) and isinstance(trust.get("fact_ledger"), dict):
        try:
            fact_ledger = FactLedger.from_doc(trust["fact_ledger"])
        except Exception:
            fact_ledger = None
    if fact_ledger is None:
        fact_ledger = FactLedger()

    # Recover the founder's structured input (financials / fundraising).
    structured_context: dict[str, Any] = {}
    try:
        from app.services.v4.structured_context import build_structured_context
        v4_input = proj.get("v4_input") or {}
        psi = v4_input.get("premium_structured_input") if isinstance(v4_input, dict) else None
        if psi:
            structured_context = build_structured_context(psi)
    except Exception:
        structured_context = {}

    pre_mortem = trust.get("pre_mortem") if isinstance(trust, dict) else None
    report = build_appendix(slides, fact_ledger, structured_context, pre_mortem=pre_mortem)

    # Register quantitative claims into the ledger + refresh trust_data.
    registered = register_claims_in_ledger(fact_ledger, report.quantitative_claims)
    now = datetime.now(timezone.utc)
    appendix_doc = report.to_dict()
    new_trust = dict(trust) if isinstance(trust, dict) else {}
    new_trust["fact_ledger"] = fact_ledger.to_doc()
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"appendix": appendix_doc, "trust_data": new_trust, "updated_at": now}},
    )
    return {
        "ok": True,
        "project_id": project_id,
        "appendix": appendix_doc,
        "claims_registered": registered,
    }


# ═══════════════════════════════════════════════════════════════════
# Phase 8 — Brand Extraction (Task 20)
# ═══════════════════════════════════════════════════════════════════


class _BrandExtractBody(BaseModel):
    url: str


@router.post("/projects/{project_id}/brand/extract")
async def extract_brand_from_url(
    project_id: str,
    body: _BrandExtractBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Extract a brand profile from a company website URL and stash it on the
    deck's design_profile so the next (re)generation inherits the palette.

    Degrades to a default profile on any failure (Req 14.5) — never errors out.
    """
    from app.services.v4.brand_extraction_service import extract_from_url

    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "design_profile": 1}
    )
    profile = extract_from_url(body.url)
    profile_doc = profile.to_dict()
    design_profile_patch = profile.to_design_profile()

    # Merge into the existing design_profile (do not clobber explicit user theme).
    existing_dp = proj.get("design_profile") or {}
    merged_dp = dict(existing_dp) if isinstance(existing_dp, dict) else {}
    if profile.source != "default":
        merged_brand = dict(merged_dp.get("brand") or {})
        merged_brand.update(design_profile_patch.get("brand") or {})
        merged_dp["brand"] = merged_brand
        merged_dp["brand_source"] = "url"
        merged_dp["user_provided"] = True

    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {
            "brand_profile": profile_doc,
            "design_profile": merged_dp,
            "updated_at": datetime.now(timezone.utc),
        }},
    )
    return {"ok": True, "project_id": project_id, "brand_profile": profile_doc}


# ═══════════════════════════════════════════════════════════════════
# TASK-2 — Deck Specification Audit (McKinsey pitch-deck QA)
# ═══════════════════════════════════════════════════════════════════


@router.get("/projects/{project_id}/deck-audit")
async def get_deck_audit(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Return the deck-spec compliance audit produced at generation time."""
    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "trust_data": 1}
    )
    trust = proj.get("trust_data") or {}
    return {
        "project_id": project_id,
        "deck_spec_audit": trust.get("deck_spec_audit") if isinstance(trust, dict) else None,
    }


@router.post("/projects/{project_id}/deck-audit")
async def rebuild_deck_audit(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Re-run the institutional pitch-deck audit on the deck's current slides.

    Verifies essential-slide coverage, headline assertions, banned language,
    one-message density, and evidence — against the live slides. Owner-scoped;
    deterministic; refreshes the persisted audit in trust_data.
    """
    from app.services.v4.deck_spec_auditor import audit_deck
    from app.services.v4.parallel_writer import GeneratedSlide

    proj = await _load_owned_project(
        db, project_id, user, projection={"user_id": 1, "trust_data": 1}
    )
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    if not slide_docs:
        raise HTTPException(
            status_code=409,
            detail={"code": "no_slides_yet", "message": "Deck has no slides to audit."},
        )
    slides = [GeneratedSlide(**{k: v for k, v in d.items() if k != "_id"}) for d in slide_docs]
    audit = audit_deck(slides).to_dict()

    trust = proj.get("trust_data") or {}
    new_trust = dict(trust) if isinstance(trust, dict) else {}
    new_trust["deck_spec_audit"] = audit
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": {"trust_data": new_trust, "updated_at": datetime.now(timezone.utc)}},
    )
    return {"ok": True, "project_id": project_id, "deck_spec_audit": audit}


# ═══════════════════════════════════════════════════════════════════
# Issue #9 — Export fidelity validation (pre-export audit)
# ═══════════════════════════════════════════════════════════════════


@router.get("/projects/{project_id}/export/validate")
async def validate_project_export(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Pre-export fidelity report: flags missing titles, empty slides,
    placeholder text, unresolvable images, unknown layouts, and reports
    font/branding presence — so the UI can warn before download (Issue #9)."""
    from app.services.v4.export_validator import validate_export

    proj = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "design_tokens": 1, "company_icon_url": 1},
    )
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    report = validate_export(
        slide_docs,
        design_tokens=proj.get("design_tokens"),
        company_icon_url=proj.get("company_icon_url"),
    )
    return {"project_id": project_id, **report.to_dict()}


# ═══════════════════════════════════════════════════════════════════
# Issue #8 — Design-rule auto-fix (safe mechanical corrections)
# ═══════════════════════════════════════════════════════════════════


@router.post("/projects/{project_id}/design-autofix")
async def design_autofix(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Apply safe design-rule fixes (trim/dedupe bullets, strip banned phrases +
    placeholders, collapse whitespace) across the deck and persist them.

    Deterministic and non-destructive — never fabricates copy and never blanks a
    field. Returns the list of fixes applied (Issue #8)."""
    from app.services.v4.design_rule_autofix import autofix_slide

    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    cursor = db.slides.find({
        "$or": [{"project_id": project_id}, {"presentation_id": project_id}]
    }).sort("index", 1)
    slide_docs = await cursor.to_list(length=200)
    if not slide_docs:
        raise HTTPException(
            status_code=409,
            detail={"code": "no_slides_yet", "message": "Deck has no slides to fix."},
        )

    all_fixes: list[dict[str, Any]] = []
    changed = 0
    now = datetime.now(timezone.utc)
    for doc in slide_docs:
        before = {k: doc.get(k) for k in ("headline", "subheadline", "body", "bullets")}
        fixes = autofix_slide(doc)
        if not fixes:
            continue
        changed += 1
        all_fixes.extend(f.to_dict() for f in fixes)
        await db.slides.update_one(
            {"_id": doc["_id"]},
            {"$set": {
                "headline": doc.get("headline", before["headline"]),
                "subheadline": doc.get("subheadline", before["subheadline"]),
                "body": doc.get("body", before["body"]),
                "bullets": doc.get("bullets", before["bullets"]),
                "version": int(doc.get("version", 1)) + 1,
                "updated_at": now,
            }},
        )
    return {"ok": True, "project_id": project_id, "slides_changed": changed, "fixes": all_fixes}
