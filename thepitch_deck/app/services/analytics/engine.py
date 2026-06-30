"""
Analytics Engine — Core business logic for deck tracking.

Handles:
  - Session ingestion + deduplication
  - Engagement signal computation
  - Share link lifecycle (create, expire, revoke)
  - Aggregation + caching
  - Notification triggers
"""

from __future__ import annotations

import hashlib
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

import structlog

from app.services.analytics.models import (
    DeckAnalytics,
    DeckSession,
    DeckShare,
    EngagementSignal,
    ShareStatus,
    SlideEvent,
    ViewerAnalytics,
)

logger = structlog.get_logger(__name__)

# Session merge window — if same viewer has a session within this window,
# it's the same visit (they refreshed, lost connection, etc.)
SESSION_MERGE_WINDOW_MS = 30 * 60 * 1000  # 30 minutes

# Engagement thresholds
BOUNCE_THRESHOLD_MS = 10_000       # Less than 10s = bounce
ENGAGED_MIN_MS = 120_000           # 2 minutes minimum for "engaged"
HOT_MIN_MS = 180_000              # 3 minutes minimum for "hot"
HOT_MIN_VISITS = 2                 # At least 2 visits for "hot"
ENGAGED_MIN_COMPLETION = 75.0      # 75% slides viewed for "engaged"
HOT_MIN_COMPLETION = 100.0         # Must view all slides for "hot"


