from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from jose import jwt

from app.config import settings
from app.services.entitlement_bridge import (
    DECK_BUILDER_SERVICE_KEY,
    cost_total_usd,
    deck_entitlement_required,
    safe_payment_status,
    token_usage_total,
    validate_deck_token,
)


def _deck_claims(**overrides):
    now = datetime.now(timezone.utc)
    claims = {
        "iss": "server1",
        "aud": "server4",
        "sub": "user-1",
        "reservation_id": "reservation-1",
        "generation_id": "generation-1",
        "service_key": DECK_BUILDER_SERVICE_KEY,
        "mode": "standard",
        "jti": "token-1",
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=10)).timestamp()),
    }
    claims.update(overrides)
    return claims


@pytest.fixture(autouse=True)
def _entitlement_settings(monkeypatch):
    monkeypatch.setattr(settings, "SERVER1_INTERNAL_TOKEN", "x" * 40)
    monkeypatch.setattr(settings, "SECRET_KEY", "fallback-secret")
    monkeypatch.setattr(settings, "ALGORITHM", "HS256")
    monkeypatch.setattr(settings, "SERVER4_DECK_TOKEN_ISSUER", "server1")
    monkeypatch.setattr(settings, "SERVER4_DECK_TOKEN_AUDIENCE", "server4")
    monkeypatch.setattr(settings, "SERVER4_REQUIRE_DECK_ENTITLEMENT", False)
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")


def _encode(claims: dict) -> str:
    return jwt.encode(claims, settings.SERVER1_INTERNAL_TOKEN, algorithm="HS256")


def test_validate_deck_token_accepts_server1_claims() -> None:
    entitlement = validate_deck_token(
        _encode(_deck_claims()),
        expected_user_id="user-1",
        expected_mode="standard",
    )

    assert entitlement.user_id == "user-1"
    assert entitlement.reservation_id == "reservation-1"
    assert entitlement.generation_id == "generation-1"
    assert entitlement.service_key == DECK_BUILDER_SERVICE_KEY
    assert entitlement.mode == "standard"
    assert entitlement.token_id == "token-1"
    assert entitlement.expires_at is not None


def test_validate_deck_token_rejects_wrong_mode() -> None:
    with pytest.raises(HTTPException) as exc:
        validate_deck_token(
            _encode(_deck_claims(mode="standard")),
            expected_user_id="user-1",
            expected_mode="premium",
        )

    assert exc.value.status_code == 403


def test_validate_deck_token_rejects_wrong_user() -> None:
    with pytest.raises(HTTPException) as exc:
        validate_deck_token(
            _encode(_deck_claims(sub="user-2")),
            expected_user_id="user-1",
            expected_mode="standard",
        )

    assert exc.value.status_code == 403


def test_validate_deck_token_accepts_token_signed_with_secret_key(monkeypatch) -> None:
    """Server1 may sign with SECRET_KEY when SERVER1_INTERNAL_TOKEN is unset on
    its side. Server4 must still accept it as long as SECRET_KEY matches —
    otherwise legitimate tokens fail with "Invalid deck entitlement token"."""
    token = jwt.encode(_deck_claims(), settings.SECRET_KEY, algorithm="HS256")

    entitlement = validate_deck_token(
        token,
        expected_user_id="user-1",
        expected_mode="standard",
    )

    assert entitlement.user_id == "user-1"
    assert entitlement.mode == "standard"


def test_validate_deck_token_rejects_unknown_secret() -> None:
    token = jwt.encode(_deck_claims(), "some-other-unrelated-secret", algorithm="HS256")

    with pytest.raises(HTTPException) as exc:
        validate_deck_token(
            token,
            expected_user_id="user-1",
            expected_mode="standard",
        )

    assert exc.value.status_code == 401
    assert "Invalid deck entitlement token" in str(exc.value.detail)


def test_validate_deck_token_rejects_expired_token() -> None:
    now = datetime.now(timezone.utc)
    token = _encode(
        _deck_claims(
            iat=int((now - timedelta(minutes=30)).timestamp()),
            exp=int((now - timedelta(minutes=10)).timestamp()),
        )
    )

    with pytest.raises(HTTPException) as exc:
        validate_deck_token(
            token,
            expected_user_id="user-1",
            expected_mode="standard",
        )

    assert exc.value.status_code == 401
    assert "expired" in str(exc.value.detail).lower()


def test_deck_entitlement_required_in_production(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")

    assert deck_entitlement_required() is True


def test_safe_payment_status_excludes_token_id() -> None:
    status = safe_payment_status(
        {
            "source": "server1_entitlement",
            "service_key": "deck_builder",
            "mode": "premium",
            "reservation_id": "reservation-1",
            "generation_id": "generation-1",
            "token_id": "secret-token-id",
            "completion_report": {
                "status": "reported",
                "reported_at": "2026-06-06T00:00:00+00:00",
            },
        }
    )

    assert status == {
        "source": "server1_entitlement",
        "service_key": "deck_builder",
        "mode": "premium",
        "reservation_id": "reservation-1",
        "generation_id": "generation-1",
        "completion_status": "reported",
        "completion_reported_at": "2026-06-06T00:00:00+00:00",
    }
    assert "token_id" not in status


def test_usage_and_cost_helpers_normalize_values() -> None:
    assert token_usage_total({"total_tokens": "42"}) == 42
    assert token_usage_total({"tokens": 11}) == 11
    assert cost_total_usd({"estimated_total_usd": "0.013"}) == pytest.approx(0.013)
