"""Persisted visual-QA export/share gate for V4 decks.

This module mirrors the frontend Press gate in
``lliveupdatedstreaming/src/lib/server4.ts`` so direct backend callers cannot
export or create tracked share links when the last Playwright/pixel QA pass is
explicitly failed or needs review.
"""

from __future__ import annotations

import copy
import hashlib
import json
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import HTTPException


VISUAL_QA_PROJECT_PROJECTION: dict[str, int] = {
    "visual_pixel_qa": 1,
    "visual_pixel_qa_status": 1,
    "visual_pixel_qa_score": 1,
    "visual_pixel_qa_loop_status": 1,
    "visual_pixel_qa_repair_count": 1,
    "visual_pixel_qa_iterations": 1,
}

VISUAL_QA_MANIFEST_AUDIT_PROJECTION: dict[str, int] = {
    **VISUAL_QA_PROJECT_PROJECTION,
    "user_id": 1,
    "title": 1,
    "mode": 1,
    "company_name": 1,
    "slide_count": 1,
    "last_visual_qa_export_manifest": 1,
    "last_visual_qa_share_manifest": 1,
    "visual_qa_export_manifests": 1,
    "visual_qa_share_manifests": 1,
    "visual_qa_export_artifacts": 1,
    "visual_qa_share_artifacts": 1,
    "last_visual_qa_release_audit_cleanup": 1,
}

VISUAL_QA_PASSING_STATES = {
    "passed",
    "pass",
    "repaired_and_passed",
    "passed_without_repair",
}

VISUAL_QA_BLOCKING_STATES = {
    "failed",
    "fail",
    "blocked",
    "needs_review",
    "repair_failed",
    "no_browser_payloads",
    "capture_failed",
    "error",
}

VISUAL_QA_RELEASE_RETENTION_LIMIT = 20

VISUAL_QA_RELEASE_HISTORY_FIELDS = (
    "visual_qa_export_manifests",
    "visual_qa_share_manifests",
    "visual_qa_export_artifacts",
    "visual_qa_share_artifacts",
)


@dataclass(frozen=True)
class VisualQaGate:
    state: Literal["unknown", "blocked", "warning", "ready"]
    blocked: bool
    label: str
    message: str
    score: float | int | None
    issue_count: int
    repair_count: int
    status: str | None
    loop_status: str | None


def _normalize_state(value: Any) -> str | None:
    return value.strip().lower() if isinstance(value, str) and value.strip() else None


