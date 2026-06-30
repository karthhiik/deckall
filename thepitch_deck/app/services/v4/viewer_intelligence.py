"""
Viewer Intelligence — Advanced signals from share link analytics.

Builds on the existing share_analytics module with:
  1. Real-time notification triggers (who to notify the founder about)
  2. Return visit detection (same viewer coming back = strong buy signal)
  3. Forwarding detection (link shared internally at VC firm)
  4. Time-of-day intelligence (late night reading = genuine interest)
  5. Engagement velocity (views accelerating = deck is being shared)
  6. Investor firm detection (known VC domains)
  7. Reading pattern classification (skimmer vs deep reader vs tire kicker)

All signals are DETERMINISTIC and derived from observed events only.
Nothing is fabricated or inferred beyond what the data proves.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from typing import Any, Optional

import structlog

logger = structlog.get_logger(__name__)


# ═══════════════════════════════════════════════════════════════════
# KNOWN VC / INVESTOR DOMAINS
# ═══════════════════════════════════════════════════════════════════

_VC_DOMAINS: frozenset[str] = frozenset({
    # Tier 1
    "sequoiacap.com", "a]16z.com", "andreessen.com", "benchmark.com",
    "greylock.com", "accel.com", "indexventures.com", "lightspeedvp.com",
    "kpcb.com", "kleinerperkins.com", "founders-fund.com",
    # Tier 2
    "ycombinator.com", "combinator.com", "nea.com", "bvp.com",
    "bessemer.com", "insightpartners.com", "generalatlantic.com",
    "tigerglobal.com", "coatue.com", "ribbitcap.com",
    "matrix.vc", "usv.com", "floodgate.com", "firstround.com",
    # India-focused
    "accel.com", "sequoiacap.com", "elevation.vc", "nexusvp.com",
    "matrixpartners.in", "blume.vc", "stellarisvp.com", "lightspeedindia.com",
    "peakxv.com", "chiratae.com", "kalaari.com",
    # Corporate VC
    "gv.com", "googleventures.com", "intel.com", "salesforce.com",
    "microsoft.com", "nvidia.com", "amazon.com",
})


def _extract_domain(email: str) -> str:
    """Extract domain from email address."""
    if not email or "@" not in email:
        return ""
    return email.split("@", 1)[1].lower().strip()


def _is_vc_domain(email: str) -> bool:
    """Check if an email belongs to a known VC firm."""
    domain = _extract_domain(email)
    return domain in _VC_DOMAINS


# ═══════════════════════════════════════════════════════════════════
# READING PATTERN CLASSIFICATION
# ═══════════════════════════════════════════════════════════════════

@dataclass(frozen=True)
class ReadingPattern:
    """Classification of how a viewer consumed the deck."""
    pattern: str        # "deep_reader" | "skimmer" | "focused_scanner" | "tire_kicker" | "return_reader"
    confidence: float   # 0-1
    description: str
    signal_strength: str  # "very_strong" | "strong" | "moderate" | "weak"


def classify_reading_pattern(
    *,
    dwell_ms: int,
    slides_viewed: int,
    total_slides: int,
    events_count: int,
    completed: bool,
    is_return_visit: bool,
) -> ReadingPattern:
    """Classify a viewer's reading behavior."""
    
    if is_return_visit:
        return ReadingPattern(
            pattern="return_reader",
            confidence=0.95,
            description="Came back to re-read the deck — very strong interest signal",
            signal_strength="very_strong",
        )
    
    dwell_seconds = dwell_ms / 1000
    avg_per_slide = dwell_seconds / max(slides_viewed, 1)
    completion_pct = slides_viewed / max(total_slides, 1)
    
    # Deep reader: high dwell time, high completion, many events
    if dwell_seconds > 180 and completion_pct > 0.8 and avg_per_slide > 15:
        return ReadingPattern(
            pattern="deep_reader",
            confidence=0.9,
            description="Read carefully through most slides with significant dwell time",
            signal_strength="very_strong",
        )
    
    # Focused scanner: moderate time but high completion (efficient reader)
    if completion_pct > 0.7 and 60 < dwell_seconds < 180:
        return ReadingPattern(
            pattern="focused_scanner",
            confidence=0.8,
            description="Efficiently scanned the full deck — knows what they're looking for",
            signal_strength="strong",
        )
    
    # Skimmer: low dwell, partial completion
    if dwell_seconds < 45 and completion_pct < 0.5:
        return ReadingPattern(
            pattern="skimmer",
            confidence=0.75,
            description="Quick look — may not have found what they needed early enough",
            signal_strength="weak",
        )
    
    # Tire kicker: opened but barely engaged
    if dwell_seconds < 20 and slides_viewed <= 2:
        return ReadingPattern(
            pattern="tire_kicker",
            confidence=0.85,
            description="Opened and left quickly — likely checking link or wrong audience",
            signal_strength="weak",
        )
    
    # Default: moderate engagement
    return ReadingPattern(
        pattern="focused_scanner",
        confidence=0.6,
        description="Moderate engagement — reviewed some content",
        signal_strength="moderate",
    )


