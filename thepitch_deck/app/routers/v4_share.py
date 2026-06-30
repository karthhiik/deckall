"""V4 share-link and project-intel routes.

These endpoints back the V4 frontend share panel. They intentionally read
only persisted share-link and viewer-event data; empty analytics return
zero-signal payloads rather than generated placeholder numbers.
"""

from __future__ import annotations

import copy
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime, timezone
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from motor.motor_asyncio import AsyncIOMotorDatabase
from pydantic import BaseModel, Field

from app.config import settings
from app.core.public_urls import normalize_public_frontend_origin
from app.database import get_db
from app.dependencies import optional_auth
from app.routers.v4_editor import _load_owned_project, _slide_doc_to_dto, patch_slide, _SlidePatch, _is_premium_user, _can_use_premium_features
from app.services.v4.share_analytics import aggregate_share_analytics, compare_versions
from app.services.v4.share_service import (
    ACCESS_EDIT,
    ACCESS_VIEW,
    VERSION_LIVE_LATEST,
    VERSION_SNAPSHOT,
    VISIBILITY_PRIVATE,
    VISIBILITY_PUBLIC,
    ShareLink,
    ShareService,
)
from app.services.v4.visual_qa_gate import (
    VISUAL_QA_PROJECT_PROJECTION,
    assert_visual_qa_allows_release,
    build_visual_qa_manifest,
    persist_visual_qa_manifest,
)

router = APIRouter(prefix="/api/v4", tags=["V4 Share"])
_share_service = ShareService()


class _ShareCreateBody(BaseModel):
    visibility: str = Field(default=VISIBILITY_PUBLIC)
    access: str = Field(default=ACCESS_VIEW)
    allowed_emails: list[str] = Field(default_factory=list)
    allowed_usernames: list[str] = Field(default_factory=list)
    require_email: bool = False
    password: Optional[str] = None
    expires_in_days: Optional[int] = Field(default=None, ge=1, le=365)
    version_mode: str = Field(default=VERSION_LIVE_LATEST)
    snapshot_version: Optional[int] = Field(default=None, ge=1)
    viewer_note_enabled: bool = False
    viewer_note: Optional[str] = Field(default=None, max_length=1200)


class _SharePatchSlideBody(BaseModel):
    patch: dict[str, Any] = Field(default_factory=dict)
    password: Optional[str] = None
    viewer_email: Optional[str] = None
    viewer_username: Optional[str] = None


class _ShareRevokeBody(BaseModel):
    reason: str = Field(default="manual_revoke", max_length=200)


class _ViewerNoteBody(BaseModel):
    viewer_note_enabled: bool
    viewer_note: Optional[str] = Field(default=None, max_length=1200)


class _TrackEventBody(BaseModel):
    event_type: str = Field(..., min_length=1, max_length=80)
    slide_index: Optional[int] = Field(default=None, ge=0, le=300)
    dwell_ms: Optional[int] = Field(default=None, ge=0, le=24 * 60 * 60 * 1000)
    viewer_session_id: str = Field(..., min_length=1, max_length=160)
    viewer_email: Optional[str] = Field(default=None, max_length=240)
    viewer_name: Optional[str] = Field(default=None, max_length=240)
    viewer_username: Optional[str] = Field(default=None, max_length=160)
    viewer_user_id: Optional[str] = Field(default=None, max_length=160)
    viewer_user_agent: Optional[str] = Field(default=None, max_length=240)
    metadata: dict[str, Any] = Field(default_factory=dict)


def _dt(value: Any) -> str | None:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, str) and value:
        return value
    return None


