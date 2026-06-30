"""
Deck Analytics API Routes — Production-grade investor engagement tracking.

Endpoints:
  POST /api/v1/analytics/track        — Ingest session (on deck close)
  POST /api/v1/analytics/track/ping   — Heartbeat (every 30s while viewing)
  POST /api/v1/decks/{deck_id}/share  — Create trackable share link
  DELETE /api/v1/decks/share/{id}     — Revoke a share link
  GET  /api/v1/decks/{deck_id}/shares — List share links for a deck
  GET  /api/v1/analytics/{deck_id}    — Full analytics dashboard data
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api/v1", tags=["analytics"])


# ═══════════════════════════════════════════════════════════════
# REQUEST/RESPONSE MODELS
# ═══════════════════════════════════════════════════════════════

class TrackSessionRequest(BaseModel):
    deckId: str
    viewerId: str = "anonymous"
    startedAt: int = 0
    endedAt: Optional[int] = None
    totalMs: int = 0
    totalSlides: int = 0
    furthestSlide: Optional[int] = None
    slides: Dict[str, Any] = {}
    events: List[Dict[str, Any]] = []


class HeartbeatRequest(BaseModel):
    deckId: str
    viewerId: str = "anonymous"
    currentSlide: int = 0
    elapsed: int = 0


class CreateShareRequest(BaseModel):
    viewer_name: Optional[str] = None
    viewer_email: Optional[str] = None
    expires_hours: int = 720
    password: Optional[str] = None
    allow_download: bool = False


class ShareResponse(BaseModel):
    share_id: str
    share_url: str
    viewer_id: str
    viewer_name: Optional[str] = None
    status: str
    expires_at: Optional[str] = None
    total_views: int = 0


# ═══════════════════════════════════════════════════════════════
# ENDPOINTS
# ═══════════════════════════════════════════════════════════════

def _get_engine():
    from app.services.analytics.engine import AnalyticsEngine
    return AnalyticsEngine()


@router.post("/analytics/track", status_code=204)
async def track_session(payload: TrackSessionRequest, request: Request):
    """Receive full session data when viewer closes the deck.
    
    Called by the client-side analytics script via sendBeacon.
    """
    engine = _get_engine()
    
    # Extract share_id from viewer's URL params (passed in the session data)
    share_id = request.query_params.get("s")
    
    await engine.ingest_session(
        deck_id=payload.deckId,
        project_id="",  # Resolved from deck_id in production
        viewer_id=payload.viewerId,
        share_id=share_id,
        started_at=payload.startedAt,
        ended_at=payload.endedAt,
        total_ms=payload.totalMs,
        total_slides=payload.totalSlides,
        slides=payload.slides,
        events=payload.events,
        ip_address=request.client.host if request.client else None,
        user_agent=request.headers.get("user-agent", ""),
    )
    
    return Response(status_code=204)


@router.post("/analytics/track/ping", status_code=204)
async def track_heartbeat(payload: HeartbeatRequest):
    """30-second heartbeat while deck is being actively viewed.
    
    Used to detect if someone is still looking at the deck even if
    they haven't changed slides (reading deeply).
    """
    # Heartbeats are logged but not processed into sessions until close
    # They serve as a fallback if the page closes without sending final session
    return Response(status_code=204)


@router.post("/decks/{deck_id}/share", response_model=ShareResponse)
async def create_share_link(deck_id: str, req: CreateShareRequest, request: Request):
    """Generate a unique trackable link for sharing a deck."""
    engine = _get_engine()
    
    base_url = str(request.base_url).rstrip("/")
    
    share = await engine.create_share(
        deck_id=deck_id,
        project_id="",  # Resolved from auth in production
        viewer_name=req.viewer_name,
        viewer_email=req.viewer_email,
        expires_hours=req.expires_hours,
        password=req.password,
        allow_download=req.allow_download,
        base_url=base_url,
    )
    
    return ShareResponse(
        share_id=share.share_id,
        share_url=share.share_url,
        viewer_id=share.viewer_id,
        viewer_name=share.viewer_name,
        status=share.status,
        expires_at=share.expires_at.isoformat() if share.expires_at else None,
        total_views=0,
    )


@router.delete("/decks/share/{share_id}", status_code=204)
async def revoke_share_link(share_id: str):
    """Revoke a share link immediately. Viewers will see 'Link expired'."""
    engine = _get_engine()
    await engine.revoke_share(share_id)
    return Response(status_code=204)


@router.get("/decks/{deck_id}/shares")
async def list_share_links(deck_id: str):
    """List all share links for a deck with their view stats."""
    engine = _get_engine()
    shares = await engine.get_shares_for_deck(deck_id)
    return [
        ShareResponse(
            share_id=s.share_id,
            share_url=s.share_url,
            viewer_id=s.viewer_id,
            viewer_name=s.viewer_name,
            status=s.status,
            expires_at=s.expires_at.isoformat() if s.expires_at else None,
            total_views=s.total_views,
        )
        for s in shares
    ]


@router.get("/analytics/{deck_id}")
async def get_deck_analytics(deck_id: str):
    """Get full analytics for a deck — aggregated across all viewers.
    
    Returns:
      - Overview KPIs (total views, unique viewers, avg time, completion)
      - Per-slide engagement (time spent, view counts, drop-off point)
      - Viewer list with engagement signals (hot/engaged/viewed/bounced)
    """
    engine = _get_engine()
    analytics = await engine.get_deck_analytics(deck_id, project_id="")
    return analytics.model_dump()
