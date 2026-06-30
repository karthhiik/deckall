"""Backend visual-QA release gate for V4 export/share.

These tests protect M9: direct Server4 export/share API calls must use the
same persisted visual-QA state as the Press UI before releasing artifacts.
"""

from __future__ import annotations

import inspect
import json
from typing import Any

import pytest
from fastapi import HTTPException

from app.routers import v4_editor, v4_share
from app.services.v4.visual_qa_gate import (
    assert_visual_qa_allows_release,
    build_visual_qa_release_artifact,
    build_visual_qa_manifest,
    build_visual_qa_release_observability,
    cleanup_visual_qa_release_audit_records,
    find_visual_qa_manifest,
    list_visual_qa_manifests,
    list_visual_qa_release_artifacts,
    persist_visual_qa_manifest,
    prune_visual_qa_release_audit_records,
    visual_qa_gate_from_project,
    visual_qa_manifest_headers,
)


def _project(**overrides: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "_id": "project_123",
        "visual_pixel_qa": {
            "status": "passed",
            "passed": True,
            "score": 96,
            "summary": "rendered QA passed",
            "captured_at": "2026-06-08T10:00:00+00:00",
            "slide_reports": [],
            "issues": [],
        },
        "visual_pixel_qa_status": "passed",
        "visual_pixel_qa_score": 96,
        "visual_pixel_qa_loop_status": "passed_without_repair",
        "visual_pixel_qa_repair_count": 0,
        "visual_pixel_qa_iterations": [],
    }
    doc.update(overrides)
    return doc


def test_unknown_visual_qa_warns_but_does_not_block_legacy_decks() -> None:
    gate = visual_qa_gate_from_project({"_id": "legacy_deck"})
    assert gate.state == "unknown"
    assert gate.blocked is False


def test_needs_review_visual_qa_blocks_release() -> None:
    project = _project(
        visual_pixel_qa={
            "status": "needs_review",
            "passed": False,
            "score": 51,
            "issues": [{"code": "near_blank_render"}],
        },
        visual_pixel_qa_status="needs_review",
        visual_pixel_qa_loop_status="repair_failed",
    )
    with pytest.raises(HTTPException) as exc:
        assert_visual_qa_allows_release(project)
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "release_blocked_visual_qa"
    assert exc.value.detail["visual_qa_gate"]["blocked"] is True


def test_passed_visual_qa_with_remaining_notes_allows_with_warning_state() -> None:
    project = _project(
        visual_pixel_qa={
            "status": "passed",
            "passed": True,
            "score": 89,
            "issues": [{"code": "minor_edge_density"}],
            "slide_reports": [{"issues": [{"code": "low_margin"}]}],
        },
        visual_pixel_qa_score=89,
    )
    gate = assert_visual_qa_allows_release(project)
    assert gate.blocked is False
    assert gate.state == "warning"
    assert gate.issue_count == 2


def test_visual_qa_manifest_is_auditable_and_header_safe() -> None:
    manifest = build_visual_qa_manifest(
        _project(),
        action="export",
        artifact_format="pdf",
        artifact_size_bytes=1234,
    )
    assert manifest["schema_version"] == 1
    assert manifest["action"] == "export"
    assert manifest["artifact_format"] == "pdf"
    assert manifest["artifact_size_bytes"] == 1234
    assert manifest["gate"]["state"] == "ready"
    assert manifest["manifest_id"]

    headers = visual_qa_manifest_headers(manifest)
    assert headers["X-Barise-Visual-QA-State"] == "ready"
    assert headers["X-Barise-Visual-QA-Score"] == "96"
    assert headers["X-Barise-Visual-QA-Manifest-Id"] == manifest["manifest_id"]


