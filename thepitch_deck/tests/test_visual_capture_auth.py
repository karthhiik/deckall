from app.routers.v4_editor import _capture_auth_token_for_request


def test_dev_owned_project_gets_capture_token_even_with_production_env(monkeypatch) -> None:
    monkeypatch.setattr("app.routers.v4_editor.settings.ENVIRONMENT", "production", raising=False)

    token = _capture_auth_token_for_request(None, {"user_id": "dev-test-user"})

    assert token == "dev-test-user-capture"


def test_real_production_project_without_auth_does_not_get_capture_token(monkeypatch) -> None:
    monkeypatch.setattr("app.routers.v4_editor.settings.ENVIRONMENT", "production", raising=False)

    token = _capture_auth_token_for_request(None, {"user_id": "real-user-1"})

    assert token is None
