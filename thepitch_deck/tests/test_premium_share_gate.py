"""Release-1 R1-share-gate: a premium deck (server-verified entitlement) is
shareable even when the caller's JWT role isn't 'premium'. Security gate G4:
the decision is made from the server-written ``payment`` field, never from the
client-settable ``mode``.
"""

from __future__ import annotations

import importlib

from app.routers.v4_editor import (
    _can_use_premium_features,
    _is_premium_user,
    _project_has_premium_entitlement,
)
from app.config import settings


def _premium_payment() -> dict:
    return {
        "source": "server1_entitlement",
        "mode": "premium",
        "user_id": "u1",
        "reservation_id": "r1",
        "generation_id": "g1",
        "service_key": "deck_builder",
        "token_id": "t1",
    }


def test_role_premium_passes() -> None:
    assert _is_premium_user({"role": "premium"}) is True
    assert _can_use_premium_features({"role": "premium"}, None) is True


def test_server_verified_premium_deck_is_shareable_without_premium_role() -> None:
    proj = {"mode": "premium", "payment": _premium_payment()}
    assert _project_has_premium_entitlement(proj) is True
    assert _can_use_premium_features({"role": "guest"}, proj) is True


def test_client_set_mode_alone_does_not_grant_premium_in_production(monkeypatch) -> None:
    # G4: a deck whose only premium signal is the client-settable `mode` must NOT
    # unlock premium features in production (no server-verified payment).
    monkeypatch.setattr(settings, "ENVIRONMENT", "production", raising=False)
    proj_mode_only = {"mode": "premium"}  # no payment block
    assert _project_has_premium_entitlement(proj_mode_only) is False
    assert _can_use_premium_features({"role": "guest"}, proj_mode_only) is False


def test_non_premium_payment_source_rejected_in_production(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production", raising=False)
    proj = {"mode": "premium", "payment": {"source": "client", "mode": "premium"}}
    assert _project_has_premium_entitlement(proj) is False
    assert _can_use_premium_features({"role": "guest"}, proj) is False


def test_standard_payment_mode_rejected(monkeypatch) -> None:
    monkeypatch.setattr(settings, "ENVIRONMENT", "production", raising=False)
    proj = {"payment": {"source": "server1_entitlement", "mode": "standard"}}
    assert _project_has_premium_entitlement(proj) is False
    assert _can_use_premium_features({"role": "guest"}, proj) is False


def test_dev_env_parity_allows_premium(monkeypatch) -> None:
    # Generation lets any authenticated user use premium outside production;
    # the share gate must not contradict that.
    monkeypatch.setattr(settings, "ENVIRONMENT", "development", raising=False)
    assert _can_use_premium_features({"role": "guest"}, {"mode": "standard"}) is True