def _numeric(value: Any) -> float | int | None:
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _jsonable(value: Any) -> Any:
    if isinstance(value, datetime):
        return value.isoformat()
    if isinstance(value, dict):
        return {str(k): _jsonable(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_jsonable(item) for item in value]
    if isinstance(value, tuple):
        return [_jsonable(item) for item in value]
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    return str(value)


def _count_issues(report: dict[str, Any] | None) -> int:
    if not report:
        return 0
    total = len(report.get("issues") or []) if isinstance(report.get("issues"), list) else 0
    slide_reports = report.get("slide_reports") or []
    if isinstance(slide_reports, list):
        for slide_report in slide_reports:
            if isinstance(slide_report, dict) and isinstance(slide_report.get("issues"), list):
                total += len(slide_report["issues"])
    return total


def visual_qa_gate_from_project(project: dict[str, Any] | None) -> VisualQaGate:
    project = project or {}
    report = project.get("visual_pixel_qa") if isinstance(project.get("visual_pixel_qa"), dict) else None
    status = _normalize_state(project.get("visual_pixel_qa_status") or (report or {}).get("status"))
    loop_status = _normalize_state(project.get("visual_pixel_qa_loop_status"))
    score = _numeric(project.get("visual_pixel_qa_score"))
    if score is None:
        score = _numeric((report or {}).get("score"))
    repair_count = project.get("visual_pixel_qa_repair_count")
    repair_count = repair_count if isinstance(repair_count, int) and not isinstance(repair_count, bool) else 0
    issue_count = _count_issues(report)

    if not report and not status and not loop_status:
        return VisualQaGate(
            state="unknown",
            blocked=False,
            label="Visual QA not run",
            message="Export is allowed, but run Pixel QA before sending the deck externally.",
            score=score,
            issue_count=issue_count,
            repair_count=repair_count,
            status=status,
            loop_status=loop_status,
        )

    explicitly_passed = (
        (report or {}).get("passed") is True
        or (status in VISUAL_QA_PASSING_STATES if status else False)
        or (loop_status in VISUAL_QA_PASSING_STATES if loop_status else False)
    )
    explicitly_blocked = (
        (report or {}).get("passed") is False
        or (status in VISUAL_QA_BLOCKING_STATES if status else False)
        or (loop_status in VISUAL_QA_BLOCKING_STATES if loop_status else False)
    )

    if explicitly_blocked:
        return VisualQaGate(
            state="blocked",
            blocked=True,
            label="Visual QA blocks export",
            message="Run Pixel QA with repair before exporting or creating a tracked share link.",
            score=score,
            issue_count=issue_count,
            repair_count=repair_count,
            status=status,
            loop_status=loop_status,
        )

    if explicitly_passed:
        return VisualQaGate(
            state="warning" if issue_count > 0 else "ready",
            blocked=False,
            label="Visual QA passed with notes" if issue_count > 0 else "Visual QA passed",
            message=(
                "Pixel QA passed, but review the remaining visual notes before sending."
                if issue_count > 0
                else "Pixel QA passed. Export and tracked share links are enabled."
            ),
            score=score,
            issue_count=issue_count,
            repair_count=repair_count,
            status=status,
            loop_status=loop_status,
        )

    return VisualQaGate(
        state="warning",
        blocked=False,
        label="Visual QA pending",
        message="The latest Pixel QA state is inconclusive. Run Pixel QA before final delivery.",
        score=score,
        issue_count=issue_count,
        repair_count=repair_count,
        status=status,
        loop_status=loop_status,
    )


def build_visual_qa_manifest(
    project: dict[str, Any],
    *,
    action: Literal["export", "share"],
    artifact_format: str | None = None,
    share_id: str | None = None,
    artifact_size_bytes: int | None = None,
) -> dict[str, Any]:
    report = project.get("visual_pixel_qa") if isinstance(project.get("visual_pixel_qa"), dict) else {}
    gate = visual_qa_gate_from_project(project)
    created_at = datetime.now(timezone.utc).isoformat()
    manifest: dict[str, Any] = {
        "schema_version": 1,
        "action": action,
        "artifact_format": artifact_format,
        "share_id": share_id,
        "project_id": str(project.get("_id") or project.get("project_id") or ""),
        "created_at": created_at,
        "gate": asdict(gate),
        "visual_pixel_qa": {
            "status": gate.status,
            "loop_status": gate.loop_status,
            "passed": report.get("passed") if isinstance(report.get("passed"), bool) else None,
            "score": gate.score,
            "issue_count": gate.issue_count,
            "repair_count": gate.repair_count,
            "captured_at": report.get("captured_at"),
            "frontend_origin": report.get("frontend_origin"),
            "summary": report.get("summary"),
            "capture_error": report.get("capture_error"),
        },
        "iterations": copy.deepcopy(project.get("visual_pixel_qa_iterations") or []),
    }
    if artifact_size_bytes is not None:
        manifest["artifact_size_bytes"] = int(artifact_size_bytes)

    manifest = _jsonable(manifest)
    identity = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    manifest["manifest_id"] = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
    return manifest


def _manifest_sort_key(manifest: dict[str, Any]) -> str:
    return str(manifest.get("created_at") or "")


def list_visual_qa_manifests(
    project: dict[str, Any],
    *,
    action: Literal["export", "share", "all"] = "all",
    limit: int = 50,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if action in {"export", "all"}:
        items.extend(
            item
            for item in project.get("visual_qa_export_manifests") or []
            if isinstance(item, dict)
        )
        last_export = project.get("last_visual_qa_export_manifest")
        if isinstance(last_export, dict):
            items.append(last_export)
    if action in {"share", "all"}:
        items.extend(
            item
            for item in project.get("visual_qa_share_manifests") or []
            if isinstance(item, dict)
        )
        last_share = project.get("last_visual_qa_share_manifest")
        if isinstance(last_share, dict):
            items.append(last_share)

    deduped: dict[str, dict[str, Any]] = {}
    for item in items:
        manifest_id = str(item.get("manifest_id") or "")
        if not manifest_id:
            continue
        deduped[manifest_id] = _jsonable(item)
    ordered = sorted(deduped.values(), key=_manifest_sort_key, reverse=True)
    return ordered[: max(1, min(int(limit), 200))]


def find_visual_qa_manifest(project: dict[str, Any], manifest_id: str) -> dict[str, Any] | None:
    target = str(manifest_id or "").strip()
    if not target:
        return None
    for manifest in list_visual_qa_manifests(project, action="all", limit=200):
        if str(manifest.get("manifest_id") or "") == target:
            return manifest
    return None


def build_visual_qa_release_artifact(
    project: dict[str, Any],
    manifest: dict[str, Any],
    *,
    artifact_format: str,
    filename: str,
    media_type: str,
    artifact_size_bytes: int,
) -> dict[str, Any]:
    gate = manifest.get("gate") if isinstance(manifest.get("gate"), dict) else {}
    created_at = datetime.now(timezone.utc).isoformat()
    record: dict[str, Any] = {
        "schema_version": 1,
        "project_id": str(project.get("_id") or project.get("project_id") or ""),
        "action": "export",
        "manifest_id": str(manifest.get("manifest_id") or ""),
        "artifact_format": artifact_format,
        "filename": filename,
        "media_type": media_type,
        "artifact_size_bytes": int(artifact_size_bytes),
        "created_at": created_at,
        "visual_qa_state": gate.get("state"),
        "visual_qa_score": gate.get("score"),
        "retention": {
            "storage": "presentations.visual_qa_export_artifacts",
            "max_records_per_project": VISUAL_QA_RELEASE_RETENTION_LIMIT,
        },
    }
    identity = json.dumps(_jsonable(record), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    record["artifact_id"] = hashlib.sha256(identity.encode("utf-8")).hexdigest()[:20]
    return _jsonable(record)


def list_visual_qa_release_artifacts(
    project: dict[str, Any],
    *,
    action: Literal["export", "share", "all"] = "all",
    manifest_id: str | None = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    if action in {"export", "all"}:
        items.extend(
            item
            for item in project.get("visual_qa_export_artifacts") or []
            if isinstance(item, dict)
        )
    if action in {"share", "all"}:
        items.extend(
            item
            for item in project.get("visual_qa_share_artifacts") or []
            if isinstance(item, dict)
        )
    target = str(manifest_id or "").strip()
    if target:
        items = [item for item in items if str(item.get("manifest_id") or "") == target]
    ordered = sorted((_jsonable(item) for item in items), key=lambda item: str(item.get("created_at") or ""), reverse=True)
    return ordered[: max(1, min(int(limit), 200))]


def _stored_visual_qa_records(project: dict[str, Any], field: str) -> list[dict[str, Any]]:
    return [item for item in project.get(field) or [] if isinstance(item, dict)]


def _record_created_at(record: dict[str, Any]) -> str:
    return str(record.get("created_at") or "")


def _record_identity(record: dict[str, Any], keys: tuple[str, ...]) -> str:
    for key in keys:
        value = str(record.get(key) or "").strip()
        if value:
            return f"{key}:{value}"
    identity = json.dumps(_jsonable(record), sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return f"sha:{hashlib.sha256(identity.encode('utf-8')).hexdigest()}"


def _dedupe_sort_records(
    records: list[dict[str, Any]],
    *,
    identity_keys: tuple[str, ...],
    limit: int,
) -> list[dict[str, Any]]:
    ordered = sorted(
        (_jsonable(item) for item in records),
        key=_record_created_at,
        reverse=True,
    )
    deduped: dict[str, dict[str, Any]] = {}
    for item in ordered:
        identity = _record_identity(item, identity_keys)
        if identity not in deduped:
            deduped[identity] = item
    return list(deduped.values())[:limit]


def _count_duplicates(records: list[dict[str, Any]], identity_keys: tuple[str, ...]) -> int:
    seen: set[str] = set()
    duplicates = 0
    for item in records:
        identity = _record_identity(item, identity_keys)
        if identity in seen:
            duplicates += 1
        else:
            seen.add(identity)
    return duplicates


def _manifest_ids_for_action(project: dict[str, Any], action: Literal["export", "share"]) -> set[str]:
    ids = {
        str(item.get("manifest_id") or "").strip()
        for item in _stored_visual_qa_records(project, f"visual_qa_{action}_manifests")
        if str(item.get("manifest_id") or "").strip()
    }
    last_manifest = project.get(f"last_visual_qa_{action}_manifest")
    if isinstance(last_manifest, dict):
        manifest_id = str(last_manifest.get("manifest_id") or "").strip()
        if manifest_id:
            ids.add(manifest_id)
    return ids


def _count_orphan_artifacts(
    project: dict[str, Any],
    action: Literal["export", "share"],
    *,
    valid_manifest_ids: set[str] | None = None,
) -> int:
    valid_ids = valid_manifest_ids if valid_manifest_ids is not None else _manifest_ids_for_action(project, action)
    return sum(
        1
        for artifact in _stored_visual_qa_records(project, f"visual_qa_{action}_artifacts")
        if str(artifact.get("manifest_id") or "").strip() not in valid_ids
    )


def _visual_qa_record_counts(project: dict[str, Any]) -> dict[str, int]:
    counts = {field: len(_stored_visual_qa_records(project, field)) for field in VISUAL_QA_RELEASE_HISTORY_FIELDS}
    counts["total_manifests"] = counts["visual_qa_export_manifests"] + counts["visual_qa_share_manifests"]
    counts["total_artifacts"] = counts["visual_qa_export_artifacts"] + counts["visual_qa_share_artifacts"]
    return counts


def build_visual_qa_release_observability(
    project: dict[str, Any],
    *,
    retention_limit: int = VISUAL_QA_RELEASE_RETENTION_LIMIT,
) -> dict[str, Any]:
    """Return derived release-audit health without mutating persisted data."""
    limit = max(1, min(int(retention_limit), 200))
    export_manifest_ids = _manifest_ids_for_action(project, "export")
    share_manifest_ids = _manifest_ids_for_action(project, "share")
    export_orphans = _count_orphan_artifacts(project, "export", valid_manifest_ids=export_manifest_ids)
    share_orphans = _count_orphan_artifacts(project, "share", valid_manifest_ids=share_manifest_ids)
    counts = _visual_qa_record_counts(project)
    duplicate_counts = {
        "visual_qa_export_manifests": _count_duplicates(
            _stored_visual_qa_records(project, "visual_qa_export_manifests"),
            ("manifest_id",),
        ),
        "visual_qa_share_manifests": _count_duplicates(
            _stored_visual_qa_records(project, "visual_qa_share_manifests"),
            ("manifest_id",),
        ),
        "visual_qa_export_artifacts": _count_duplicates(
            _stored_visual_qa_records(project, "visual_qa_export_artifacts"),
            ("artifact_id", "manifest_id"),
        ),
        "visual_qa_share_artifacts": _count_duplicates(
            _stored_visual_qa_records(project, "visual_qa_share_artifacts"),
            ("artifact_id", "manifest_id"),
        ),
    }
    over_retention = {
        field: max(0, counts[field] - limit)
        for field in VISUAL_QA_RELEASE_HISTORY_FIELDS
    }
    all_records: list[dict[str, Any]] = []
    for field in VISUAL_QA_RELEASE_HISTORY_FIELDS:
        all_records.extend(_stored_visual_qa_records(project, field))
    for field in ("last_visual_qa_export_manifest", "last_visual_qa_share_manifest"):
        item = project.get(field)
        if isinstance(item, dict):
            all_records.append(item)
    created_values = sorted(_record_created_at(item) for item in all_records if _record_created_at(item))
    latest_export = list_visual_qa_manifests(project, action="export", limit=1)
    latest_share = list_visual_qa_manifests(project, action="share", limit=1)
    latest_all = list_visual_qa_manifests(project, action="all", limit=1)
    cleanup_record = project.get("last_visual_qa_release_audit_cleanup")

    return _jsonable({
        "schema_version": 1,
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "retention_limit": limit,
        "current_visual_qa_gate": asdict(visual_qa_gate_from_project(project)),
        "counts": counts,
        "latest_manifest_ids": {
            "export": latest_export[0].get("manifest_id") if latest_export else None,
            "share": latest_share[0].get("manifest_id") if latest_share else None,
            "newest": latest_all[0].get("manifest_id") if latest_all else None,
        },
        "record_window": {
            "oldest_created_at": created_values[0] if created_values else None,
            "newest_created_at": created_values[-1] if created_values else None,
        },
        "issues": {
            "needs_cleanup": bool(
                any(over_retention.values())
                or any(duplicate_counts.values())
                or export_orphans
                or share_orphans
            ),
            "duplicate_records": duplicate_counts,
            "orphan_artifacts": {
                "export": export_orphans,
                "share": share_orphans,
                "total": export_orphans + share_orphans,
            },
            "over_retention": over_retention,
        },
        "last_cleanup": cleanup_record if isinstance(cleanup_record, dict) else None,
    })


def _prune_artifacts_for_action(
    project: dict[str, Any],
    action: Literal["export", "share"],
    *,
    retained_manifest_ids: set[str],
    retention_limit: int,
) -> list[dict[str, Any]]:
    records = _dedupe_sort_records(
        _stored_visual_qa_records(project, f"visual_qa_{action}_artifacts"),
        identity_keys=("artifact_id", "manifest_id"),
        limit=retention_limit * 2,
    )
    filtered = [
        item
        for item in records
        if str(item.get("manifest_id") or "").strip() in retained_manifest_ids
    ]
    return filtered[:retention_limit]


def prune_visual_qa_release_audit_records(
    project: dict[str, Any],
    *,
    retention_limit: int = VISUAL_QA_RELEASE_RETENTION_LIMIT,
) -> dict[str, Any]:
    """Build a Mongo-safe cleanup plan for persisted visual QA release records."""
    limit = max(1, min(int(retention_limit), 200))
    before_counts = _visual_qa_record_counts(project)
    before_observability = build_visual_qa_release_observability(project, retention_limit=limit)

    export_manifests = _dedupe_sort_records(
        _stored_visual_qa_records(project, "visual_qa_export_manifests"),
        identity_keys=("manifest_id",),
        limit=limit,
    )
    share_manifests = _dedupe_sort_records(
        _stored_visual_qa_records(project, "visual_qa_share_manifests"),
        identity_keys=("manifest_id",),
        limit=limit,
    )
    retained_export_ids = {str(item.get("manifest_id") or "").strip() for item in export_manifests if str(item.get("manifest_id") or "").strip()}
    retained_share_ids = {str(item.get("manifest_id") or "").strip() for item in share_manifests if str(item.get("manifest_id") or "").strip()}
    last_export = project.get("last_visual_qa_export_manifest")
    if isinstance(last_export, dict) and str(last_export.get("manifest_id") or "").strip():
        retained_export_ids.add(str(last_export.get("manifest_id") or "").strip())
    last_share = project.get("last_visual_qa_share_manifest")
    if isinstance(last_share, dict) and str(last_share.get("manifest_id") or "").strip():
        retained_share_ids.add(str(last_share.get("manifest_id") or "").strip())

    export_artifacts = _prune_artifacts_for_action(
        project,
        "export",
        retained_manifest_ids=retained_export_ids,
        retention_limit=limit,
    )
    share_artifacts = _prune_artifacts_for_action(
        project,
        "share",
        retained_manifest_ids=retained_share_ids,
        retention_limit=limit,
    )
    pruned = {
        "visual_qa_export_manifests": export_manifests,
        "visual_qa_share_manifests": share_manifests,
        "visual_qa_export_artifacts": export_artifacts,
        "visual_qa_share_artifacts": share_artifacts,
    }
    changed_fields = {
        field: values
        for field, values in pruned.items()
        if _stored_visual_qa_records(project, field) != values
    }
    after_project = {**project, **pruned}
    after_counts = _visual_qa_record_counts(after_project)
    removed = {
        field: max(0, before_counts[field] - after_counts[field])
        for field in VISUAL_QA_RELEASE_HISTORY_FIELDS
    }
    cleanup_record = _jsonable({
        "schema_version": 1,
        "cleaned_at": datetime.now(timezone.utc).isoformat(),
        "retention_limit": limit,
        "changed": bool(changed_fields),
        "changed_fields": sorted(changed_fields.keys()),
        "removed": removed,
        "before_counts": before_counts,
        "after_counts": after_counts,
    })
    sets = dict(changed_fields)
    sets["last_visual_qa_release_audit_cleanup"] = cleanup_record
    after_project["last_visual_qa_release_audit_cleanup"] = cleanup_record
    after_observability = build_visual_qa_release_observability(after_project, retention_limit=limit)

    return {
        "changed": bool(changed_fields),
        "sets": sets,
        "cleanup_record": cleanup_record,
        "before_counts": before_counts,
        "after_counts": after_counts,
        "removed": removed,
        "observability_before": before_observability,
        "observability_after": after_observability,
    }


async def cleanup_visual_qa_release_audit_records(
    db: Any,
    project_id: str,
    project: dict[str, Any],
    *,
    retention_limit: int = VISUAL_QA_RELEASE_RETENTION_LIMIT,
) -> dict[str, Any]:
    plan = prune_visual_qa_release_audit_records(project, retention_limit=retention_limit)
    await db.presentations.update_one(
        {"_id": project_id},
        {"$set": plan["sets"]},
    )
    return {
        "changed": plan["changed"],
        "cleanup_record": plan["cleanup_record"],
        "before_counts": plan["before_counts"],
        "after_counts": plan["after_counts"],
        "removed": plan["removed"],
        "observability": plan["observability_after"],
    }


def visual_qa_error_detail(project: dict[str, Any]) -> dict[str, Any]:
    gate = visual_qa_gate_from_project(project)
    return {
        "code": "release_blocked_visual_qa",
        "message": gate.message,
        "visual_qa_gate": asdict(gate),
    }


def assert_visual_qa_allows_release(project: dict[str, Any]) -> VisualQaGate:
    gate = visual_qa_gate_from_project(project)
    if gate.blocked:
        raise HTTPException(status_code=409, detail=visual_qa_error_detail(project))
    return gate


async def persist_visual_qa_manifest(
    db: Any,
    project_id: str,
    manifest: dict[str, Any],
    *,
    action: Literal["export", "share"],
    artifact: dict[str, Any] | None = None,
) -> None:
    last_field = f"last_visual_qa_{action}_manifest"
    history_field = f"visual_qa_{action}_manifests"
    update: dict[str, Any] = {
        "$set": {
            last_field: manifest,
            "updated_at": datetime.now(timezone.utc),
        },
        "$push": {
            history_field: {
                "$each": [manifest],
                "$slice": -VISUAL_QA_RELEASE_RETENTION_LIMIT,
            }
        },
    }
    if artifact:
        artifact_field = f"visual_qa_{action}_artifacts"
        update["$push"][artifact_field] = {
            "$each": [artifact],
            "$slice": -VISUAL_QA_RELEASE_RETENTION_LIMIT,
        }
    await db.presentations.update_one(
        {"_id": project_id},
        update,
    )


def visual_qa_manifest_headers(manifest: dict[str, Any]) -> dict[str, str]:
    gate = manifest.get("gate") if isinstance(manifest.get("gate"), dict) else {}
    state = str(gate.get("state") or "unknown")
    score = gate.get("score")
    return {
        "X-Barise-Visual-QA-State": state,
        "X-Barise-Visual-QA-Score": "unknown" if score is None else str(score),
        "X-Barise-Visual-QA-Manifest-Id": str(manifest.get("manifest_id") or ""),
    }