def test_release_artifact_metadata_links_to_visual_qa_manifest() -> None:
    project = _project()
    manifest = build_visual_qa_manifest(project, action="export", artifact_format="pdf")
    artifact = build_visual_qa_release_artifact(
        project,
        manifest,
        artifact_format="pdf",
        filename="ready_deck.pdf",
        media_type="application/pdf",
        artifact_size_bytes=2048,
    )

    assert artifact["manifest_id"] == manifest["manifest_id"]
    assert artifact["artifact_format"] == "pdf"
    assert artifact["artifact_size_bytes"] == 2048
    assert artifact["retention"]["max_records_per_project"] == 20
    assert artifact["artifact_id"]


@pytest.mark.asyncio
async def test_persist_visual_qa_manifest_updates_last_and_history() -> None:
    calls: list[tuple[dict[str, Any], dict[str, Any]]] = []

    class _Presentations:
        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            calls.append((query, update))

    class _Db:
        presentations = _Presentations()

    manifest = build_visual_qa_manifest(_project(), action="share", share_id="share_123")
    await persist_visual_qa_manifest(_Db(), "project_123", manifest, action="share")

    assert calls[0][0] == {"_id": "project_123"}
    update = calls[0][1]
    assert update["$set"]["last_visual_qa_share_manifest"]["manifest_id"] == manifest["manifest_id"]
    assert update["$push"]["visual_qa_share_manifests"]["$slice"] == -20


@pytest.mark.asyncio
async def test_persist_export_manifest_also_records_artifact_metadata() -> None:
    calls: list[tuple[dict[str, Any], dict[str, Any]]] = []

    class _Presentations:
        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            calls.append((query, update))

    class _Db:
        presentations = _Presentations()

    project = _project()
    manifest = build_visual_qa_manifest(project, action="export", artifact_format="pptx")
    artifact = build_visual_qa_release_artifact(
        project,
        manifest,
        artifact_format="pptx",
        filename="ready_deck.pptx",
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        artifact_size_bytes=4096,
    )
    await persist_visual_qa_manifest(_Db(), "project_123", manifest, action="export", artifact=artifact)

    update = calls[0][1]
    assert update["$set"]["last_visual_qa_export_manifest"]["manifest_id"] == manifest["manifest_id"]
    assert update["$push"]["visual_qa_export_manifests"]["$slice"] == -20
    assert update["$push"]["visual_qa_export_artifacts"]["$each"][0]["manifest_id"] == manifest["manifest_id"]
    assert update["$push"]["visual_qa_export_artifacts"]["$slice"] == -20


def test_manifest_list_lookup_and_artifact_filtering_are_deduped() -> None:
    export_manifest = build_visual_qa_manifest(_project(), action="export", artifact_format="pdf")
    share_manifest = build_visual_qa_manifest(_project(), action="share", share_id="share_123")
    artifact = build_visual_qa_release_artifact(
        _project(),
        export_manifest,
        artifact_format="pdf",
        filename="ready_deck.pdf",
        media_type="application/pdf",
        artifact_size_bytes=2048,
    )
    project = _project(
        visual_qa_export_manifests=[export_manifest],
        last_visual_qa_export_manifest=export_manifest,
        visual_qa_share_manifests=[share_manifest],
        visual_qa_export_artifacts=[artifact],
    )

    manifests = list_visual_qa_manifests(project, action="all", limit=10)
    assert {item["manifest_id"] for item in manifests} == {
        export_manifest["manifest_id"],
        share_manifest["manifest_id"],
    }
    assert find_visual_qa_manifest(project, export_manifest["manifest_id"]) == export_manifest
    assert list_visual_qa_release_artifacts(
        project,
        action="export",
        manifest_id=export_manifest["manifest_id"],
    )[0]["artifact_id"] == artifact["artifact_id"]