def _share_from_doc(doc: dict[str, Any]) -> ShareLink:
    return ShareLink(
        share_id=str(doc.get("share_id") or doc.get("_id")),
        project_id=str(doc.get("project_id") or ""),
        created_at=doc.get("created_at") if isinstance(doc.get("created_at"), datetime) else datetime.now(timezone.utc),
        visibility=str(doc.get("visibility") or VISIBILITY_PUBLIC),
        access=str(doc.get("access") or ACCESS_VIEW),
        allowed_emails=list(doc.get("allowed_emails") or []),
        allowed_usernames=list(doc.get("allowed_usernames") or []),
        require_email=bool(doc.get("require_email", False)),
        password_hash=doc.get("password_hash"),
        expires_at=doc.get("expires_at"),
        is_active=bool(doc.get("is_active", True)),
        revoked_at=doc.get("revoked_at"),
        revoked_reason=doc.get("revoked_reason"),
        version_mode=str(doc.get("version_mode") or VERSION_LIVE_LATEST),
        snapshot_version=doc.get("snapshot_version"),
        viewer_note_enabled=bool(doc.get("viewer_note_enabled", False)),
        viewer_note=doc.get("viewer_note"),
        view_count=int(doc.get("view_count") or 0),
        last_viewed_at=doc.get("last_viewed_at"),
        last_viewed_by=doc.get("last_viewed_by"),
    )


def _share_to_doc(link: ShareLink) -> dict[str, Any]:
    doc = asdict(link)
    doc["_id"] = link.share_id
    doc["share_id"] = link.share_id
    return doc


def _share_summary(doc: dict[str, Any]) -> dict[str, Any]:
    return {
        "share_id": str(doc.get("share_id") or doc.get("_id")),
        "project_id": str(doc.get("project_id") or ""),
        "visibility": doc.get("visibility") or VISIBILITY_PUBLIC,
        "access": doc.get("access") or ACCESS_VIEW,
        "expires_at": _dt(doc.get("expires_at")),
        "version_mode": doc.get("version_mode") or VERSION_LIVE_LATEST,
        "snapshot_version": doc.get("snapshot_version"),
        "view_count": int(doc.get("view_count") or 0),
        "last_viewed_at": _dt(doc.get("last_viewed_at")),
        "is_active": bool(doc.get("is_active", True)),
        "has_password": bool(doc.get("password_hash")),
        "require_email": bool(doc.get("require_email", False)),
        "viewer_note_enabled": bool(doc.get("viewer_note_enabled", False)),
        "viewer_note": doc.get("viewer_note"),
        "allowed_emails": list(doc.get("allowed_emails") or []),
        "allowed_usernames": list(doc.get("allowed_usernames") or []),
        "revoked_reason": doc.get("revoked_reason"),
        "visual_qa_manifest": copy.deepcopy(doc.get("visual_qa_manifest")),
    }


def _viewer_identity(user: dict | None, *, email: str | None = None, name: str | None = None, username: str | None = None) -> dict[str, Any]:
    return {
        "user_id": (user or {}).get("user_id") or (user or {}).get("sub"),
        "email": email or (user or {}).get("email"),
        "name": name or (user or {}).get("name"),
        "username": username or (user or {}).get("username"),
        "authenticated": bool(user),
    }


def _share_base_url() -> str:
    return normalize_public_frontend_origin(settings.PUBLIC_FRONTEND_URL)


async def _load_share(db: AsyncIOMotorDatabase, share_id: str) -> dict[str, Any]:
    doc = await db.share_links.find_one({"_id": share_id})
    if not doc:
        raise HTTPException(status_code=404, detail="share link not found")
    return doc


async def _load_shared_project(db: AsyncIOMotorDatabase, link_doc: dict[str, Any]) -> dict[str, Any]:
    if link_doc.get("version_mode") == VERSION_SNAPSHOT and isinstance(link_doc.get("snapshot_presentation"), dict):
        return copy.deepcopy(link_doc["snapshot_presentation"])
    project = await db.presentations.find_one({"_id": link_doc.get("project_id")})
    if not project:
        raise HTTPException(status_code=404, detail="shared project not found")
    return project


