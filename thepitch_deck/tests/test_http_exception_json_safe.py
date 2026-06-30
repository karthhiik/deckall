"""Regression: structured HTTPException details that embed non-JSON-native
values (datetime / ObjectId) must serialise to their real status code, not 500.

Reproduces the live failure where ``upload_slide_image`` -> ``patch_slide``
raised a ``stale_slide_version`` 409 whose detail carried the live slide doc
(``updated_at`` is a ``datetime``). FastAPI's default handler used plain
``json.dumps`` and crashed the response into a 500.
"""

from __future__ import annotations

from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from main import _json_safe_http_exception_handler
from starlette.exceptions import HTTPException as StarletteHTTPException


def _app() -> FastAPI:
    app = FastAPI()
    app.add_exception_handler(StarletteHTTPException, _json_safe_http_exception_handler)

    @app.get("/datetime-detail")
    async def _datetime_detail():
        raise HTTPException(
            status_code=409,
            detail={
                "code": "stale_slide_version",
                "current_slide": {
                    "id": "abc123",
                    "version": 1,
                    "updated_at": datetime(2026, 6, 18, 20, 2, 32, tzinfo=timezone.utc),
                },
            },
        )

    @app.get("/string-detail")
    async def _string_detail():
        raise HTTPException(status_code=422, detail="links must be a list")

    return app


def test_datetime_in_detail_returns_409_not_500() -> None:
    client = TestClient(_app())
    resp = client.get("/datetime-detail")

    assert resp.status_code == 409
    body = resp.json()
    detail = body["detail"]
    assert detail["code"] == "stale_slide_version"
    # The datetime is encoded to an ISO-8601 string rather than crashing.
    assert detail["current_slide"]["updated_at"].startswith("2026-06-18T20:02:32")


def test_string_detail_preserved() -> None:
    client = TestClient(_app())
    resp = client.get("/string-detail")

    assert resp.status_code == 422
    assert resp.json() == {"detail": "links must be a list"}