def test_v4_export_and_share_routes_are_wired_to_visual_qa_gate() -> None:
    for route_fn in (
        v4_editor.export_project_pptx,
        v4_editor.export_project_pdf,
        v4_editor.export_project_docx,
        v4_editor.export_project_json,
    ):
        src = inspect.getsource(route_fn)
        assert "assert_visual_qa_allows_release(proj)" in src
        assert "VISUAL_QA_PROJECT_PROJECTION" in src
        assert "visual_qa_manifest_headers" in src

    share_src = inspect.getsource(v4_share.create_project_share)
    assert "assert_visual_qa_allows_release(project)" in share_src
    assert "visual_qa_manifest" in share_src
    assert "persist_visual_qa_manifest" in share_src

    audit_src = inspect.getsource(v4_editor.get_visual_qa_release_audit)
    assert "list_visual_qa_manifests" in audit_src
    assert "list_visual_qa_release_artifacts" in audit_src


def test_pdf_export_uses_studio_screenshot_path() -> None:
    src = inspect.getsource(v4_editor.export_project_pdf)
    assert "capture_deck_screenshots" in src
    assert "build_pdf_from_screenshots" in src
    # Retina-scale capture for crisp, faithful export output.
    assert "device_scale_factor=2.0" in src
    assert "V4PDFBuilder" not in src


def test_pptx_export_uses_studio_screenshot_path() -> None:
    # PPTX must use the SAME rendered-canvas screenshot path as PDF/DOCX so the
    # downloaded deck is pixel-faithful to what the user saved (no native
    # python-pptx reconstruction that diverges from the live render).
    src = inspect.getsource(v4_editor.export_project_pptx)
    assert "capture_deck_screenshots_strict" in src
    assert "build_pptx_from_screenshots" in src
    # The native python-pptx reconstruction must no longer be imported or called
    # (a context-only mention in a comment is fine).
    assert "import V4PptxBuilder" not in src
    assert "V4PptxBuilder(" not in src
    assert "export_render_incomplete" in src


@pytest.mark.asyncio
async def test_direct_export_route_blocks_failed_visual_qa_before_slide_fetch() -> None:
    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="dev-test-user",
                title="Blocked Deck",
                export_ready=True,
                visual_pixel_qa={
                    "status": "needs_review",
                    "passed": False,
                    "score": 40,
                    "issues": [{"code": "edge_clipping"}],
                },
                visual_pixel_qa_status="needs_review",
                visual_pixel_qa_loop_status="repair_failed",
            )

    class _Slides:
        def find(self, query: dict[str, Any]) -> "_Slides":
            raise AssertionError("export should block before fetching slide documents")

    class _Db:
        presentations = _Presentations()
        slides = _Slides()

    with pytest.raises(HTTPException) as exc:
        await v4_editor.export_project_pptx("project_123", user=None, db=_Db())
    assert exc.value.status_code == 409
    assert exc.value.detail["code"] == "release_blocked_visual_qa"