async def _share_analytics_payload(db: AsyncIOMotorDatabase, share_id: str, total_slides: int) -> dict[str, Any]:
    events = await db.share_view_events.find({"share_id": share_id}).sort("occurred_at", 1).to_list(length=5000)
    return aggregate_share_analytics(events=events, total_slides=max(1, total_slides))


@router.post("/projects/{project_id}/share")
async def create_project_share(
    project_id: str,
    body: _ShareCreateBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_owned_project(
        db,
        project_id,
        user,
        projection={
            "user_id": 1,
            "title": 1,
            "mode": 1,
            "payment": 1,
            "company_name": 1,
            "compiled_slides": 1,
            "design_tokens": 1,
            "slide_count": 1,
            **VISUAL_QA_PROJECT_PROJECTION,
        },
    )
    # Issue #10: shareable links are a PREMIUM capability — backend-enforced
    # (not just hidden in the UI). Premium = premium role OR a server-verified
    # premium entitlement on this deck (Plan gate G4 — never a client-set field),
    # mirroring the generation-time gate so a premium deck the user was allowed to
    # create is one they can share.
    if not _can_use_premium_features(user, project):
        raise HTTPException(
            status_code=403,
            detail={
                "code": "share_premium_only",
                "message": "Shareable links are a premium feature. Upgrade to share and track your deck.",
            },
        )
    assert_visual_qa_allows_release(project)
    try:
        link = _share_service.create_share_link(
            project_id=project_id,
            visibility=body.visibility,
            access=body.access,
            allowed_emails=body.allowed_emails,
            allowed_usernames=body.allowed_usernames,
            require_email=body.require_email,
            password=body.password,
            expires_in_days=body.expires_in_days,
            version_mode=body.version_mode,
            snapshot_version=body.snapshot_version,
            viewer_note_enabled=body.viewer_note_enabled,
            viewer_note=body.viewer_note,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    doc = _share_to_doc(link)
    visual_manifest = build_visual_qa_manifest(
        project,
        action="share",
        share_id=link.share_id,
    )
    doc["visual_qa_manifest"] = visual_manifest
    if link.version_mode == VERSION_SNAPSHOT:
        doc["snapshot_presentation"] = {
            "title": project.get("title"),
            "mode": project.get("mode"),
            "company_name": project.get("company_name"),
            "compiled_slides": copy.deepcopy(project.get("compiled_slides") or []),
            "design_tokens": copy.deepcopy(project.get("design_tokens") or {}),
            "slide_count": int(project.get("slide_count") or len(project.get("compiled_slides") or [])),
            "visual_qa_manifest": copy.deepcopy(visual_manifest),
        }
    await db.share_links.insert_one(doc)
    await persist_visual_qa_manifest(db, project_id, visual_manifest, action="share")
    share_url = _share_service.get_share_url(
        link.share_id,
        base_url=_share_base_url(),
    )
    return {
        "ok": True,
        "share_id": link.share_id,
        "share_url": share_url,
        "link": _share_summary(doc),
    }


@router.get("/projects/{project_id}/shares")
async def list_project_shares(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    docs = await db.share_links.find({"project_id": project_id}).sort("created_at", -1).to_list(length=200)
    return {"ok": True, "links": [_share_summary(doc) for doc in docs]}


@router.get("/share/{share_id}")
async def fetch_shared_deck(
    share_id: str,
    password: Optional[str] = None,
    viewer_email: Optional[str] = None,
    viewer_name: Optional[str] = None,
    viewer_username: Optional[str] = None,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    link = _share_from_doc(link_doc)
    allowed, reason = _share_service.authorize_viewer(
        link,
        password=password,
        viewer_email=viewer_email or (user or {}).get("email"),
        viewer_username=viewer_username or (user or {}).get("username"),
    )
    if not allowed:
        raise HTTPException(status_code=403, detail=reason)
    project = await _load_shared_project(db, link_doc)
    updated = _share_service.increment_view_count(link, viewer_email=viewer_email or (user or {}).get("email"))
    await db.share_links.update_one(
        {"_id": share_id},
        {"$set": {
            "view_count": updated.view_count,
            "last_viewed_at": updated.last_viewed_at,
            "last_viewed_by": updated.last_viewed_by,
        }},
    )
    return {
        "share_id": share_id,
        "project_id": link.project_id,
        "settings": {
            "visibility": link.visibility,
            "access": link.access,
            "expires_at": _dt(link.expires_at),
            "version_mode": link.version_mode,
            "snapshot_version": link.snapshot_version,
            "is_active": link.is_active,
            "has_password": bool(link.password_hash),
            "require_email": link.require_email,
            "viewer_note_enabled": link.viewer_note_enabled,
            "viewer_note": link.viewer_note,
            "visual_qa_manifest": copy.deepcopy(link_doc.get("visual_qa_manifest")),
        },
        "viewer": _viewer_identity(user, email=viewer_email, name=viewer_name, username=viewer_username),
        "presentation": {
            "title": project.get("title"),
            "mode": project.get("mode"),
            "company_name": project.get("company_name"),
            "compiled_slides": project.get("compiled_slides") or [],
            "design_tokens": project.get("design_tokens") or {},
            "slide_count": int(project.get("slide_count") or len(project.get("compiled_slides") or [])),
            "visual_qa_manifest": copy.deepcopy(link_doc.get("visual_qa_manifest") or project.get("visual_qa_manifest")),
        },
        "view_count": updated.view_count,
    }


@router.patch("/share/{share_id}/slides/{slide_no}")
async def patch_shared_slide(
    share_id: str,
    slide_no: int,
    body: _SharePatchSlideBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    link = _share_from_doc(link_doc)
    allowed, reason = _share_service.authorize_editor(
        link,
        password=body.password,
        viewer_email=body.viewer_email or (user or {}).get("email"),
        viewer_username=body.viewer_username or (user or {}).get("username"),
    )
    if not allowed:
        raise HTTPException(status_code=403, detail=reason)
    project = await db.presentations.find_one({"_id": link.project_id}, {"user_id": 1})
    if not project:
        raise HTTPException(status_code=404, detail="shared project not found")
    owner_user = {"user_id": project.get("user_id") or "dev-test-user", "role": "premium"}
    applied = await patch_slide(link.project_id, slide_no, _SlidePatch(**body.patch), owner_user, db)
    return {"ok": True, "share_id": share_id, "slide": applied.get("slide")}


@router.post("/share/{share_id}/revoke")
async def revoke_share(
    share_id: str,
    body: _ShareRevokeBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    await _load_owned_project(db, str(link_doc.get("project_id")), user, projection={"user_id": 1})
    link = _share_service.revoke(_share_from_doc(link_doc), reason=body.reason)
    await db.share_links.update_one(
        {"_id": share_id},
        {"$set": {
            "is_active": link.is_active,
            "revoked_at": link.revoked_at,
            "revoked_reason": link.revoked_reason,
        }},
    )
    return {"ok": True, "share_id": share_id}


@router.patch("/share/{share_id}/viewer-note")
async def update_viewer_note(
    share_id: str,
    body: _ViewerNoteBody,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    await _load_owned_project(db, str(link_doc.get("project_id")), user, projection={"user_id": 1})
    note = body.viewer_note.strip() if body.viewer_note and body.viewer_note.strip() else None
    update = {
        "viewer_note_enabled": bool(body.viewer_note_enabled and note),
        "viewer_note": note,
    }
    await db.share_links.update_one({"_id": share_id}, {"$set": update})
    return {"ok": True, "share_id": share_id, "settings": update}


@router.post("/share/{share_id}/track")
async def track_share_event(
    share_id: str,
    body: _TrackEventBody,
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    if not _share_service.is_share_valid(_share_from_doc(link_doc)):
        raise HTTPException(status_code=403, detail="share_inactive_or_expired")
    doc = body.model_dump()
    doc.update({
        "share_id": share_id,
        "project_id": str(link_doc.get("project_id")),
        "occurred_at": datetime.now(timezone.utc),
    })
    await db.share_view_events.insert_one(doc)

    # ── Viewer Intelligence: evaluate notification triggers ──
    # Check if this event should notify the founder (VC firm viewing,
    # return visit, high completion, download, velocity spike, etc.)
    notifications: list[dict[str, Any]] = []
    try:
        from app.services.v4.viewer_intelligence import (
            evaluate_notification_triggers,
            classify_reading_pattern,
        )
        # Load recent sessions for context (return visit / velocity detection)
        recent_sessions = await db.share_view_events.find(
            {"share_id": share_id, "event_type": "view_start"},
            {"viewer_session_id": 1, "viewer_email": 1, "occurred_at": 1},
        ).sort("occurred_at", -1).to_list(length=100)
        session_summaries = [
            {
                "session_id": str(s.get("viewer_session_id", "")),
                "viewer_email": s.get("viewer_email"),
                "last_event_at": s.get("occurred_at").isoformat() if isinstance(s.get("occurred_at"), datetime) else None,
            }
            for s in recent_sessions
        ]
        
        project = await db.presentations.find_one(
            {"_id": str(link_doc.get("project_id"))},
            {"slide_count": 1},
        )
        total_slides = int((project or {}).get("slide_count", 10) or 10)
        
        triggers = evaluate_notification_triggers(
            event_type=body.event_type,
            viewer_email=body.viewer_email,
            viewer_session_id=body.viewer_session_id,
            dwell_ms=body.dwell_ms or 0,
            slide_index=body.slide_index or 0,
            total_slides=total_slides,
            existing_sessions=session_summaries,
            occurred_at=datetime.now(timezone.utc),
        )
        
        # Persist notifications for the founder's dashboard
        for trigger in triggers:
            notification_doc = {
                "share_id": share_id,
                "project_id": str(link_doc.get("project_id")),
                "user_id": str(link_doc.get("user_id") or link_doc.get("owner_id") or ""),
                "trigger": trigger.to_dict(),
                "read": False,
                "created_at": datetime.now(timezone.utc),
            }
            await db.viewer_notifications.insert_one(notification_doc)
            notifications.append(trigger.to_dict())
        
        # Publish to Redis for real-time push (if connected)
        if triggers:
            try:
                from app.utils.rate_limiter import get_redis
                r = await get_redis()
                if r:
                    import json as _json
                    project_id = str(link_doc.get("project_id"))
                    for trigger in triggers:
                        await r.publish(
                            f"notifications:{project_id}",
                            _json.dumps(trigger.to_dict(), default=str),
                        )
            except Exception:
                pass  # Real-time push is best-effort
    except Exception:
        pass  # Notification system never blocks event tracking

    return {"ok": True, "notifications": notifications}


@router.get("/share/{share_id}/analytics")
async def fetch_share_analytics(
    share_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    link_doc = await _load_share(db, share_id)
    project = await _load_owned_project(db, str(link_doc.get("project_id")), user, projection={"user_id": 1, "slide_count": 1, "compiled_slides": 1, "payment": 1})
    # Issue #10/#11: viewer analytics are premium-only (owner must be premium).
    if not _can_use_premium_features(user, project):
        raise HTTPException(
            status_code=403,
            detail={"code": "analytics_premium_only", "message": "Share analytics is a premium feature."},
        )
    total_slides = int(project.get("slide_count") or len(project.get("compiled_slides") or []) or 1)
    payload = await _share_analytics_payload(db, share_id, total_slides)
    return {"share_id": share_id, "project_id": str(link_doc.get("project_id")), **payload}


@router.get("/projects/{project_id}/intel")
async def fetch_project_intel(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    project = await _load_owned_project(db, project_id, user, projection={"user_id": 1, "slide_count": 1, "compiled_slides": 1, "payment": 1})
    if not _can_use_premium_features(user, project):
        raise HTTPException(
            status_code=403,
            detail={"code": "intel_premium_only", "message": "Presentation intelligence is a premium feature."},
        )
    total_slides = int(project.get("slide_count") or len(project.get("compiled_slides") or []) or 1)
    links = await db.share_links.find({"project_id": project_id}).sort("created_at", -1).to_list(length=200)
    all_events = await db.share_view_events.find({"project_id": project_id}).sort("occurred_at", 1).to_list(length=10000)
    totals = aggregate_share_analytics(events=all_events, total_slides=max(1, total_slides))
    per_link: dict[str, Any] = {}
    for link in links:
        sid = str(link.get("share_id") or link.get("_id"))
        per_link[sid] = await _share_analytics_payload(db, sid, total_slides)
    return {
        "ok": True,
        "project_id": project_id,
        "totals": totals,
        "share_links": [_share_summary(doc) for doc in links],
        "per_link": per_link,
        "version_comparison": compare_versions(version_results=per_link),
    }


@router.post("/projects/{project_id}/intel/ai-actions")
async def fetch_project_intel_ai_actions(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    intel = await fetch_project_intel(project_id, user, db)
    actions = intel.get("totals", {}).get("action_insights", [])
    return {
        "ok": True,
        "available": bool(actions),
        "model": None,
        "reason": "Derived from persisted share analytics; no LLM call is needed.",
        "recommendations": [
            {
                "title": item.get("question"),
                "action": item.get("action"),
                "evidence": str(item.get("evidence") or {}),
            }
            for item in actions
        ],
    }


# ═══════════════════════════════════════════════════════════════════
# VIEWER INTELLIGENCE ENDPOINTS
# ═══════════════════════════════════════════════════════════════════

@router.get("/projects/{project_id}/notifications")
async def fetch_project_notifications(
    project_id: str,
    unread_only: bool = False,
    limit: int = 50,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Fetch founder notifications for a project (viewer events, return visits, etc.)."""
    await _load_owned_project(db, project_id, user, projection={"user_id": 1, "payment": 1})
    query: dict[str, Any] = {"project_id": project_id}
    if unread_only:
        query["read"] = False
    docs = await db.viewer_notifications.find(query).sort("created_at", -1).to_list(length=limit)
    notifications = []
    for doc in docs:
        notifications.append({
            "id": str(doc.get("_id")),
            "trigger": doc.get("trigger"),
            "read": bool(doc.get("read")),
            "created_at": doc.get("created_at").isoformat() if isinstance(doc.get("created_at"), datetime) else None,
        })
    unread_count = await db.viewer_notifications.count_documents({"project_id": project_id, "read": False})
    return {"ok": True, "notifications": notifications, "unread_count": unread_count}


@router.post("/projects/{project_id}/notifications/mark-read")
async def mark_notifications_read(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Mark all notifications as read for a project."""
    await _load_owned_project(db, project_id, user, projection={"user_id": 1})
    result = await db.viewer_notifications.update_many(
        {"project_id": project_id, "read": False},
        {"$set": {"read": True, "read_at": datetime.now(timezone.utc)}},
    )
    return {"ok": True, "marked_read": result.modified_count}


@router.get("/projects/{project_id}/viewer-intelligence")
async def fetch_viewer_intelligence(
    project_id: str,
    user: dict | None = Depends(optional_auth),
    db: AsyncIOMotorDatabase = Depends(lambda: get_db()),
) -> dict[str, Any]:
    """Advanced viewer intelligence — reading patterns, forwarding, velocity, time analysis."""
    project = await _load_owned_project(
        db, project_id, user,
        projection={"user_id": 1, "slide_count": 1, "compiled_slides": 1, "payment": 1},
    )
    if not _can_use_premium_features(user, project):
        raise HTTPException(
            status_code=403,
            detail={"code": "intelligence_premium_only", "message": "Viewer intelligence is a premium feature."},
        )
    
    total_slides = int(project.get("slide_count") or len(project.get("compiled_slides") or []) or 1)
    
    # Load all events for this project
    all_events = await db.share_view_events.find(
        {"project_id": project_id}
    ).sort("occurred_at", 1).to_list(length=10000)
    
    # Load session summaries
    from app.services.v4.viewer_intelligence import (
        classify_reading_pattern,
        detect_forwarding,
        compute_engagement_velocity,
        analyze_viewing_times,
    )
    
    # Build session map
    sessions: dict[str, dict[str, Any]] = {}
    for ev in all_events:
        sid = str(ev.get("viewer_session_id") or "anonymous")
        if sid not in sessions:
            sessions[sid] = {
                "session_id": sid,
                "viewer_email": None,
                "dwell_ms": 0,
                "slides_viewed": 0,
                "events_count": 0,
                "completed": False,
                "last_event_at": None,
            }
        s = sessions[sid]
        s["events_count"] += 1
        s["dwell_ms"] += int(ev.get("dwell_ms") or 0)
        if ev.get("event_type") == "slide_advance":
            s["slides_viewed"] += 1
        if ev.get("event_type") == "completed":
            s["completed"] = True
        if ev.get("viewer_email"):
            s["viewer_email"] = ev["viewer_email"]
        occ = ev.get("occurred_at")
        if isinstance(occ, datetime):
            s["last_event_at"] = occ.isoformat()
    
    # Classify reading patterns
    session_list = list(sessions.values())
    reading_patterns: list[dict[str, Any]] = []
    
    # Detect return visits
    email_visit_counts: dict[str, int] = defaultdict(int)
    for s in session_list:
        email = s.get("viewer_email")
        if email:
            email_visit_counts[email] += 1
    
    for s in session_list:
        email = s.get("viewer_email")
        is_return = email_visit_counts.get(email, 0) > 1 if email else False
        pattern = classify_reading_pattern(
            dwell_ms=s["dwell_ms"],
            slides_viewed=s["slides_viewed"],
            total_slides=total_slides,
            events_count=s["events_count"],
            completed=s["completed"],
            is_return_visit=is_return,
        )
        reading_patterns.append({
            "session_id": s["session_id"],
            "viewer_email": s.get("viewer_email"),
            "pattern": pattern.pattern,
            "confidence": pattern.confidence,
            "description": pattern.description,
            "signal_strength": pattern.signal_strength,
            "dwell_seconds": round(s["dwell_ms"] / 1000, 1),
            "slides_viewed": s["slides_viewed"],
            "completed": s["completed"],
        })
    
    # Detect forwarding
    forwards = detect_forwarding(session_list)
    
    # Engagement velocity
    velocity = compute_engagement_velocity(session_list)
    
    # Time-of-day analysis
    time_analysis = analyze_viewing_times(session_list)
    
    # Pattern summary
    pattern_counts: dict[str, int] = defaultdict(int)
    for rp in reading_patterns:
        pattern_counts[rp["pattern"]] += 1
    
    signal_counts: dict[str, int] = defaultdict(int)
    for rp in reading_patterns:
        signal_counts[rp["signal_strength"]] += 1
    
    return {
        "ok": True,
        "project_id": project_id,
        "total_sessions": len(session_list),
        "reading_patterns": {
            "sessions": reading_patterns[:50],
            "pattern_distribution": dict(pattern_counts),
            "signal_distribution": dict(signal_counts),
        },
        "forwarding": {
            "detected": len(forwards) > 0,
            "forwards": forwards,
        },
        "velocity": velocity,
        "viewing_times": time_analysis,
        "return_visitors": [
            {"email": email, "visit_count": count}
            for email, count in sorted(email_visit_counts.items(), key=lambda x: x[1], reverse=True)
            if count >= 2
        ],
    }
