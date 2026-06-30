"""Server1 entitlement bridge for Server4 deck generation.

Server4 does not own billing. It validates short-lived deck tokens issued by
Server1 and reports generation completion back to Server1's internal endpoint.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Optional

import httpx
import structlog
from fastapi import HTTPException, Request, status
from jose import jwt
from jose.exceptions import ExpiredSignatureError, JWTClaimsError, JWTError

from app.config import settings

logger = structlog.get_logger(__name__)

DECK_BUILDER_SERVICE_KEY = "deck_builder"
DECK_TOKEN_HEADER = "x-deck-token"
ALT_DECK_TOKEN_HEADER = "x-barise-deck-token"


@dataclass(frozen=True)
class DeckEntitlement:
    user_id: str
    reservation_id: str
    generation_id: str
    service_key: str
    mode: str
    token_id: str
    issued_at: Optional[datetime]
    expires_at: Optional[datetime]

    def to_project_payment(self) -> dict[str, Any]:
        return {
            "source": "server1_entitlement",
            "user_id": self.user_id,
            "service_key": self.service_key,
            "mode": self.mode,
            "reservation_id": self.reservation_id,
            "generation_id": self.generation_id,
            "token_id": self.token_id,
            "token_issued_at": self.issued_at.isoformat() if self.issued_at else None,
            "token_expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "verified_at": datetime.now(timezone.utc).isoformat(),
            "completion_report": {
                "status": "pending",
                "reported_at": None,
                "error": None,
            },
        }


def deck_entitlement_from_payment(payment: Any) -> Optional[DeckEntitlement]:
    if not isinstance(payment, dict):
        return None
    user_id = str(payment.get("user_id") or payment.get("sub") or "").strip()
    reservation_id = str(payment.get("reservation_id") or "").strip()
    generation_id = str(payment.get("generation_id") or "").strip()
    service_key = str(payment.get("service_key") or "").strip()
    mode = str(payment.get("mode") or "").strip()
    token_id = str(payment.get("token_id") or "").strip()
    if not all([user_id, reservation_id, generation_id, service_key, mode, token_id]):
        return None
    return DeckEntitlement(
        user_id=user_id,
        reservation_id=reservation_id,
        generation_id=generation_id,
        service_key=service_key,
        mode=mode,
        token_id=token_id,
        issued_at=_decode_datetime_like(payment.get("token_issued_at")),
        expires_at=_decode_datetime_like(payment.get("token_expires_at")),
    )


def deck_entitlement_required() -> bool:
    """Return whether Server4 should require a deck entitlement token."""
    return bool(settings.SERVER4_REQUIRE_DECK_ENTITLEMENT) or str(
        settings.ENVIRONMENT or ""
    ).lower() == "production"


def _server1_secret() -> str:
    return (settings.SERVER1_INTERNAL_TOKEN or settings.SECRET_KEY or "").strip()


def _candidate_secrets() -> list[str]:
    """Return every secret a Server1-issued deck token may have been signed with.

    Server1 signs deck tokens with ``SERVER1_INTERNAL_TOKEN or SECRET_KEY``. If
    the two services ever diverge on which value is configured (e.g. one has the
    internal token set and the other falls back to SECRET_KEY), a single-secret
    validator would reject a perfectly legitimate token with a confusing
    "Invalid deck entitlement token" error. Accepting a token signed with EITHER
    configured secret removes that signature-mismatch failure class without
    weakening security: both secrets are server-side, never user-supplied.
    """
    candidates: list[str] = []
    for raw in (settings.SERVER1_INTERNAL_TOKEN, settings.SECRET_KEY):
        value = (raw or "").strip()
        if value and value not in candidates:
            candidates.append(value)
    return candidates


def _decode_timestamp(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    try:
        return datetime.fromtimestamp(int(value), tz=timezone.utc)
    except (TypeError, ValueError, OSError):
        return None


def _decode_datetime_like(value: Any) -> Optional[datetime]:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.astimezone(timezone.utc)
    if isinstance(value, (int, float)):
        return _decode_timestamp(value)
    if isinstance(value, str):
        try:
            return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(
                timezone.utc
            )
        except ValueError:
            return None
    return None


def _read_deck_token(request: Request) -> Optional[str]:
    raw = request.headers.get(DECK_TOKEN_HEADER) or request.headers.get(
        ALT_DECK_TOKEN_HEADER
    )
    if not raw:
        return None
    token = raw.strip()
    if token.lower().startswith("bearer "):
        token = token[7:].strip()
    return token or None


def validate_deck_token(
    token: str,
    *,
    expected_user_id: Optional[str],
    expected_mode: str,
) -> DeckEntitlement:
    """Validate a Server1-issued deck token and return normalized claims."""
    secrets = _candidate_secrets()
    if not secrets:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Server4 deck entitlement secret is not configured.",
        )

    payload: Optional[dict[str, Any]] = None
    last_signature_error: Optional[JWTError] = None
    for secret in secrets:
        try:
            payload = jwt.decode(
                token,
                secret,
                algorithms=[settings.ALGORITHM],
                audience=settings.SERVER4_DECK_TOKEN_AUDIENCE,
                issuer=settings.SERVER4_DECK_TOKEN_ISSUER,
            )
            break
        except ExpiredSignatureError as exc:
            # Signature verified against this secret but the token is expired —
            # trying other secrets cannot help, so fail fast with a clear hint.
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Deck entitlement token has expired. Please retry generation.",
            ) from exc
        except JWTClaimsError as exc:
            # Signature verified but a non-signature claim (aud/iss) is wrong.
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Deck entitlement token is not valid for Server4.",
            ) from exc
        except JWTError as exc:
            # Signature mismatch for this secret — remember it and try the next.
            last_signature_error = exc
            continue

    if payload is None:
        logger.warning(
            "deck_token_signature_rejected",
            candidate_secret_count=len(secrets),
            error=str(last_signature_error)[:200] if last_signature_error else None,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid deck entitlement token.",
        ) from last_signature_error

    user_id = str(payload.get("sub") or payload.get("user_id") or "").strip()
    reservation_id = str(payload.get("reservation_id") or "").strip()
    generation_id = str(payload.get("generation_id") or "").strip()
    service_key = str(payload.get("service_key") or "").strip()
    mode = str(payload.get("mode") or "").strip().lower()
    token_id = str(payload.get("jti") or "").strip()

    if not user_id or not reservation_id or not generation_id or not token_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deck entitlement token is missing required claims.",
        )
    if expected_user_id and user_id != expected_user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deck entitlement token does not belong to the authenticated user.",
        )
    if service_key != DECK_BUILDER_SERVICE_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deck entitlement token is not for deck generation.",
        )
    if mode != (expected_mode or "").strip().lower():
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Deck entitlement mode does not match the requested generation mode.",
        )

    return DeckEntitlement(
        user_id=user_id,
        reservation_id=reservation_id,
        generation_id=generation_id,
        service_key=service_key,
        mode=mode,
        token_id=token_id,
        issued_at=_decode_timestamp(payload.get("iat")),
        expires_at=_decode_timestamp(payload.get("exp")),
    )


async def validate_generation_entitlement(
    request: Request,
    *,
    expected_user_id: Optional[str],
    expected_mode: str,
) -> Optional[DeckEntitlement]:
    """Validate deck entitlement for a generation request.

    In production, or when SERVER4_REQUIRE_DECK_ENTITLEMENT=true, the header is
    required. In development a missing token preserves local generation flows,
    but a provided invalid token still fails.
    """
    token = _read_deck_token(request)
    if not token:
        if deck_entitlement_required():
            raise HTTPException(
                status_code=status.HTTP_402_PAYMENT_REQUIRED,
                detail="Deck generation requires an active payment entitlement.",
            )
        return None
    return validate_deck_token(
        token,
        expected_user_id=expected_user_id,
        expected_mode=expected_mode,
    )


def safe_payment_status(payment: Any) -> dict[str, Any] | None:
    if not isinstance(payment, dict):
        return None
    report = payment.get("completion_report") or {}
    return {
        "source": payment.get("source"),
        "service_key": payment.get("service_key"),
        "mode": payment.get("mode"),
        "reservation_id": payment.get("reservation_id"),
        "generation_id": payment.get("generation_id"),
        "completion_status": report.get("status"),
        "completion_reported_at": report.get("reported_at"),
    }


def token_usage_total(token_usage: Any) -> int | None:
    if isinstance(token_usage, dict):
        for key in ("total_tokens", "tokens"):
            try:
                value = token_usage.get(key)
                if value is not None:
                    return int(value)
            except (TypeError, ValueError):
                continue
    total = getattr(token_usage, "total_tokens", None)
    try:
        return int(total) if total is not None else None
    except (TypeError, ValueError):
        return None


def cost_total_usd(cost_estimate: Any) -> float | None:
    if isinstance(cost_estimate, dict):
        value = cost_estimate.get("estimated_total_usd")
    else:
        value = getattr(cost_estimate, "estimated_total_usd", None)
    try:
        return float(value) if value is not None else None
    except (TypeError, ValueError):
        return None


async def report_generation_completion(
    entitlement: Optional[DeckEntitlement],
    *,
    project_id: str,
    status_value: str,
    token_usage: int | None = None,
    cost: float | None = None,
) -> dict[str, Any] | None:
    """Report generation completion/failure to Server1.

    Returns a small status dict suitable for storing under
    ``presentations.payment.completion_report``.
    """
    if entitlement is None:
        return None

    internal_token = (settings.SERVER1_INTERNAL_TOKEN or "").strip()
    base_url = str(settings.SERVER1_BASE_URL or "").strip().rstrip("/")
    now = datetime.now(timezone.utc)
    if not base_url:
        detail = "Server1 internal callback is not configured."
        logger.error(
            "server1_entitlement_completion_not_configured",
            project_id=project_id,
            reservation_id=entitlement.reservation_id,
        )
        return {"status": "failed", "reported_at": now, "error": detail}
    if not internal_token and str(settings.ENVIRONMENT or "").lower() == "production":
        detail = "Server1 internal callback token is not configured."
        logger.error(
            "server1_entitlement_completion_token_missing",
            project_id=project_id,
            reservation_id=entitlement.reservation_id,
        )
        return {"status": "failed", "reported_at": now, "error": detail}

    url = (
        f"{base_url}/api/internal/entitlements/generation/"
        f"{entitlement.reservation_id}/complete"
    )
    payload = {
        "status": status_value,
        "token_usage": token_usage,
        "cost": cost,
        "server4_project_id": project_id,
    }
    headers = {"X-Internal-Token": internal_token} if internal_token else {}
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                url,
                json=payload,
                headers=headers,
            )
        response.raise_for_status()
        return {"status": "reported", "reported_at": now, "error": None}
    except Exception as exc:  # noqa: BLE001
        logger.warning(
            "server1_entitlement_completion_failed",
            project_id=project_id,
            reservation_id=entitlement.reservation_id,
            error=str(exc)[:240],
        )
        return {"status": "failed", "reported_at": now, "error": str(exc)[:480]}
