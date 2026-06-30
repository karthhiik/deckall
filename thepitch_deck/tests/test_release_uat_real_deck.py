from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


_SCRIPT_PATH = Path(__file__).resolve().parents[1] / "scripts" / "release_uat_real_deck.py"
_SPEC = importlib.util.spec_from_file_location("release_uat_real_deck", _SCRIPT_PATH)
assert _SPEC is not None and _SPEC.loader is not None
_module = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(_module)

ReleaseUatError = _module.ReleaseUatError
validate_export_result = _module.validate_export_result
validate_real_premium_deck = _module.validate_real_premium_deck
validate_visual_qa_result = _module.validate_visual_qa_result
verify_audit_persistence = _module.verify_audit_persistence
premium_release_uat_payload = _module.premium_release_uat_payload
is_generation_status_complete = _module.is_generation_status_complete
fetch_and_validate_deck = _module.fetch_and_validate_deck


def _slides_payload(**project_overrides):
    project = {
        "id": "project_123",
        "title": "Real Premium Deck",
        "mode": "premium",
        "created_from": "ai_v4",
        "input_method": "prompt",
        "generation_state": "completed",
        "slide_count": 2,
        "target_slide_count": 2,
        "export_ready": True,
        "quality_state": "ready",
        "export_blockers": [],
    }
    project.update(project_overrides)
    return {
        "project": project,
        "slides": [{"index": 0, "headline": "One"}, {"index": 1, "headline": "Two"}],
    }


def test_validate_real_premium_deck_accepts_completed_ai_v4_deck() -> None:
    result = validate_real_premium_deck(_slides_payload())
    assert result["mode"] == "premium"
    assert result["created_from"] == "ai_v4"
    assert result["input_method"] == "prompt"
    assert result["slide_count"] == 2


def test_premium_release_uat_payload_uses_complete_structured_input() -> None:
    payload = premium_release_uat_payload()
    structured = payload["premium_structured_input"]

    assert payload["mode"] == "premium"
    assert payload["input_method"] == "structured"
    assert "premium_prompt_input" not in payload
    assert structured["company"]["name"] == "Barise Match Intelligence"
    assert structured["financials"]["custom_metrics"]["Visible match floor"]
    assert structured["market"]["sources"]
    assert "made-up revenue" in structured["content_directives"]["avoid_topics"]


def test_generation_status_complete_accepts_background_task_idle_completion() -> None:
    assert is_generation_status_complete({
        "status": "idle",
        "progress": 100,
        "message": "Complete - score 8.0/10",
        "drafted_slide_count": 10,
        "target_slide_count": 10,
    })


def test_generation_status_complete_rejects_incomplete_idle_status() -> None:
    assert not is_generation_status_complete({
        "status": "idle",
        "progress": 80,
        "message": "Running design_director",
    })


def test_validate_real_premium_deck_rejects_standard_deck() -> None:
    with pytest.raises(ReleaseUatError, match="premium deck"):
        validate_real_premium_deck(_slides_payload(mode="standard"))


def test_validate_real_premium_deck_rejects_fixture_like_input() -> None:
    with pytest.raises(ReleaseUatError, match="fixture-like"):
        validate_real_premium_deck(_slides_payload(input_method="v4_dev_fixture"))


def test_validate_real_premium_deck_rejects_incomplete_generation() -> None:
    with pytest.raises(ReleaseUatError, match="completed generation_state"):
        validate_real_premium_deck(_slides_payload(generation_state="generating_content"))


def test_fetch_and_validate_deck_waits_for_background_metadata_lag(monkeypatch) -> None:
    stale = _slides_payload(
        generation_state="idle",
        slide_count=0,
        export_ready=None,
        quality_state=None,
    )
    ready = _slides_payload()
    calls = [stale, ready]

    def fake_fetch_deck_payload(*_args, **_kwargs):
        return calls.pop(0)

    monkeypatch.setattr(_module, "fetch_deck_payload", fake_fetch_deck_payload)
    validation, payload = fetch_and_validate_deck(
        object(),
        "project_123",
        auth_token=None,
        timeout_seconds=5,
        poll_seconds=0.01,
    )

    assert payload is ready
    assert validation["generation_state"] == "completed"


def test_validate_real_premium_deck_rejects_slide_count_mismatch() -> None:
    with pytest.raises(ReleaseUatError, match="does not match"):
        validate_real_premium_deck(_slides_payload(slide_count=3))