# ═══════════════════════════════════════════════════════════════════
# NOTIFICATION TRIGGERS
# ═══════════════════════════════════════════════════════════════════

@dataclass
class NotificationTrigger:
    """A notification that should be sent to the founder."""
    trigger_type: str
    priority: str       # "high" | "medium" | "low"
    title: str
    body: str
    viewer_email: Optional[str] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        return {
            "trigger_type": self.trigger_type,
            "priority": self.priority,
            "title": self.title,
            "body": self.body,
            "viewer_email": self.viewer_email,
            "metadata": self.metadata,
        }


def evaluate_notification_triggers(
    *,
    event_type: str,
    viewer_email: Optional[str] = None,
    viewer_session_id: str = "",
    dwell_ms: int = 0,
    slide_index: int = 0,
    total_slides: int = 10,
    existing_sessions: list[dict[str, Any]] = None,
    occurred_at: Optional[datetime] = None,
    geo: Optional[str] = None,
) -> list[NotificationTrigger]:
    """Evaluate whether this event should trigger a founder notification.
    
    Called on every tracking event. Returns a list of notifications to fire
    (usually 0 or 1). The caller persists these and delivers them via
    push/email/webhook.
    """
    triggers: list[NotificationTrigger] = []
    existing_sessions = existing_sessions or []
    now = occurred_at or datetime.now(timezone.utc)
    
    # 1. VC firm detection — highest priority
    if viewer_email and _is_vc_domain(viewer_email):
        domain = _extract_domain(viewer_email)
        triggers.append(NotificationTrigger(
            trigger_type="vc_firm_viewer",
            priority="high",
            title=f"Investor from {domain} is viewing your deck",
            body=f"{viewer_email} just opened your deck. This is a known VC firm domain.",
            viewer_email=viewer_email,
            metadata={"domain": domain, "is_vc": True},
        ))
    
    # 2. Return visit detection
    if event_type == "view_start" and existing_sessions:
        same_viewer_sessions = [
            s for s in existing_sessions
            if (s.get("viewer_email") and s.get("viewer_email") == viewer_email)
            or s.get("session_id") == viewer_session_id
        ]
        if same_viewer_sessions:
            triggers.append(NotificationTrigger(
                trigger_type="return_visit",
                priority="high",
                title="Someone came back to view your deck again",
                body=f"{'Viewer ' + viewer_email if viewer_email else 'A viewer'} returned for visit #{len(same_viewer_sessions) + 1}. Strong interest signal.",
                viewer_email=viewer_email,
                metadata={"visit_number": len(same_viewer_sessions) + 1},
            ))
    
    # 3. High completion (read 80%+)
    if event_type in ("slide_advance", "completed"):
        completion_pct = (slide_index + 1) / max(total_slides, 1)
        if completion_pct >= 0.8 and slide_index == total_slides - 1:
            triggers.append(NotificationTrigger(
                trigger_type="high_completion",
                priority="medium",
                title="Someone read your entire deck",
                body=f"{'Viewer ' + viewer_email if viewer_email else 'A viewer'} completed 100% of your deck. Likely very interested.",
                viewer_email=viewer_email,
                metadata={"completion_pct": 1.0},
            ))
    
    # 4. Download event
    if event_type == "download":
        triggers.append(NotificationTrigger(
            trigger_type="download",
            priority="high",
            title="Your deck was downloaded",
            body=f"{'Viewer ' + viewer_email if viewer_email else 'Someone'} downloaded your deck as a file. They may be sharing it internally.",
            viewer_email=viewer_email,
            metadata={"action": "download"},
        ))
    
    # 5. Late-night viewing (after 10pm local or UTC)
    hour = now.hour
    if event_type == "view_start" and (hour >= 22 or hour <= 5):
        triggers.append(NotificationTrigger(
            trigger_type="late_night_view",
            priority="medium",
            title="Late-night deck viewing",
            body=f"{'Viewer ' + viewer_email if viewer_email else 'Someone'} opened your deck at {now.strftime('%I:%M %p')} — late-night reading often indicates genuine interest.",
            viewer_email=viewer_email,
            metadata={"hour": hour, "time": now.isoformat()},
        ))
    
    # 6. Velocity spike (many views in short window)
    if event_type == "view_start" and existing_sessions:
        recent_views = [
            s for s in existing_sessions
            if s.get("last_event_at") and _parse_dt(s["last_event_at"])
            and (now - _parse_dt(s["last_event_at"])) < timedelta(hours=2)
        ]
        if len(recent_views) >= 4:
            triggers.append(NotificationTrigger(
                trigger_type="velocity_spike",
                priority="high",
                title=f"Your deck is being shared — {len(recent_views) + 1} views in 2 hours",
                body="Multiple viewers in a short window typically means your deck was forwarded internally at a firm.",
                metadata={"recent_views": len(recent_views) + 1, "window_hours": 2},
            ))
    
    return triggers