@pytest.mark.asyncio
async def test_json_export_runs_visual_qa_preflight_when_state_is_unknown(monkeypatch: pytest.MonkeyPatch) -> None:
    measured_project = _project(
        user_id="dev-test-user",
        title="Measured Deck",
        company_name="Barise",
        purpose="Pitch",
        narrative_arc="clear arc",
        industry="AI",
        design_tokens={"colors": {"accent": "#38bdf8"}},
    )
    initial_project = {
        "_id": "project_123",
        "user_id": "dev-test-user",
        "title": "Measured Deck",
        "company_name": "Barise",
        "purpose": "Pitch",
        "narrative_arc": "clear arc",
        "industry": "AI",
        "design_tokens": {"colors": {"accent": "#38bdf8"}},
    }
    preflight_calls: list[dict[str, Any]] = []
    updates: list[tuple[dict[str, Any], dict[str, Any]]] = []

    async def fake_visual_qa_loop(
        project_id: str,
        body: Any,
        *,
        request: Any = None,
        user: dict[str, Any] | None = None,
        db: Any = None,
    ) -> dict[str, Any]:
        preflight_calls.append({
            "project_id": project_id,
            "auto_repair": body.auto_repair,
            "repair_iterations": body.repair_iterations,
            "rerun_after_repair": body.rerun_after_repair,
            "per_slide_timeout_s": body.per_slide_timeout_s,
        })
        return {
            "ok": True,
            "report": measured_project["visual_pixel_qa"],
            "loop_status": "passed_without_repair",
        }

    monkeypatch.setattr(v4_editor, "run_visual_pixel_qa_loop", fake_visual_qa_loop)

    class _Presentations:
        def __init__(self) -> None:
            self.read_count = 0

        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            self.read_count += 1
            return initial_project if self.read_count == 1 else measured_project

        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            updates.append((query, update))

    class _SlidesCursor:
        def sort(self, field: str, direction: int) -> "_SlidesCursor":
            return self

        async def to_list(self, length: int) -> list[dict[str, Any]]:
            return [{
                "_id": "slide_1",
                "project_id": "project_123",
                "index": 0,
                "intent": "cover",
                "layout": "TitleHero",
                "headline": "Measured Deck",
                "bullets": [],
            }]

    class _Slides:
        def find(self, query: dict[str, Any]) -> _SlidesCursor:
            return _SlidesCursor()

    class _Db:
        presentations = _Presentations()
        slides = _Slides()

    response = await v4_editor.export_project_json("project_123", user=None, db=_Db())
    payload = json.loads(response.body.decode("utf-8"))

    assert preflight_calls == [{
        "project_id": "project_123",
        "auto_repair": True,
        "repair_iterations": 1,
        "rerun_after_repair": True,
        "per_slide_timeout_s": 20.0,
    }]
    assert response.headers["X-Barise-Visual-QA-State"] == "ready"
    assert response.headers["X-Barise-Visual-QA-Score"] == "96"
    assert payload["visual_qa_manifest"]["gate"]["state"] == "ready"
    assert payload["visual_qa_manifest"]["visual_pixel_qa"]["status"] == "passed"
    assert updates[0][1]["$set"]["last_visual_qa_export_manifest"]["gate"]["state"] == "ready"


@pytest.mark.asyncio
async def test_share_route_stores_visual_qa_manifest_on_success() -> None:
    inserted_docs: list[dict[str, Any]] = []
    presentation_updates: list[tuple[dict[str, Any], dict[str, Any]]] = []

    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="dev-test-user",
                title="Ready Deck",
                mode="premium",
                company_name="Barise",
                compiled_slides=[{"index": 0, "headline": "Ready"}],
                design_tokens={},
                slide_count=1,
            )

        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            presentation_updates.append((query, update))

    class _ShareLinks:
        async def insert_one(self, doc: dict[str, Any]) -> None:
            inserted_docs.append(doc)

    class _Db:
        presentations = _Presentations()
        share_links = _ShareLinks()

    result = await v4_share.create_project_share(
        "project_123",
        v4_share._ShareCreateBody(),
        user=None,
        db=_Db(),
    )

    assert result["ok"] is True
    assert inserted_docs[0]["visual_qa_manifest"]["action"] == "share"
    assert inserted_docs[0]["visual_qa_manifest"]["gate"]["state"] == "ready"
    assert result["link"]["visual_qa_manifest"]["manifest_id"]
    assert presentation_updates[0][1]["$set"]["last_visual_qa_share_manifest"]["action"] == "share"


@pytest.mark.asyncio
async def test_visual_qa_audit_endpoint_returns_manifests_and_artifacts() -> None:
    export_manifest = build_visual_qa_manifest(_project(), action="export", artifact_format="pdf")
    artifact = build_visual_qa_release_artifact(
        _project(),
        export_manifest,
        artifact_format="pdf",
        filename="ready_deck.pdf",
        media_type="application/pdf",
        artifact_size_bytes=2048,
    )

    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="owner_123",
                title="Audit Deck",
                slide_count=1,
                last_visual_qa_export_manifest=export_manifest,
                visual_qa_export_manifests=[export_manifest],
                visual_qa_export_artifacts=[artifact],
            )

    class _Db:
        presentations = _Presentations()

    result = await v4_editor.get_visual_qa_release_audit(
        "project_123",
        action="export",
        user={"user_id": "admin_1", "role": "admin"},
        db=_Db(),
    )

    assert result["ok"] is True
    assert result["owner_user_id"] == "owner_123"
    assert result["counts"] == {"manifests": 1, "artifacts": 1}
    assert result["manifests"][0]["manifest_id"] == export_manifest["manifest_id"]
    assert result["artifacts"][0]["manifest_id"] == export_manifest["manifest_id"]