def test_validate_real_premium_deck_rejects_quality_blocked_project() -> None:
    with pytest.raises(ReleaseUatError, match="export-ready"):
        validate_real_premium_deck(_slides_payload(export_ready=False, quality_state="blocked"))


def test_validate_real_premium_deck_rejects_unresolved_placeholders() -> None:
    payload = _slides_payload()
    payload["slides"][1]["headline"] = "Data Required"
    with pytest.raises(ReleaseUatError, match="unresolved user-input"):
        validate_real_premium_deck(payload)


def test_validate_real_premium_deck_rejects_requires_user_input_flag() -> None:
    payload = _slides_payload()
    payload["slides"][0]["requires_user_input"] = True
    with pytest.raises(ReleaseUatError, match="requires_user_input"):
        validate_real_premium_deck(payload)


def test_validate_visual_qa_result_requires_passed_loop() -> None:
    result = validate_visual_qa_result({
        "loop_status": "passed_without_repair",
        "repair_passes_done": 0,
        "report": {
            "passed": True,
            "status": "passed",
            "score": 96,
            "issues": [],
        },
    })
    assert result["passed"] is True
    assert result["loop_status"] == "passed_without_repair"


def test_validate_visual_qa_result_rejects_needs_review() -> None:
    with pytest.raises(ReleaseUatError, match="did not pass"):
        validate_visual_qa_result({
            "loop_status": "needs_review",
            "report": {"passed": False, "status": "needs_review", "score": 40},
        })


def test_validate_export_result_accepts_manifested_pdf() -> None:
    result = validate_export_result(
        "pdf",
        b"%PDF-1.7\n" + (b"0" * 300),
        {
            "content-type": "application/pdf",
            "content-disposition": 'attachment; filename="deck.pdf"',
            "x-barise-visual-qa-manifest-id": "manifest_pdf",
            "x-barise-visual-qa-state": "ready",
            "x-barise-visual-qa-score": "96",
        },
    )
    assert result["manifest_id"] == "manifest_pdf"
    assert result["filename"] == "deck.pdf"
    assert result["visual_qa_score"] == 96


def test_validate_export_result_rejects_missing_manifest_header() -> None:
    with pytest.raises(ReleaseUatError, match="missing visual QA manifest"):
        validate_export_result(
            "pptx",
            b"PK" + (b"0" * 2000),
            {
                "content-type": (
                    "application/vnd.openxmlformats-officedocument."
                    "presentationml.presentation"
                ),
                "x-barise-visual-qa-state": "ready",
                "x-barise-visual-qa-score": "96",
            },
        )


def test_verify_audit_persistence_matches_export_manifests_and_artifacts() -> None:
    exports = [
        {"format": "pdf", "manifest_id": "manifest_pdf"},
        {"format": "pptx", "manifest_id": "manifest_pptx"},
    ]
    audit = {
        "ok": True,
        "manifests": [
            {"manifest_id": "manifest_pdf"},
            {"manifest_id": "manifest_pptx"},
        ],
        "artifacts": [
            {"manifest_id": "manifest_pdf", "artifact_format": "pdf"},
            {"manifest_id": "manifest_pptx", "artifact_format": "pptx"},
        ],
        "counts": {"manifests": 2, "artifacts": 2},
    }
    details = {
        "manifest_pdf": {
            "ok": True,
            "manifest": {"manifest_id": "manifest_pdf"},
            "artifacts": [{"manifest_id": "manifest_pdf", "artifact_format": "pdf"}],
        },
        "manifest_pptx": {
            "ok": True,
            "manifest": {"manifest_id": "manifest_pptx"},
            "artifacts": [{"manifest_id": "manifest_pptx", "artifact_format": "pptx"}],
        },
    }
    result = verify_audit_persistence(audit, details, exports)
    assert len(result["verified_exports"]) == 2


def test_verify_audit_persistence_rejects_missing_artifact_metadata() -> None:
    with pytest.raises(ReleaseUatError, match="artifact"):
        verify_audit_persistence(
            {
                "ok": True,
                "manifests": [{"manifest_id": "manifest_pdf"}],
                "artifacts": [],
            },
            {
                "manifest_pdf": {
                    "ok": True,
                    "manifest": {"manifest_id": "manifest_pdf"},
                    "artifacts": [],
                }
            },
            [{"format": "pdf", "manifest_id": "manifest_pdf"}],
        )
