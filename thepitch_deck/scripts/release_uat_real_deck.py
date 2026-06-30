"""Real premium-deck release UAT for Server4.

This script is intentionally strict. It either generates a premium deck through
the public V4 API or validates a caller-supplied project id, then runs the real
Pixel QA loop, exports PDF/PPTX, and proves the export manifest ids can be read
back through Server4's public audit/manifest endpoints.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import time
from pathlib import Path
from typing import Any, Mapping

import httpx


PASSING_VISUAL_QA_STATES = {"passed", "pass", "passed_without_repair", "repaired_and_passed"}
PASSING_LOOP_STATES = {"passed_without_repair", "repaired_and_passed"}
REAL_GENERATION_STATES = {"completed", "ready_for_editing"}
FIXTURE_INPUT_MARKERS = {"fixture", "mock", "demo", "sample", "test"}
BLOCKING_QUALITY_STATES = {"blocked", "failed", "needs_review", "not_ready"}
UNRESOLVED_PLACEHOLDER_MARKERS = {
    "data required",
    "awaiting input",
    "missing data point",
    "needs specific evidence",
}
EXPORT_MIN_BYTES = {"pdf": 200, "pptx": 1000, "docx": 1000}
EXPORT_MEDIA_TYPES = {
    "pdf": "application/pdf",
    "pptx": "application/vnd.openxmlformats-officedocument.presentationml.presentation",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


class ReleaseUatError(RuntimeError):
    """Raised when a release UAT invariant fails."""


def is_generation_status_complete(status: Mapping[str, Any]) -> bool:
    """Return whether Server4 has finished a generated deck.

    Server4 can report background-task completions as status="idle" with
    progress=100 after the production-quality gate has landed. The release
    harness still validates the deck through the slides endpoint immediately
    after this check, so accepting this shape does not bypass export readiness.
    """

    state = str(status.get("status") or "").strip().lower()
    if state in REAL_GENERATION_STATES:
        return True
    progress = _coerce_int(status.get("progress"))
    message = str(status.get("message") or "").strip().lower()
    return state == "idle" and progress >= 100 and message.startswith("complete")


def _now_stamp() -> str:
    return dt.datetime.now(dt.timezone.utc).strftime("%Y%m%d_%H%M%S")


def _json_default(value: Any) -> str:
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2, default=_json_default),
        encoding="utf-8",
    )


def _write_text(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def _write_bytes(path: Path, payload: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _auth_headers(token: str | None) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"} if token else {}


def _request_json(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    auth_token: str | None = None,
    **kwargs: Any,
) -> Any:
    headers = dict(kwargs.pop("headers", {}) or {})
    headers.update(_auth_headers(auth_token))
    try:
        response = client.request(method, path, headers=headers, **kwargs)
    except httpx.RequestError as exc:
        raise ReleaseUatError(f"{method} {path} request failed: {exc}") from exc
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        body = response.text[:2000]
        raise ReleaseUatError(f"{method} {path} failed: {response.status_code} {body}") from exc
    if not response.content:
        return None
    try:
        return response.json()
    except ValueError as exc:
        raise ReleaseUatError(f"{method} {path} did not return JSON") from exc


def _header_get(headers: Mapping[str, str], name: str) -> str | None:
    lowered = name.lower()
    for key, value in headers.items():
        if key.lower() == lowered:
            return value
    return None


def _coerce_int(value: Any) -> int:
    if isinstance(value, bool):
        return 0
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0


def _coerce_float(value: Any) -> float | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _slug_filename(value: str, fallback: str) -> str:
    name = Path(value or fallback).name
    name = re.sub(r"[^A-Za-z0-9_.-]+", "_", name).strip("._")
    return name or fallback


def _filename_from_content_disposition(value: str | None, fallback: str) -> str:
    if not value:
        return fallback
    match = re.search(r'filename="?([^";]+)"?', value)
    if not match:
        return fallback
    return _slug_filename(match.group(1), fallback)


def premium_release_uat_payload() -> dict[str, Any]:
    """Return a real premium V4 generation request.

    The content is self-contained so UAT does not depend on web research or
    paid image generation. It still exercises the premium prompt pipeline.
    """

    return {
        "mode": "premium",
        "input_method": "structured",
        "premium_structured_input": {
            "topic": "Barise Match Intelligence release deck",
            "description": (
                "Create a premium release-readiness deck for Barise Match Intelligence, "
                "the Barise workspace's AI matchmaking SaaS. Use only the structured "
                "facts in this request. Do not invent revenue, customers, individual "
                "team names, external market sizing, or funding terms."
            ),
            "purpose": "strategic_partnership",
            "audience": "technical investors, founder operators, and strategic partners",
            "audience_sophistication": "investor",
            "slide_count": 10,
            "writing_style": "yc_crisp",
            "company": {
                "name": "Barise Match Intelligence",
                "tagline": "Continuous evidence-backed matching for founders, investors, mentors, startups, companies, students, and startup-mentors.",
                "industry": "AI Matchmaking SaaS",
                "stage": "n/a",
                "team_size": 1,
            },
            "financials": {
                "custom_metrics": {
                    "Daily surfaced-card target": "5 high-confidence opportunities per active user",
                    "Expanded candidate-store target": "1000+ candidates per user and relationship",
                    "Visible match floor": "12 high-confidence matches per user",
                    "Server1 read-path target": "p95 below 200 ms",
                    "Server5 cold-discovery target": "p95 below 3 minutes",
                    "Redis match event channel": "match:events:{user_id}",
                }
            },
            "traction": {
                "key_milestones": [
                    "Server5 FastAPI matchmaking backend defined on port 8005.",
                    "Server1_FastApi proxy/read path defined for user-facing access.",
                    "Frontend match-results surface defined with live SSE updates.",
                    "Connector framework specifies kill-switch, consent, governor, tripwire, and vault stages.",
                    "Hybrid retrieval plan uses BM25, Chroma dense retrieval, and reciprocal-rank fusion.",
                ],
                "growth_metrics": {
                    "candidate funnel input": "top 1500 retrieved candidates",
                    "cross-encoder shortlist": "top 200 candidates",
                    "MMR diversity lambda": "0.72",
                },
            },
            "market": {
                "target_segment": (
                    "Founders, investors, mentors, startups, companies, students, and startup-mentors "
                    "who need reciprocal, evidence-backed relationship discovery rather than static lists."
                ),
                "sources": [
                    "docs/server5/P00_MASTER_PLAN.md",
                    "docs/server5/P08_PHASE_8_HYBRID_DISCOVERY_PLAN.md",
                    "docs/server5/MATCHMAKING_EXPLAINED.md",
                    "AGENTS.md",
                ],
            },
            "competitors": [
                {
                    "name": "Static lead lists",
                    "description": "Manual lists do not continuously refresh reciprocal fit or source-linked evidence.",
                    "strengths": ["simple to understand", "low operational complexity"],
                    "weaknesses": ["stale data", "one-sided qualification", "weak evidence trail"],
                    "differentiator": "Barise scores forward and reverse fit before surfacing the match.",
                },
                {
                    "name": "Generic CRM workflows",
                    "description": "CRMs track relationships after discovery but do not build a real-time discovery stream.",
                    "strengths": ["familiar workflow", "contact history"],
                    "weaknesses": ["manual sourcing", "limited reciprocal scoring", "no connector cascade"],
                    "differentiator": "Barise writes source-linked opportunities into the read path before outreach.",
                },
                {
                    "name": "Ad-hoc web search",
                    "description": "Search produces pages, not ranked match cards with evidence and contactability.",
                    "strengths": ["broad coverage"],
                    "weaknesses": ["requires manual filtering", "no relationship memory", "no anti-fake gate"],
                    "differentiator": "Barise combines retrieval, reranking, anti-fake checks, and relationship memory.",
                },
            ],
            "content_directives": {
                "include_slides": [
                    "title",
                    "overview",
                    "solution",
                    "how_it_works",
                    "technology",
                    "traction",
                    "go-to-market",
                    "competition",
                    "roadmap",
                    "thank_you",
                ],
                "emphasis": [
                    "reciprocal scoring",
                    "source-linked evidence",
                    "hybrid retrieval and reranking",
                    "kill-switchable connector governance",
                    "sub-200 ms Server1 read path",
                ],
                "key_messages": [
                    "Every surfaced match must be reciprocal, source-linked, and anti-fake checked.",
                    "Server5 does cold discovery asynchronously while Server1 keeps the user read path fast.",
                    "The connector cascade is governed by consent, quota caps, tripwires, and kill switches.",
                    "The product is a live match stream, not a static pitch-list export.",
                ],
                "avoid_topics": [
                    "made-up revenue",
                    "fake customer logos",
                    "unverified market size",
                    "invented founder names",
                    "fundraising amount",
                ],
                "tone_keywords": [
                    "technical",
                    "evidence-first",
                    "operator-grade",
                    "precise",
                    "release-ready",
                ],
            },
            "brand": {
                "primary_color": "#2563EB",
                "secondary_color": "#0F172A",
                "accent_color": "#38BDF8",
                "background_color": "#020617",
                "font_heading": "Outfit",
                "font_body": "Inter",
                "font_size_scale": "comfortable",
                "heading_weight": 700,
                "body_weight": 450,
                "line_height_scale": 1.2,
                "letter_spacing_em": 0,
                "brand_guidelines_text": (
                    "Use a premium technical SaaS look: dark canvas, high-contrast text, "
                    "thin grid details, blue/cyan accents, and varied but coherent slide backgrounds."
                ),
            },
            "visual_direction": "technical",
            "effects": {
                "style": "technical",
                "transition": "fade",
                "reveal": "stagger",
                "chartMotion": "none",
                "imageMotion": "none",
                "intensity": "low",
                "autoplay": False,
                "reducedMotionSafe": True,
                "pdfPosterFrame": "final",
            },
            "generate_images": True,
            "generate_notes": True,
        },
    }


def validate_real_premium_deck(slides_payload: Mapping[str, Any]) -> dict[str, Any]:
    project = slides_payload.get("project")
    slides = slides_payload.get("slides")
    if not isinstance(project, Mapping):
        raise ReleaseUatError("slides response is missing project metadata")
    if not isinstance(slides, list):
        raise ReleaseUatError("slides response is missing slides list")

    mode = str(project.get("mode") or "").strip().lower()
    if mode != "premium":
        raise ReleaseUatError(f"release UAT requires a premium deck, got mode={mode or 'missing'}")

    created_from = str(project.get("created_from") or "").strip().lower()
    if created_from != "ai_v4":
        raise ReleaseUatError(
            "release UAT requires a deck generated by the V4 API "
            f"(created_from=ai_v4), got {created_from or 'missing'}"
        )

    input_method = str(project.get("input_method") or "").strip().lower()
    if not input_method:
        raise ReleaseUatError("release UAT requires input_method provenance")
    if any(marker in input_method for marker in FIXTURE_INPUT_MARKERS):
        raise ReleaseUatError(f"release UAT rejected fixture-like input_method={input_method}")

    generation_state = str(project.get("generation_state") or "").strip().lower()
    if generation_state not in REAL_GENERATION_STATES:
        raise ReleaseUatError(
            "release UAT requires completed generation_state, "
            f"got {generation_state or 'missing'}"
        )

    slide_count = _coerce_int(project.get("slide_count"))
    if slide_count <= 0 or len(slides) <= 0:
        raise ReleaseUatError("release UAT requires persisted slide documents")
    if slide_count != len(slides):
        raise ReleaseUatError(
            f"project slide_count={slide_count} does not match slides length={len(slides)}"
        )

    target_slide_count = _coerce_int(project.get("target_slide_count"))
    if target_slide_count and target_slide_count < slide_count:
        raise ReleaseUatError(
            f"target_slide_count={target_slide_count} is lower than persisted slide_count={slide_count}"
        )

    export_ready = project.get("export_ready")
    quality_state = str(project.get("quality_state") or "").strip().lower()
    export_blockers = project.get("export_blockers")
    if export_ready is not True or quality_state in BLOCKING_QUALITY_STATES:
        raise ReleaseUatError(
            "release UAT requires an export-ready deck before artifact checks: "
            f"export_ready={export_ready!r}, quality_state={quality_state or 'missing'}"
        )
    if isinstance(export_blockers, list) and export_blockers:
        raise ReleaseUatError(f"release UAT deck has export blockers: {export_blockers[:5]}")

    unresolved_slides = _find_unresolved_placeholder_slides(slides)
    if unresolved_slides:
        raise ReleaseUatError(
            "release UAT rejected unresolved user-input placeholders: "
            + ", ".join(unresolved_slides[:8])
        )

    return {
        "project_id": str(project.get("id") or ""),
        "title": str(project.get("title") or ""),
        "mode": mode,
        "created_from": created_from,
        "input_method": input_method,
        "generation_state": generation_state,
        "slide_count": slide_count,
        "target_slide_count": target_slide_count or None,
        "export_ready": export_ready,
        "quality_state": quality_state,
    }


def _find_unresolved_placeholder_slides(slides: list[Any]) -> list[str]:
    unresolved: list[str] = []
    fields = ("headline", "subheadline", "body", "speaker_notes")
    for idx, slide in enumerate(slides):
        if not isinstance(slide, Mapping):
            continue
        if slide.get("requires_user_input") is True:
            unresolved.append(f"slide {idx + 1}: requires_user_input=true")
            continue
        text_parts = [str(slide.get(field) or "") for field in fields]
        bullets = slide.get("bullets")
        if isinstance(bullets, list):
            text_parts.extend(str(item) for item in bullets)
        joined = " ".join(text_parts).lower()
        marker = next((item for item in UNRESOLVED_PLACEHOLDER_MARKERS if item in joined), None)
        if marker:
            unresolved.append(f"slide {idx + 1}: {marker}")
    return unresolved


def validate_visual_qa_result(payload: Mapping[str, Any]) -> dict[str, Any]:
    report = payload.get("report")
    if not isinstance(report, Mapping):
        raise ReleaseUatError("visual QA response is missing report")

    status = str(report.get("status") or "").strip().lower()
    loop_status = str(payload.get("loop_status") or "").strip().lower()
    passed = report.get("passed") is True
    if not passed or status not in PASSING_VISUAL_QA_STATES or loop_status not in PASSING_LOOP_STATES:
        raise ReleaseUatError(
            "visual QA did not pass release criteria: "
            f"passed={passed}, status={status or 'missing'}, loop_status={loop_status or 'missing'}"
        )

    return {
        "passed": True,
        "status": status,
        "loop_status": loop_status,
        "score": report.get("score"),
        "issue_count": len(report.get("issues") or []) if isinstance(report.get("issues"), list) else 0,
        "repair_passes_done": payload.get("repair_passes_done"),
    }


def validate_export_result(
    artifact_format: str,
    content: bytes,
    headers: Mapping[str, str],
) -> dict[str, Any]:
    if artifact_format not in {"pdf", "pptx", "docx"}:
        raise ReleaseUatError(f"unsupported export format={artifact_format}")

    min_bytes = EXPORT_MIN_BYTES[artifact_format]
    if len(content) < min_bytes:
        raise ReleaseUatError(
            f"{artifact_format} export is too small: {len(content)} bytes, expected >= {min_bytes}"
        )

    if artifact_format == "pdf" and not content.startswith(b"%PDF"):
        raise ReleaseUatError("PDF export does not start with %PDF")
    if artifact_format in {"pptx", "docx"} and not content.startswith(b"PK"):
        raise ReleaseUatError(f"{artifact_format.upper()} export does not start with ZIP magic PK")

    content_type = (_header_get(headers, "content-type") or "").split(";", 1)[0].strip().lower()
    expected_media_type = EXPORT_MEDIA_TYPES[artifact_format]
    if content_type != expected_media_type:
        raise ReleaseUatError(
            f"{artifact_format} export content-type={content_type or 'missing'}, "
            f"expected {expected_media_type}"
        )

    manifest_id = (_header_get(headers, "x-barise-visual-qa-manifest-id") or "").strip()
    state = (_header_get(headers, "x-barise-visual-qa-state") or "").strip().lower()
    score = _coerce_float(_header_get(headers, "x-barise-visual-qa-score"))
    if not manifest_id:
        raise ReleaseUatError(f"{artifact_format} export is missing visual QA manifest id header")
    if state not in {"ready", "warning"}:
        raise ReleaseUatError(
            f"{artifact_format} export has non-release visual QA state={state or 'missing'}"
        )
    if score is None:
        raise ReleaseUatError(f"{artifact_format} export is missing numeric visual QA score header")

    filename = _filename_from_content_disposition(
        _header_get(headers, "content-disposition"),
        f"server4_release_uat.{artifact_format}",
    )
    return {
        "format": artifact_format,
        "filename": filename,
        "size_bytes": len(content),
        "media_type": content_type,
        "manifest_id": manifest_id,
        "visual_qa_state": state,
        "visual_qa_score": score,
    }


def verify_audit_persistence(
    audit_payload: Mapping[str, Any],
    manifest_details: Mapping[str, Mapping[str, Any]],
    exports: list[Mapping[str, Any]],
) -> dict[str, Any]:
    if audit_payload.get("ok") is not True:
        raise ReleaseUatError("visual QA audit endpoint did not return ok=true")

    manifests = audit_payload.get("manifests")
    artifacts = audit_payload.get("artifacts")
    if not isinstance(manifests, list) or not isinstance(artifacts, list):
        raise ReleaseUatError("visual QA audit response is missing manifests or artifacts")

    manifest_ids = {str(item.get("manifest_id")) for item in manifests if isinstance(item, Mapping)}
    artifact_pairs = {
        (str(item.get("manifest_id")), str(item.get("artifact_format")))
        for item in artifacts
        if isinstance(item, Mapping)
    }

    verified: list[dict[str, Any]] = []
    for export in exports:
        manifest_id = str(export.get("manifest_id") or "")
        artifact_format = str(export.get("format") or "")
        if manifest_id not in manifest_ids:
            raise ReleaseUatError(f"manifest {manifest_id} is missing from audit list")
        if (manifest_id, artifact_format) not in artifact_pairs:
            raise ReleaseUatError(
                f"{artifact_format} artifact for manifest {manifest_id} is missing from audit list"
            )

        detail = manifest_details.get(manifest_id)
        if not isinstance(detail, Mapping) or detail.get("ok") is not True:
            raise ReleaseUatError(f"manifest lookup {manifest_id} did not return ok=true")
        manifest = detail.get("manifest")
        detail_artifacts = detail.get("artifacts")
        if not isinstance(manifest, Mapping) or manifest.get("manifest_id") != manifest_id:
            raise ReleaseUatError(f"manifest lookup {manifest_id} returned the wrong manifest")
        if not isinstance(detail_artifacts, list) or not any(
            isinstance(item, Mapping)
            and item.get("manifest_id") == manifest_id
            and item.get("artifact_format") == artifact_format
            for item in detail_artifacts
        ):
            raise ReleaseUatError(
                f"manifest lookup {manifest_id} is missing {artifact_format} artifact metadata"
            )
        verified.append({
            "manifest_id": manifest_id,
            "format": artifact_format,
            "artifact_count": len(detail_artifacts),
        })

    return {
        "verified_exports": verified,
        "audit_counts": audit_payload.get("counts") or {},
        "retention": audit_payload.get("retention") or {},
    }


def assert_preflight(client: httpx.Client, frontend_origin: str) -> dict[str, Any]:
    health = _request_json(client, "GET", "/health")
    try:
        frontend_response = httpx.get(frontend_origin, timeout=10.0, follow_redirects=True)
        frontend_response.raise_for_status()
    except Exception as exc:  # noqa: BLE001
        raise ReleaseUatError(
            f"frontend origin is not reachable for Pixel QA screenshots: {frontend_origin}"
        ) from exc
    return {
        "server4_health": health,
        "frontend_origin": frontend_origin,
        "frontend_status": frontend_response.status_code,
    }


def generate_premium_deck(
    client: httpx.Client,
    *,
    auth_token: str | None,
    timeout_seconds: int,
    poll_seconds: float,
) -> dict[str, Any]:
    started = _request_json(
        client,
        "POST",
        "/api/v4/generate",
        auth_token=auth_token,
        json=premium_release_uat_payload(),
        timeout=60.0,
    )
    if not isinstance(started, Mapping) or not started.get("project_id"):
        raise ReleaseUatError("generation response did not include project_id")

    project_id = str(started["project_id"])
    deadline = time.monotonic() + timeout_seconds
    last_status: Mapping[str, Any] | None = None
    transient_poll_errors: list[str] = []
    while time.monotonic() < deadline:
        try:
            status = _request_json(
                client,
                "GET",
                f"/api/v4/generation/{project_id}",
                auth_token=auth_token,
                timeout=30.0,
            )
        except ReleaseUatError as exc:
            transient_poll_errors.append(str(exc)[:300])
            if len(transient_poll_errors) >= 5 and time.monotonic() + poll_seconds >= deadline:
                raise ReleaseUatError(
                    "generation polling failed repeatedly before timeout; "
                    f"project_id={project_id}; errors={transient_poll_errors[-5:]}"
                ) from exc
            time.sleep(poll_seconds)
            continue
        if not isinstance(status, Mapping):
            raise ReleaseUatError("generation status response was not an object")
        transient_poll_errors.clear()
        last_status = status
        state = str(status.get("status") or "").strip().lower()
        if is_generation_status_complete(status):
            return {"started": started, "final_status": status}
        if state == "failed":
            raise ReleaseUatError(f"premium generation failed: {status.get('error') or status}")
        time.sleep(poll_seconds)

    raise ReleaseUatError(
        f"premium generation timed out after {timeout_seconds}s; last_status={last_status}"
    )


def fetch_and_validate_deck(
    client: httpx.Client,
    project_id: str,
    *,
    auth_token: str | None,
    timeout_seconds: float = 90.0,
    poll_seconds: float = 3.0,
) -> tuple[dict[str, Any], Mapping[str, Any]]:
    deadline = time.time() + max(1.0, float(timeout_seconds))
    last_error: ReleaseUatError | None = None
    last_payload: Mapping[str, Any] | None = None

    while True:
        slides_payload = fetch_deck_payload(client, project_id, auth_token=auth_token)
        if not isinstance(slides_payload, Mapping):
            raise ReleaseUatError("slides endpoint did not return an object")
        last_payload = slides_payload
        try:
            validation = validate_real_premium_deck(slides_payload)
            return validation, slides_payload
        except ReleaseUatError as exc:
            last_error = exc
            if time.time() >= deadline or not _is_transient_deck_metadata_lag(slides_payload):
                raise
            time.sleep(max(0.5, float(poll_seconds)))

    # Unreachable, but keeps type checkers honest if the loop changes.
    raise last_error or ReleaseUatError(
        f"slides endpoint did not expose completed deck metadata for {project_id}: {last_payload}"
    )


def _is_transient_deck_metadata_lag(slides_payload: Mapping[str, Any]) -> bool:
    """Return True when generation is done but project metadata is still catching up.

    Server4 background generation can briefly expose newly written slide
    documents while the deck-level project document still reads as idle,
    slide_count=0, or export_ready=None. The release harness should wait for
    that metadata write; it must not accept genuinely blocked decks.
    """

    project = slides_payload.get("project")
    slides = slides_payload.get("slides")
    if not isinstance(project, Mapping) or not isinstance(slides, list) or not slides:
        return False

    state = str(project.get("generation_state") or "").strip().lower()
    slide_count = _coerce_int(project.get("slide_count"))
    export_ready = project.get("export_ready")
    quality_state = str(project.get("quality_state") or "").strip().lower()

    if state not in REAL_GENERATION_STATES:
        return True
    if slide_count != len(slides) and slide_count <= 0:
        return True
    if export_ready is None or not quality_state:
        return True
    return False


def fetch_deck_payload(
    client: httpx.Client,
    project_id: str,
    *,
    auth_token: str | None,
) -> Mapping[str, Any]:
    payload = _request_json(
        client,
        "GET",
        f"/api/v4/projects/{project_id}/slides",
        auth_token=auth_token,
        timeout=45.0,
    )
    if not isinstance(payload, Mapping):
        raise ReleaseUatError("slides endpoint did not return an object")
    return payload


def run_visual_qa(
    client: httpx.Client,
    project_id: str,
    *,
    frontend_origin: str,
    auth_token: str | None,
    per_slide_timeout_s: float,
    repair_iterations: int,
    visual_qa_timeout_seconds: float,
) -> tuple[dict[str, Any], Mapping[str, Any]]:
    body: dict[str, Any] = {
        "frontend_origin": frontend_origin,
        "auto_repair": True,
        "per_slide_timeout_s": per_slide_timeout_s,
        "repair_iterations": repair_iterations,
        "rerun_after_repair": True,
    }
    if auth_token:
        body["auth_token"] = auth_token
    payload = _request_json(
        client,
        "POST",
        f"/api/v4/projects/{project_id}/visual-pixel-qa",
        auth_token=auth_token,
        json=body,
        timeout=max(120.0, float(visual_qa_timeout_seconds)),
    )
    if not isinstance(payload, Mapping):
        raise ReleaseUatError("visual pixel QA endpoint did not return an object")
    return validate_visual_qa_result(payload), payload


def download_export(
    client: httpx.Client,
    project_id: str,
    artifact_format: str,
    *,
    auth_token: str | None,
    output_dir: Path,
) -> dict[str, Any]:
    response = client.get(
        f"/api/v4/projects/{project_id}/export/{artifact_format}",
        headers=_auth_headers(auth_token),
        timeout=180.0,
    )
    try:
        response.raise_for_status()
    except httpx.HTTPStatusError as exc:
        raise ReleaseUatError(
            f"{artifact_format} export failed: {response.status_code} {response.text[:2000]}"
        ) from exc
    result = validate_export_result(artifact_format, response.content, response.headers)
    artifact_path = output_dir / result["filename"]
    _write_bytes(artifact_path, response.content)
    result["path"] = str(artifact_path)
    return result


def fetch_audit_and_manifests(
    client: httpx.Client,
    project_id: str,
    exports: list[Mapping[str, Any]],
    *,
    auth_token: str | None,
) -> tuple[dict[str, Any], dict[str, Mapping[str, Any]], dict[str, Any]]:
    audit = _request_json(
        client,
        "GET",
        f"/api/v4/projects/{project_id}/visual-qa/audit?action=export&limit=50",
        auth_token=auth_token,
        timeout=45.0,
    )
    if not isinstance(audit, Mapping):
        raise ReleaseUatError("visual QA audit endpoint did not return an object")
    detail_by_manifest: dict[str, Mapping[str, Any]] = {}
    for export in exports:
        manifest_id = str(export.get("manifest_id") or "")
        detail = _request_json(
            client,
            "GET",
            f"/api/v4/projects/{project_id}/visual-qa/manifests/{manifest_id}",
            auth_token=auth_token,
            timeout=45.0,
        )
        if not isinstance(detail, Mapping):
            raise ReleaseUatError(f"manifest endpoint {manifest_id} did not return an object")
        detail_by_manifest[manifest_id] = detail

    observability = _request_json(
        client,
        "GET",
        f"/api/v4/projects/{project_id}/visual-qa/observability",
        auth_token=auth_token,
        timeout=45.0,
    )
    if not isinstance(observability, Mapping):
        raise ReleaseUatError("visual QA observability endpoint did not return an object")
    return dict(audit), detail_by_manifest, dict(observability)


def build_release_summary_markdown(summary: Mapping[str, Any]) -> str:
    exports = summary.get("exports") if isinstance(summary.get("exports"), list) else []
    export_lines = "\n".join(
        f"- {item.get('format')}: {item.get('size_bytes')} bytes, "
        f"manifest={item.get('manifest_id')}, state={item.get('visual_qa_state')}, "
        f"path={item.get('path')}"
        for item in exports
        if isinstance(item, Mapping)
    )
    checklist = summary.get("release_readiness_checklist") or {}
    checklist_lines = "\n".join(
        f"- [{'x' if value else ' '}] {key.replace('_', ' ')}"
        for key, value in checklist.items()
    )
    return (
        "# Server4 Real Premium Deck Release UAT\n\n"
        f"- Result: {'PASS' if summary.get('ok') else 'FAIL'}\n"
        f"- Failure: {summary.get('failure') or 'none'}\n"
        f"- Project ID: {summary.get('project_id')}\n"
        f"- Generated new deck: {summary.get('generated_new_deck')}\n"
        f"- Base URL: {summary.get('base_url')}\n"
        f"- Frontend origin: {summary.get('frontend_origin')}\n"
        f"- Started at: {summary.get('started_at')}\n"
        f"- Finished at: {summary.get('finished_at')}\n\n"
        "## Deck Validation\n\n"
        f"```json\n{json.dumps(summary.get('deck_validation'), indent=2, default=_json_default)}\n```\n\n"
        "## Visual QA\n\n"
        f"```json\n{json.dumps(summary.get('visual_qa'), indent=2, default=_json_default)}\n```\n\n"
        "## Export Artifacts\n\n"
        f"{export_lines or '- none'}\n\n"
        "## Audit Persistence\n\n"
        f"```json\n{json.dumps(summary.get('audit_verification'), indent=2, default=_json_default)}\n```\n\n"
        "## Release Checklist\n\n"
        f"{checklist_lines}\n"
    )


def verify_slide_edit_save(
    client: httpx.Client,
    project_id: str,
    slides_payload: Mapping[str, Any],
    *,
    auth_token: str | None,
) -> dict[str, Any]:
    """Prove the editor save path works end-to-end (the `stale_slide_version`
    409 regression). Re-saves slide 0's EXISTING headline (no fabricated content)
    and asserts the write lands and the version is bumped."""
    slides = slides_payload.get("slides")
    if not isinstance(slides, list) or not slides:
        raise ReleaseUatError("edit-save check requires at least one slide")
    target = slides[0]
    if not isinstance(target, Mapping):
        raise ReleaseUatError("edit-save check: slide 0 is malformed")
    idx = _coerce_int(target.get("index"))
    headline = str(target.get("headline") or "")
    if not headline:
        raise ReleaseUatError("edit-save check: slide 0 has no headline to re-save")
    before_version = _coerce_int(target.get("version")) or 1
    saved = _request_json(
        client,
        "PATCH",
        f"/api/v4/projects/{project_id}/slides/{idx}",
        auth_token=auth_token,
        json={"expected_slide_version": before_version, "headline": headline},
        timeout=45.0,
    )
    if not isinstance(saved, Mapping) or saved.get("ok") is not True:
        raise ReleaseUatError(f"edit-save did not return ok=true: {saved}")
    slide = saved.get("slide")
    if not isinstance(slide, Mapping):
        raise ReleaseUatError("edit-save response is missing the saved slide")
    after_version = _coerce_int(slide.get("version"))
    if after_version <= before_version:
        raise ReleaseUatError(
            f"edit-save did not bump slide version: {before_version} -> {after_version}"
        )
    if str(slide.get("headline") or "") != headline:
        raise ReleaseUatError("edit-save altered the headline content unexpectedly")
    return {
        "slide_index": idx,
        "version_before": before_version,
        "version_after": after_version,
        "headline_preserved": True,
    }


def verify_share_link(
    client: httpx.Client,
    project_id: str,
    *,
    auth_token: str | None,
) -> dict[str, Any]:
    """Prove the premium share path works (the `share_premium_only` 403
    regression). Creates a share link and asserts a real share id + url come back."""
    created = _request_json(
        client,
        "POST",
        f"/api/v4/projects/{project_id}/share",
        auth_token=auth_token,
        json={},
        timeout=45.0,
    )
    if not isinstance(created, Mapping) or created.get("ok") is not True:
        raise ReleaseUatError(f"share creation did not return ok=true: {created}")
    share_id = str(created.get("share_id") or "")
    share_url = str(created.get("share_url") or "")
    if not share_id:
        raise ReleaseUatError("share creation did not return a share_id")
    if not share_url:
        raise ReleaseUatError("share creation did not return a share_url")
    return {"share_id": share_id, "share_url": share_url}


def run_release_uat(args: argparse.Namespace) -> dict[str, Any]:
    root = Path(__file__).resolve().parents[1]
    output_dir = Path(args.output_dir) if args.output_dir else root / "qa_outputs" / f"release_uat_{_now_stamp()}"
    output_dir.mkdir(parents=True, exist_ok=True)

    started_at = dt.datetime.now(dt.timezone.utc).isoformat()
    generated_new_deck = bool(args.generate)
    preflight: dict[str, Any] | None = None
    generation: dict[str, Any] | None = None
    project_id = args.project_id
    deck_validation: dict[str, Any] | None = None
    edit_save: dict[str, Any] | None = None
    visual_qa: dict[str, Any] | None = None
    exports: list[dict[str, Any]] = []
    share_result: dict[str, Any] | None = None
    audit_verification: dict[str, Any] | None = None
    observability: dict[str, Any] | None = None

    try:
        with httpx.Client(base_url=args.base_url.rstrip("/"), follow_redirects=True, timeout=30.0) as client:
            preflight = assert_preflight(client, args.frontend_origin)
            if generated_new_deck:
                generation = generate_premium_deck(
                    client,
                    auth_token=args.auth_token,
                    timeout_seconds=args.timeout_seconds,
                    poll_seconds=args.poll_seconds,
                )
                project_id = str((generation["started"] or {}).get("project_id"))
            if not project_id:
                raise ReleaseUatError("no project_id was available for release UAT")

            deck_validation, slides_payload = fetch_and_validate_deck(
                client,
                project_id,
                auth_token=args.auth_token,
                timeout_seconds=120.0,
                poll_seconds=max(1.0, float(args.poll_seconds)),
            )
            _write_json(output_dir / "slides_payload.json", slides_payload)

            # Edit → Save: prove the editor save path lands (stale_slide_version fix).
            edit_save = verify_slide_edit_save(
                client, project_id, slides_payload, auth_token=args.auth_token
            )
            _write_json(output_dir / "edit_save.json", edit_save)

            visual_qa, visual_payload = run_visual_qa(
                client,
                project_id,
                frontend_origin=args.frontend_origin,
                auth_token=args.auth_token,
                per_slide_timeout_s=args.per_slide_timeout_s,
                repair_iterations=args.repair_iterations,
                visual_qa_timeout_seconds=args.visual_qa_timeout_seconds,
            )
            _write_json(output_dir / "visual_pixel_qa.json", visual_payload)

            exports = [
                download_export(client, project_id, "pdf", auth_token=args.auth_token, output_dir=output_dir),
                download_export(client, project_id, "pptx", auth_token=args.auth_token, output_dir=output_dir),
                download_export(client, project_id, "docx", auth_token=args.auth_token, output_dir=output_dir),
            ]

            # Share: prove the premium share path works (share_premium_only fix).
            share_result = verify_share_link(client, project_id, auth_token=args.auth_token)
            _write_json(output_dir / "share_link.json", share_result)

            audit, manifest_details, observability = fetch_audit_and_manifests(
                client,
                project_id,
                exports,
                auth_token=args.auth_token,
            )
            _write_json(output_dir / "visual_qa_audit.json", audit)
            _write_json(output_dir / "visual_qa_manifest_details.json", manifest_details)
            _write_json(output_dir / "visual_qa_observability.json", observability)
            audit_verification = verify_audit_persistence(audit, manifest_details, exports)
    except ReleaseUatError as exc:
        finished_at = dt.datetime.now(dt.timezone.utc).isoformat()
        checklist = {
            "server4_health_checked": bool(preflight),
            "frontend_reachable_for_pixel_qa": bool(preflight),
            "real_premium_deck_validated": bool(deck_validation),
            "slide_edit_save_verified": bool(edit_save),
            "visual_pixel_qa_passed": bool(visual_qa),
            "pdf_export_verified": any(item.get("format") == "pdf" for item in exports),
            "pptx_export_verified": any(item.get("format") == "pptx" for item in exports),
            "docx_export_verified": any(item.get("format") == "docx" for item in exports),
            "share_link_verified": bool(share_result),
            "export_manifest_headers_present": bool(exports) and all(item.get("manifest_id") for item in exports),
            "manifest_lookup_verified": bool(audit_verification),
            "artifact_metadata_verified": bool(audit_verification),
            "observability_snapshot_captured": bool(observability),
        }
        summary = {
            "ok": False,
            "failure": str(exc),
            "base_url": args.base_url.rstrip("/"),
            "frontend_origin": args.frontend_origin,
            "started_at": started_at,
            "finished_at": finished_at,
            "output_dir": str(output_dir),
            "generated_new_deck": generated_new_deck,
            "project_id": project_id,
            "preflight": preflight,
            "generation": generation,
            "deck_validation": deck_validation,
            "edit_save": edit_save,
            "visual_qa": visual_qa,
            "exports": exports,
            "share": share_result,
            "audit_verification": audit_verification,
            "observability": observability,
            "release_readiness_checklist": checklist,
        }
        _write_json(output_dir / "release_uat_summary.json", summary)
        _write_text(output_dir / "release_uat_summary.md", build_release_summary_markdown(summary))
        raise

    finished_at = dt.datetime.now(dt.timezone.utc).isoformat()
    checklist = {
        "server4_health_checked": True,
        "frontend_reachable_for_pixel_qa": True,
        "real_premium_deck_validated": True,
        "slide_edit_save_verified": bool(edit_save),
        "visual_pixel_qa_passed": True,
        "pdf_export_verified": any(item["format"] == "pdf" for item in exports),
        "pptx_export_verified": any(item["format"] == "pptx" for item in exports),
        "docx_export_verified": any(item["format"] == "docx" for item in exports),
        "share_link_verified": bool(share_result),
        "export_manifest_headers_present": all(item.get("manifest_id") for item in exports),
        "manifest_lookup_verified": True,
        "artifact_metadata_verified": True,
        "observability_snapshot_captured": True,
    }
    summary = {
        "ok": True,
        "base_url": args.base_url.rstrip("/"),
        "frontend_origin": args.frontend_origin,
        "started_at": started_at,
        "finished_at": finished_at,
        "output_dir": str(output_dir),
        "generated_new_deck": generated_new_deck,
        "project_id": project_id,
        "preflight": preflight,
        "generation": generation,
        "deck_validation": deck_validation,
        "edit_save": edit_save,
        "visual_qa": visual_qa,
        "exports": exports,
        "share": share_result,
        "audit_verification": audit_verification,
        "observability": observability,
        "release_readiness_checklist": checklist,
    }
    _write_json(output_dir / "release_uat_summary.json", summary)
    _write_text(output_dir / "release_uat_summary.md", build_release_summary_markdown(summary))
    return summary


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run real premium-deck Server4 release UAT")
    parser.add_argument("--base-url", default="http://127.0.0.1:8003")
    parser.add_argument("--frontend-origin", default="http://localhost:3000")
    parser.add_argument("--auth-token", default=None)
    parser.add_argument("--output-dir", default=None)
    parser.add_argument("--timeout-seconds", type=int, default=900)
    parser.add_argument("--poll-seconds", type=float, default=8.0)
    parser.add_argument("--per-slide-timeout-s", type=float, default=30.0)
    parser.add_argument(
        "--visual-qa-timeout-seconds",
        type=float,
        default=1800.0,
        help=(
            "Client timeout for the full visual QA loop. This must cover "
            "initial 1920x1080 capture, repair, and post-repair rerun."
        ),
    )
    parser.add_argument("--repair-iterations", type=int, default=1)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--generate", action="store_true", help="Generate a fresh premium deck")
    source.add_argument("--project-id", default=None, help="Use an existing generated premium project id")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        summary = run_release_uat(args)
    except ReleaseUatError as exc:
        print(f"RELEASE_UAT_FAILED: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({
        "ok": True,
        "project_id": summary["project_id"],
        "output_dir": summary["output_dir"],
        "exports": [
            {
                "format": item["format"],
                "size_bytes": item["size_bytes"],
                "manifest_id": item["manifest_id"],
                "path": item["path"],
            }
            for item in summary["exports"]
        ],
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