@pytest.mark.asyncio
async def test_visual_qa_manifest_lookup_endpoint_returns_linked_artifact() -> None:
    export_manifest = build_visual_qa_manifest(_project(), action="export", artifact_format="json")
    artifact = build_visual_qa_release_artifact(
        _project(),
        export_manifest,
        artifact_format="json",
        filename="ready_deck.barise.json",
        media_type="application/json",
        artifact_size_bytes=512,
    )

    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="dev-test-user",
                visual_qa_export_manifests=[export_manifest],
                visual_qa_export_artifacts=[artifact],
            )

    class _Db:
        presentations = _Presentations()

    result = await v4_editor.get_visual_qa_release_manifest(
        "project_123",
        export_manifest["manifest_id"],
        user=None,
        db=_Db(),
    )

    assert result["manifest"]["manifest_id"] == export_manifest["manifest_id"]
    assert result["artifacts"][0]["artifact_id"] == artifact["artifact_id"]


@pytest.mark.asyncio
async def test_visual_qa_manifest_lookup_endpoint_404s_unknown_id() -> None:
    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(user_id="dev-test-user")

    class _Db:
        presentations = _Presentations()

    with pytest.raises(HTTPException) as exc:
        await v4_editor.get_visual_qa_release_manifest(
            "project_123",
            "missing_manifest",
            user=None,
            db=_Db(),
        )

    assert exc.value.status_code == 404
    assert exc.value.detail["code"] == "visual_qa_manifest_not_found"


def _dated_manifest(action: str, index: int) -> dict[str, Any]:
    manifest = build_visual_qa_manifest(
        _project(),
        action=action,  # type: ignore[arg-type]
        artifact_format="pdf" if action == "export" else None,
        share_id=f"share_{index}" if action == "share" else None,
    )
    manifest["manifest_id"] = f"{action}_manifest_{index:02d}"
    manifest["created_at"] = f"2026-06-08T10:{index:02d}:00+00:00"
    return manifest


def test_visual_qa_release_observability_reports_cleanup_risks() -> None:
    manifests = [_dated_manifest("export", index) for index in range(25)]
    duplicate = dict(manifests[-1])
    duplicate["created_at"] = "2026-06-08T09:00:00+00:00"
    artifact = build_visual_qa_release_artifact(
        _project(),
        manifests[-1],
        artifact_format="pdf",
        filename="latest.pdf",
        media_type="application/pdf",
        artifact_size_bytes=2048,
    )
    orphan_artifact = dict(artifact)
    orphan_artifact["artifact_id"] = "artifact_orphan"
    orphan_artifact["manifest_id"] = "missing_manifest"
    project = _project(
        visual_qa_export_manifests=[*manifests, duplicate],
        last_visual_qa_export_manifest=manifests[-1],
        visual_qa_export_artifacts=[artifact, orphan_artifact],
    )

    observability = build_visual_qa_release_observability(project)

    assert observability["counts"]["visual_qa_export_manifests"] == 26
    assert observability["issues"]["needs_cleanup"] is True
    assert observability["issues"]["duplicate_records"]["visual_qa_export_manifests"] == 1
    assert observability["issues"]["orphan_artifacts"]["export"] == 1
    assert observability["issues"]["over_retention"]["visual_qa_export_manifests"] == 6
    assert observability["latest_manifest_ids"]["export"] == "export_manifest_24"