class AnalyticsEngine:
    """Core analytics engine. Operates on MongoDB collections."""
    
    def __init__(self, db=None):
        """Initialize with MongoDB database instance."""
        self._db = db
    
    @property
    def db(self):
        if self._db is None:
            from app.database import get_db
            self._db = get_db()
        return self._db
    
    @property
    def shares_col(self):
        return self.db["deck_shares"]
    
    @property
    def sessions_col(self):
        return self.db["deck_sessions"]
    
    @property
    def analytics_col(self):
        return self.db["deck_analytics_cache"]
    
    # ═══════════════════════════════════════════════════════════
    # SHARE LINK MANAGEMENT
    # ═══════════════════════════════════════════════════════════
    
    async def create_share(
        self,
        deck_id: str,
        project_id: str,
        viewer_name: Optional[str] = None,
        viewer_email: Optional[str] = None,
        expires_hours: int = 720,
        password: Optional[str] = None,
        allow_download: bool = False,
        base_url: str = "https://app.barise.ai",
    ) -> DeckShare:
        """Create a new trackable share link."""
        share_id = uuid.uuid4().hex[:8]
        viewer_id = self._make_viewer_id(viewer_name, share_id)
        
        share_url = f"{base_url}/deck/{deck_id}?v={viewer_id}&s={share_id}"
        
        expires_at = datetime.now(timezone.utc) + timedelta(hours=expires_hours)
        
        share = DeckShare(
            share_id=share_id,
            deck_id=deck_id,
            project_id=project_id,
            viewer_id=viewer_id,
            viewer_name=viewer_name,
            viewer_email=viewer_email,
            share_url=share_url,
            status=ShareStatus.ACTIVE,
            password=password,
            allow_download=allow_download,
            expires_at=expires_at,
        )
        
        await self.shares_col.insert_one(share.model_dump())
        
        logger.info("share_created", share_id=share_id, deck_id=deck_id, viewer=viewer_name)
        return share
    
    async def revoke_share(self, share_id: str) -> bool:
        """Revoke a share link immediately."""
        result = await self.shares_col.update_one(
            {"share_id": share_id},
            {"$set": {"status": ShareStatus.REVOKED, "revoked_at": datetime.now(timezone.utc)}},
        )
        return result.modified_count > 0
    
    async def validate_share(self, share_id: str, password: Optional[str] = None) -> Optional[DeckShare]:
        """Validate a share link is active and not expired."""
        doc = await self.shares_col.find_one({"share_id": share_id})
        if not doc:
            return None
        
        share = DeckShare(**doc)
        
        # Check status
        if share.status != ShareStatus.ACTIVE:
            return None
        
        # Check expiry
        if share.expires_at and datetime.now(timezone.utc) > share.expires_at:
            await self.shares_col.update_one(
                {"share_id": share_id},
                {"$set": {"status": ShareStatus.EXPIRED}},
            )
            return None
        
        # Check password
        if share.password and share.password != password:
            return None
        
        return share
    
    async def get_shares_for_deck(self, deck_id: str) -> List[DeckShare]:
        """Get all share links for a deck."""
        cursor = self.shares_col.find({"deck_id": deck_id}).sort("created_at", -1)
        docs = await cursor.to_list(length=100)
        return [DeckShare(**d) for d in docs]
    
    # ═══════════════════════════════════════════════════════════
    # SESSION INGESTION
    # ═══════════════════════════════════════════════════════════
    
    async def ingest_session(
        self,
        deck_id: str,
        project_id: str,
        viewer_id: str,
        share_id: Optional[str] = None,
        started_at: int = 0,
        ended_at: Optional[int] = None,
        total_ms: int = 0,
        total_slides: int = 0,
        slides: Dict[str, Any] = None,
        events: List[Dict] = None,
        ip_address: Optional[str] = None,
        user_agent: str = "",
    ) -> DeckSession:
        """Ingest a raw session from the client-side tracker.
        
        Handles:
          1. Building the session object
          2. Deduplication check (merge if within window)
          3. Updating share link stats
          4. Triggering aggregation refresh
          5. Checking if notification should fire
        """
        slides = slides or {}
        events = events or []
        
        # Build session
        session_id = uuid.uuid4().hex[:12]
        fingerprint = self._compute_fingerprint(viewer_id, user_agent, ip_address)
        
        # Calculate engagement metrics
        slides_viewed = len(slides)
        furthest = max((int(k) for k in slides.keys()), default=0) if slides else 0
        completion = (slides_viewed / max(total_slides, 1)) * 100 if total_slides > 0 else 0
        
        # Parse slide times
        slide_times = {}
        for idx_str, sdata in slides.items():
            if isinstance(sdata, dict):
                slide_times[idx_str] = sdata.get("totalMs", 0)
            else:
                slide_times[idx_str] = 0
        
        device_type = self._detect_device(user_agent)
        
        session = DeckSession(
            session_id=session_id,
            deck_id=deck_id,
            project_id=project_id,
            share_id=share_id,
            viewer_id=viewer_id,
            started_at=datetime.fromtimestamp(started_at / 1000, tz=timezone.utc) if started_at else datetime.now(timezone.utc),
            ended_at=datetime.fromtimestamp(ended_at / 1000, tz=timezone.utc) if ended_at else None,
            total_ms=total_ms,
            total_slides=total_slides,
            slides_viewed=slides_viewed,
            furthest_slide=furthest,
            completion_pct=round(completion, 1),
            slide_times=slide_times,
            fingerprint=fingerprint,
            ip_address=ip_address,
            user_agent=user_agent,
            device_type=device_type,
        )
        
        # Deduplication: check for recent session from same viewer
        merged = await self._try_merge_session(session)
        if not merged:
            await self.sessions_col.insert_one(session.model_dump())
        
        # Update share link stats
        if share_id:
            await self._update_share_stats(share_id)
        
        # Refresh aggregated analytics (async, non-blocking)
        await self._refresh_analytics_cache(deck_id, project_id)
        
        # Check notification triggers
        await self._check_notifications(deck_id, project_id, viewer_id, share_id)
        
        logger.info(
            "session_ingested",
            session_id=session_id,
            deck_id=deck_id,
            viewer=viewer_id,
            duration_ms=total_ms,
            slides_viewed=slides_viewed,
            merged=merged,
        )
        
        return session
    
    async def _try_merge_session(self, new_session: DeckSession) -> bool:
        """Try to merge with a recent session from the same viewer.
        
        If same viewer had a session within the merge window, update that
        session instead of creating a new one.
        """
        cutoff = new_session.started_at - timedelta(milliseconds=SESSION_MERGE_WINDOW_MS)
        
        existing = await self.sessions_col.find_one({
            "deck_id": new_session.deck_id,
            "viewer_id": new_session.viewer_id,
            "started_at": {"$gte": cutoff},
            "is_merged": False,
        }, sort=[("started_at", -1)])
        
        if not existing:
            return False
        
        # Merge: extend the existing session
        merged_times = dict(existing.get("slide_times", {}))
        for k, v in new_session.slide_times.items():
            merged_times[k] = merged_times.get(k, 0) + v
        
        merged_total = existing.get("total_ms", 0) + new_session.total_ms
        merged_slides = len(merged_times)
        merged_furthest = max(existing.get("furthest_slide", 0), new_session.furthest_slide)
        total_slides = max(existing.get("total_slides", 0), new_session.total_slides)
        
        await self.sessions_col.update_one(
            {"session_id": existing["session_id"]},
            {"$set": {
                "total_ms": merged_total,
                "slides_viewed": merged_slides,
                "furthest_slide": merged_furthest,
                "completion_pct": round(merged_slides / max(total_slides, 1) * 100, 1),
                "slide_times": merged_times,
                "ended_at": new_session.ended_at or new_session.started_at,
                "is_merged": True,
                "merged_from": existing.get("merged_from", []) + [new_session.session_id],
            }},
        )
        
        return True
    
    # ═══════════════════════════════════════════════════════════
    # ENGAGEMENT SIGNAL COMPUTATION
    # ═══════════════════════════════════════════════════════════
    
    def compute_signal(
        self,
        total_sessions: int,
        total_time_ms: int,
        max_completion_pct: float,
    ) -> EngagementSignal:
        """Compute engagement signal from aggregated viewer metrics."""
        # Bounce: single short visit
        if total_sessions == 1 and total_time_ms < BOUNCE_THRESHOLD_MS:
            return EngagementSignal.BOUNCED
        
        # Hot: high completion + multiple visits + significant time
        if (max_completion_pct >= HOT_MIN_COMPLETION
                and total_sessions >= HOT_MIN_VISITS
                and total_time_ms >= HOT_MIN_MS):
            return EngagementSignal.HOT
        
        # Engaged: decent completion OR multiple visits OR good time
        if (max_completion_pct >= ENGAGED_MIN_COMPLETION
                or total_sessions >= 2
                or total_time_ms >= ENGAGED_MIN_MS):
            return EngagementSignal.ENGAGED
        
        return EngagementSignal.VIEWED
    
    # ═══════════════════════════════════════════════════════════
    # AGGREGATION
    # ═══════════════════════════════════════════════════════════
    
    async def get_deck_analytics(self, deck_id: str, project_id: str) -> DeckAnalytics:
        """Get full aggregated analytics for a deck."""
        # Try cache first
        cached = await self.analytics_col.find_one({"deck_id": deck_id})
        if cached:
            # Return cached if fresh (< 60s old)
            last_updated = cached.get("last_updated")
            if last_updated and (datetime.now(timezone.utc) - last_updated).seconds < 60:
                return DeckAnalytics(**cached)
        
        # Rebuild from sessions
        return await self._refresh_analytics_cache(deck_id, project_id)
    
    async def _refresh_analytics_cache(self, deck_id: str, project_id: str) -> DeckAnalytics:
        """Rebuild and cache the aggregated analytics."""
        sessions = await self.sessions_col.find({"deck_id": deck_id}).to_list(length=1000)
        
        if not sessions:
            analytics = DeckAnalytics(deck_id=deck_id, project_id=project_id)
            await self.analytics_col.update_one(
                {"deck_id": deck_id},
                {"$set": analytics.model_dump()},
                upsert=True,
            )
            return analytics
        
        # Aggregate by viewer
        viewer_map: Dict[str, List[Dict]] = {}
        for s in sessions:
            vid = s.get("viewer_id", "anonymous")
            viewer_map.setdefault(vid, []).append(s)
        
        # Build viewer analytics
        viewers: List[ViewerAnalytics] = []
        total_time_all = 0
        total_completion_all = 0.0
        slide_time_sums: Dict[str, int] = {}
        slide_view_counts: Dict[str, int] = {}
        
        for vid, viewer_sessions in viewer_map.items():
            total_time = sum(s.get("total_ms", 0) for s in viewer_sessions)
            total_time_all += total_time
            max_completion = max(s.get("completion_pct", 0) for s in viewer_sessions)
            total_completion_all += max_completion
            furthest = max(s.get("furthest_slide", 0) for s in viewer_sessions)
            
            # Aggregate slide times for this viewer
            viewer_slide_times: Dict[str, int] = {}
            for s in viewer_sessions:
                for k, v in s.get("slide_times", {}).items():
                    viewer_slide_times[k] = viewer_slide_times.get(k, 0) + v
                    slide_time_sums[k] = slide_time_sums.get(k, 0) + v
                    slide_view_counts[k] = slide_view_counts.get(k, 0) + 1
            
            # Get share info
            share_doc = await self.shares_col.find_one({"viewer_id": vid})
            
            signal = self.compute_signal(len(viewer_sessions), total_time, max_completion)
            
            first_sess = min(viewer_sessions, key=lambda x: x.get("started_at", datetime.max))
            last_sess = max(viewer_sessions, key=lambda x: x.get("started_at", datetime.min))
            
            viewers.append(ViewerAnalytics(
                viewer_id=vid,
                viewer_name=share_doc.get("viewer_name") if share_doc else None,
                viewer_email=share_doc.get("viewer_email") if share_doc else None,
                share_id=share_doc.get("share_id") if share_doc else None,
                signal=signal,
                total_sessions=len(viewer_sessions),
                total_time_ms=total_time,
                avg_session_ms=total_time // max(len(viewer_sessions), 1),
                furthest_slide=furthest,
                max_completion_pct=max_completion,
                first_viewed_at=first_sess.get("started_at"),
                last_viewed_at=last_sess.get("started_at"),
                slide_times=viewer_slide_times,
            ))
        
        # Slide-level averages
        slide_avg_times = {
            k: v // max(slide_view_counts.get(k, 1), 1)
            for k, v in slide_time_sums.items()
        }
        
        # Find drop-off slide (slide where most people stop)
        total_slides = max((s.get("total_slides", 0) for s in sessions), default=8)
        drop_off = -1
        if slide_view_counts:
            # Slide with biggest drop in view count vs previous slide
            sorted_slides = sorted(slide_view_counts.items(), key=lambda x: int(x[0]))
            max_drop = 0
            for i in range(1, len(sorted_slides)):
                drop = sorted_slides[i-1][1] - sorted_slides[i][1]
                if drop > max_drop:
                    max_drop = drop
                    drop_off = int(sorted_slides[i][0])
        
        most_viewed = max(slide_view_counts, key=slide_view_counts.get) if slide_view_counts else 0
        
        analytics = DeckAnalytics(
            deck_id=deck_id,
            project_id=project_id,
            total_sessions=len(sessions),
            unique_viewers=len(viewer_map),
            avg_session_ms=total_time_all // max(len(sessions), 1),
            avg_completion_pct=round(total_completion_all / max(len(viewer_map), 1), 1),
            slide_avg_times=slide_avg_times,
            most_viewed_slide=int(most_viewed) if isinstance(most_viewed, str) else most_viewed,
            drop_off_slide=drop_off,
            viewers=sorted(viewers, key=lambda v: v.total_time_ms, reverse=True),
            last_updated=datetime.now(timezone.utc),
        )
        
        # Cache
        await self.analytics_col.update_one(
            {"deck_id": deck_id},
            {"$set": analytics.model_dump()},
            upsert=True,
        )
        
        return analytics
    
    # ═══════════════════════════════════════════════════════════
    # HELPERS
    # ═══════════════════════════════════════════════════════════
    
    async def _update_share_stats(self, share_id: str):
        """Update denormalized stats on the share link."""
        sessions = await self.sessions_col.find({"share_id": share_id}).to_list(length=100)
        if not sessions:
            return
        
        first = min(sessions, key=lambda x: x.get("started_at", datetime.max))
        last = max(sessions, key=lambda x: x.get("started_at", datetime.min))
        
        await self.shares_col.update_one(
            {"share_id": share_id},
            {"$set": {
                "total_views": len(sessions),
                "first_viewed_at": first.get("started_at"),
                "last_viewed_at": last.get("started_at"),
            }},
        )
    
    async def _check_notifications(
        self,
        deck_id: str,
        project_id: str,
        viewer_id: str,
        share_id: Optional[str],
    ):
        """Check if we should notify the founder.
        
        Notify on:
          - First open by a new viewer
          - Re-open after 24h (they came back!)
          - Signal upgrade (viewed → engaged → hot)
        """
        # Count sessions for this viewer on this deck
        count = await self.sessions_col.count_documents({
            "deck_id": deck_id,
            "viewer_id": viewer_id,
        })
        
        if count == 1:
            # First view — notify founder
            share = await self.shares_col.find_one({"share_id": share_id}) if share_id else None
            viewer_name = share.get("viewer_name", viewer_id) if share else viewer_id
            logger.info(
                "notification_trigger",
                type="first_view",
                deck_id=deck_id,
                project_id=project_id,
                viewer=viewer_name,
            )
            # TODO: Send push notification / email / webhook to founder
            # await notify_founder(project_id, f"{viewer_name} just opened your deck")
    
    def _make_viewer_id(self, viewer_name: Optional[str], share_id: str) -> str:
        """Generate a URL-safe viewer identifier."""
        if viewer_name:
            safe = viewer_name.lower().strip()
            safe = safe.replace(" ", "_").replace(".", "")
            # Remove non-alphanumeric except underscore
            safe = "".join(c for c in safe if c.isalnum() or c == "_")
            return safe[:32] or share_id
        return share_id
    
    def _compute_fingerprint(self, viewer_id: str, user_agent: str, ip: Optional[str]) -> str:
        """Compute a fingerprint for session deduplication."""
        raw = f"{viewer_id}:{user_agent}:{ip or 'unknown'}"
        return hashlib.sha256(raw.encode()).hexdigest()[:16]
    
    def _detect_device(self, user_agent: str) -> str:
        """Simple device type detection from user agent."""
        ua = user_agent.lower()
        if "mobile" in ua or "android" in ua or "iphone" in ua:
            return "mobile"
        if "ipad" in ua or "tablet" in ua:
            return "tablet"
        return "desktop"