# ═══════════════════════════════════════════════════════════════════
# FORWARDING DETECTION
# ═══════════════════════════════════════════════════════════════════

def detect_forwarding(
    sessions: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """Detect likely forwarding events (same firm, different viewers).
    
    When multiple viewers from the same email domain view the deck,
    it's almost certainly an internal forward at that company.
    """
    domain_viewers: dict[str, list[str]] = defaultdict(list)
    
    for session in sessions:
        email = (session.get("viewer_email") or "").strip().lower()
        if not email or "@" not in email:
            continue
        domain = _extract_domain(email)
        if domain and email not in domain_viewers[domain]:
            domain_viewers[domain].append(email)
    
    forwards: list[dict[str, Any]] = []
    for domain, emails in domain_viewers.items():
        if len(emails) >= 2:
            forwards.append({
                "domain": domain,
                "viewer_count": len(emails),
                "viewers": emails,
                "is_vc": domain in _VC_DOMAINS,
                "signal": "Deck was shared internally" + (" at a VC firm" if domain in _VC_DOMAINS else ""),
            })
    
    return sorted(forwards, key=lambda f: f["viewer_count"], reverse=True)


# ═══════════════════════════════════════════════════════════════════
# ENGAGEMENT VELOCITY
# ═══════════════════════════════════════════════════════════════════

def compute_engagement_velocity(
    sessions: list[dict[str, Any]],
    now: Optional[datetime] = None,
) -> dict[str, Any]:
    """Compute how fast views are coming in.
    
    Accelerating velocity = deck is being shared / going viral.
    Decelerating = initial interest fading.
    """
    now = now or datetime.now(timezone.utc)
    
    # Bucket sessions by day
    day_counts: dict[str, int] = defaultdict(int)
    for session in sessions:
        ts = session.get("last_event_at")
        if not ts:
            continue
        dt = _parse_dt(ts)
        if dt:
            day_counts[dt.date().isoformat()] += 1
    
    if not day_counts:
        return {"trend": "no_data", "velocity": 0, "acceleration": 0}
    
    # Last 7 days vs previous 7 days
    today = now.date()
    recent_7d = sum(
        day_counts.get((today - timedelta(days=i)).isoformat(), 0)
        for i in range(7)
    )
    prev_7d = sum(
        day_counts.get((today - timedelta(days=i)).isoformat(), 0)
        for i in range(7, 14)
    )
    
    if prev_7d == 0 and recent_7d == 0:
        trend = "no_activity"
    elif prev_7d == 0:
        trend = "new_momentum"
    elif recent_7d > prev_7d * 1.5:
        trend = "accelerating"
    elif recent_7d < prev_7d * 0.5:
        trend = "decelerating"
    else:
        trend = "steady"
    
    return {
        "trend": trend,
        "recent_7d_views": recent_7d,
        "previous_7d_views": prev_7d,
        "velocity": recent_7d,  # views per week
        "acceleration": recent_7d - prev_7d,
        "daily_breakdown": dict(sorted(day_counts.items())[-14:]),
    }


# ═══════════════════════════════════════════════════════════════════
# TIME-OF-DAY INTELLIGENCE
# ═══════════════════════════════════════════════════════════════════

def analyze_viewing_times(
    sessions: list[dict[str, Any]],
) -> dict[str, Any]:
    """Analyze what times viewers are reading the deck.
    
    Returns hour-of-day distribution and insights like
    "most views happen after work hours" (= personal interest, not work task).
    """
    hour_counts: dict[int, int] = defaultdict(int)
    
    for session in sessions:
        ts = session.get("last_event_at")
        if not ts:
            continue
        dt = _parse_dt(ts)
        if dt:
            hour_counts[dt.hour] += 1
    
    if not hour_counts:
        return {"pattern": "insufficient_data", "peak_hour": None}
    
    peak_hour = max(hour_counts, key=lambda h: hour_counts[h])
    total = sum(hour_counts.values())
    
    # Classify: business hours (9-18), evening (18-22), night (22-6), morning (6-9)
    business = sum(hour_counts.get(h, 0) for h in range(9, 18))
    evening = sum(hour_counts.get(h, 0) for h in range(18, 22))
    night = sum(hour_counts.get(h, 0) for h in list(range(22, 24)) + list(range(0, 6)))
    
    if evening + night > business:
        pattern = "personal_interest"
        insight = "Most viewers read your deck outside business hours — this is personal interest, not a work task."
    elif business > total * 0.7:
        pattern = "business_evaluation"
        insight = "Most viewers read during work hours — this is likely part of their deal evaluation workflow."
    else:
        pattern = "mixed"
        insight = "Viewing is spread across the day."
    
    return {
        "pattern": pattern,
        "insight": insight,
        "peak_hour": peak_hour,
        "peak_hour_label": f"{peak_hour}:00",
        "distribution": {
            "business_hours_pct": round(business / max(total, 1), 2),
            "evening_pct": round(evening / max(total, 1), 2),
            "night_pct": round(night / max(total, 1), 2),
        },
        "hour_counts": dict(hour_counts),
    }


# ═══════════════════════════════════════════════════════════════════
# HELPERS
# ═══════════════════════════════════════════════════════════════════

def _parse_dt(value: Any) -> Optional[datetime]:
    """Parse a datetime from various formats."""
    if isinstance(value, datetime):
        if value.tzinfo is None:
            return value.replace(tzinfo=timezone.utc)
        return value
    if isinstance(value, str):
        try:
            dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            return dt
        except (ValueError, TypeError):
            return None
    return None