def test_prune_visual_qa_release_audit_records_bounds_and_deorphanizes_history() -> None:
    manifests = [_dated_manifest("export", index) for index in range(25)]
    duplicate = dict(manifests[-1])
    artifact = build_visual_qa_release_artifact(
        _project(),
        manifests[-1],
        artifact_format="pdf",
        filename="latest.pdf",
        media_type="application/pdf",
        artifact_size_bytes=2048,
    )
    orphan_artifact = dict(artifact)
    orphan_artifact["artifact_id"] = "artifact_orphan"
    orphan_artifact["manifest_id"] = "missing_manifest"
    project = _project(
        visual_qa_export_manifests=[*manifests, duplicate],
        last_visual_qa_export_manifest=manifests[-1],
        visual_qa_export_artifacts=[artifact, orphan_artifact],
    )

    plan = prune_visual_qa_release_audit_records(project)
    retained = plan["sets"]["visual_qa_export_manifests"]
    retained_ids = {item["manifest_id"] for item in retained}

    assert plan["changed"] is True
    assert len(retained) == 20
    assert "export_manifest_24" in retained_ids
    assert "export_manifest_00" not in retained_ids
    assert plan["removed"]["visual_qa_export_manifests"] == 6
    assert plan["removed"]["visual_qa_export_artifacts"] == 1
    assert plan["sets"]["visual_qa_export_artifacts"][0]["manifest_id"] == "export_manifest_24"
    assert plan["cleanup_record"]["changed"] is True
    assert plan["observability_after"]["issues"]["needs_cleanup"] is False


@pytest.mark.asyncio
async def test_cleanup_visual_qa_release_audit_records_persists_cleanup_plan() -> None:
    manifests = [_dated_manifest("export", index) for index in range(22)]
    updates: list[tuple[dict[str, Any], dict[str, Any]]] = []

    class _Presentations:
        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            updates.append((query, update))

    class _Db:
        presentations = _Presentations()

    project = _project(visual_qa_export_manifests=manifests)
    result = await cleanup_visual_qa_release_audit_records(_Db(), "project_123", project)

    assert result["changed"] is True
    assert result["removed"]["visual_qa_export_manifests"] == 2
    assert updates[0][0] == {"_id": "project_123"}
    assert len(updates[0][1]["$set"]["visual_qa_export_manifests"]) == 20
    assert updates[0][1]["$set"]["last_visual_qa_release_audit_cleanup"]["changed"] is True


@pytest.mark.asyncio
async def test_visual_qa_observability_endpoint_returns_release_record_health() -> None:
    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="dev-test-user",
                visual_qa_export_manifests=[_dated_manifest("export", 1)],
            )

    class _Db:
        presentations = _Presentations()

    result = await v4_editor.get_visual_qa_release_observability(
        "project_123",
        user=None,
        db=_Db(),
    )

    assert result["ok"] is True
    assert result["observability"]["counts"]["visual_qa_export_manifests"] == 1
    assert result["observability"]["issues"]["needs_cleanup"] is False


@pytest.mark.asyncio
async def test_visual_qa_cleanup_endpoint_returns_auditable_before_after_counts() -> None:
    updates: list[tuple[dict[str, Any], dict[str, Any]]] = []

    class _Presentations:
        async def find_one(self, query: dict[str, Any], projection: dict[str, Any] | None = None) -> dict[str, Any]:
            return _project(
                user_id="dev-test-user",
                visual_qa_export_manifests=[_dated_manifest("export", index) for index in range(22)],
            )

        async def update_one(self, query: dict[str, Any], update: dict[str, Any]) -> None:
            updates.append((query, update))

    class _Db:
        presentations = _Presentations()

    result = await v4_editor.cleanup_visual_qa_release_audit(
        "project_123",
        user=None,
        db=_Db(),
    )

    assert result["ok"] is True
    assert result["changed"] is True
    assert result["before_counts"]["visual_qa_export_manifests"] == 22
    assert result["after_counts"]["visual_qa_export_manifests"] == 20
    assert updates[0][1]["$set"]["last_visual_qa_release_audit_cleanup"]["retention_limit"] == 20
