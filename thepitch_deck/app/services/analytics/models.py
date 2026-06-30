"""
Analytics Data Models — MongoDB document schemas.

Collections:
  - deck_shares: Trackable share links
  - deck_sessions: Individual viewing sessions
  - deck_analytics_cache: Pre-aggregated analytics per deck (updated on write)
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


# ═══════════════════════════════════════════════════════════════
# ENUMS
# ═══════════════════════════════════════════════════════════════

class EngagementSignal(str, Enum):
    """Computed engagement level for a viewer."""
    HOT = "hot"           # 100% completion + 2+ visits + >3min total
    ENGAGED = "engaged"   # 75%+ completion OR 2+ visits OR >2min
    VIEWED = "viewed"     # Opened, <75% or <60s
    BOUNCED = "bounced"   # Opened but left within 10s
    EXPIRED = "expired"   # Link expired before open


class ShareStatus(str, Enum):
    ACTIVE = "active"
    EXPIRED = "expired"
    REVOKED = "revoked"


# ═══════════════════════════════════════════════════════════════
# SHARE LINK MODEL
# ═══════════════════════════════════════════════════════════════

class DeckShare(BaseModel):
    """A trackable share link for a deck."""
    share_id: str                       # Short unique ID (8 chars)
    deck_id: str                        # Which deck
    project_id: str                     # Project/workspace owner
    
    # Viewer info
    viewer_id: str                      # URL-safe identifier
    viewer_name: Optional[str] = None   # "Sequoia Capital"
    viewer_email: Optional[str] = None  # For notifications
    
    # Link config
    share_url: str                      # Full URL
    status: ShareStatus = ShareStatus.ACTIVE
    password: Optional[str] = None      # Optional password protection
    allow_download: bool = False        # Can they download PDF?
    
    # Expiry
    created_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    expires_at: Optional[datetime] = None
    revoked_at: Optional[datetime] = None
    
    # Stats (denormalized for quick access)
    total_views: int = 0
    first_viewed_at: Optional[datetime] = None
    last_viewed_at: Optional[datetime] = None
    
    class Config:
        use_enum_values = True


# ═══════════════════════════════════════════════════════════════
# SESSION MODEL
# ═══════════════════════════════════════════════════════════════

class SlideEvent(BaseModel):
    """A single slide view event within a session."""
    slide_index: int
    entered_at_ms: int        # ms since session start
    exited_at_ms: int         # ms since session start
    duration_ms: int          # time on this slide


class DeckSession(BaseModel):
    """A single viewing session (one visit by one viewer)."""
    session_id: str                     # Unique session ID
    deck_id: str
    project_id: str
    share_id: Optional[str] = None      # Which share link was used
    viewer_id: str = "anonymous"
    
    # Session timing
    started_at: datetime
    ended_at: Optional[datetime] = None
    total_ms: int = 0                   # Total session duration
    
    # Engagement data
    total_slides: int = 0               # Deck length
    slides_viewed: int = 0              # Unique slides seen
    furthest_slide: int = 0             # Deepest they got
    completion_pct: float = 0.0         # slides_viewed / total_slides * 100
    
    # Per-slide time
    slide_times: Dict[str, int] = {}    # {"0": 18000, "1": 32000, ...} ms per slide
    events: List[SlideEvent] = []       # Ordered slide events
    
    # Dedup metadata
    fingerprint: str = ""               # Browser fingerprint for dedup
    ip_address: Optional[str] = None
    user_agent: str = ""
    device_type: str = ""               # "desktop" | "mobile" | "tablet"
    
    # Is this a merged/deduped session?
    is_merged: bool = False
    merged_from: List[str] = []         # session_ids that were merged
    
    class Config:
        use_enum_values = True


# ═══════════════════════════════════════════════════════════════
# AGGREGATED ANALYTICS MODEL
# ═══════════════════════════════════════════════════════════════

class ViewerAnalytics(BaseModel):
    """Aggregated analytics for one viewer across all their sessions."""
    viewer_id: str
    viewer_name: Optional[str] = None
    viewer_email: Optional[str] = None
    share_id: Optional[str] = None
    
    # Engagement
    signal: EngagementSignal = EngagementSignal.VIEWED
    total_sessions: int = 0
    total_time_ms: int = 0
    avg_session_ms: int = 0
    furthest_slide: int = 0
    max_completion_pct: float = 0.0
    
    # Timing
    first_viewed_at: Optional[datetime] = None
    last_viewed_at: Optional[datetime] = None
    
    # Per-slide engagement (aggregated)
    slide_times: Dict[str, int] = {}    # Total ms per slide across sessions
    
    class Config:
        use_enum_values = True


class DeckAnalytics(BaseModel):
    """Full analytics for a deck — pre-aggregated, cached."""
    deck_id: str
    project_id: str
    
    # Overview
    total_sessions: int = 0
    unique_viewers: int = 0
    avg_session_ms: int = 0
    avg_completion_pct: float = 0.0
    
    # Slide-level
    slide_avg_times: Dict[str, int] = {}   # Avg ms per slide
    most_viewed_slide: int = 0
    drop_off_slide: int = -1                # Where most people leave
    
    # Viewers
    viewers: List[ViewerAnalytics] = []
    
    # Metadata
    last_updated: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
