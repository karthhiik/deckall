from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

from app.services.v4.parallel_writer import ParallelWriter, write_slide_with_guardrails


class _FakeCompletions:
    def __init__(self) -> None:
        self.calls: list[dict] = []

    async def create(self, **kwargs):
        self.calls.append(kwargs)
        payload = {
            "status": "ok",
            "headline": "Reciprocal Matches Surface",
            "subheadline": "Founders see qualified relationships before outreach",
            "body": "Barise turns relationship discovery into a governed matching stream.",
            "bullets": [
                {"label": "Evidence first", "detail": "Every card carries source context."},
                {"label": "Governed fetch", "detail": "Connectors run behind consent and kill switches."},
            ],
            "stat_block": {},
            "chart": None,
            "table": None,
            "timeline": None,
            "comparison": None,
            "diagram": None,
            "visual_note": "Use a technical grid background.",
            "citations": [],
            "investor_question_preempted": "Why this beats static lists",
        }
        return SimpleNamespace(
            choices=[
                SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))
            ]
        )


class _FakeClient:
    def __init__(self) -> None:
        self.completions = _FakeCompletions()
        self.chat = SimpleNamespace(completions=self.completions)


class _FailingCompletions:
    async def create(self, **kwargs):
        raise RuntimeError("all models failed")


class _FailingClient:
    def __init__(self) -> None:
        self.completions = _FailingCompletions()
        self.chat = SimpleNamespace(completions=self.completions)


@pytest.mark.asyncio
async def test_writer_receives_structured_context_and_user_source_index() -> None:
    client = _FakeClient()
    structured_context = {
        "company": {
            "name": "Barise Match Intelligence",
            "tagline": "Continuous evidence-backed matching",
        },
        "financials": {
            "custom_metrics": {
                "Server1 read-path target": "p95 below 200 ms",
            }
        },
    }

    result = await write_slide_with_guardrails(
        llm_client=client,
        slide_skeleton={"slide_index": 0, "intent": "business_model"},
        deck_context=[],
        research_packet={"source_index_map": {}, "prompt_context": ""},
        design_tokens={},
        structured_context=structured_context,
        max_attempts=1,
    )

    assert result["headline"] == "Reciprocal Matches Surface"
    user_message = client.completions.calls[0]["messages"][1]["content"]
    request_payload = json.loads(user_message)
    summary = request_payload["research_packet_summary"]
    assert summary["source_index_map"]["0"]["source"] == "user_input"
    assert "STRUCTURED USER INPUT" in summary["structured_user_input"]
    assert "Server1 read-path target" in summary["structured_user_input"]


@pytest.mark.asyncio
async def test_writer_uses_structured_fallback_only_for_model_unavailable() -> None:
    writer = ParallelWriter(max_retries=1)

    result = await writer.write_slide(
        llm_client=_FailingClient(),
        slide_skeleton={
            "index": 4,
            "intent": "technology",
            "purpose": "Show the governed discovery architecture.",
            "headline_target": "Governed Discovery Architecture",
            "key_points": [
                "Server5 discovery backend",
                "Server1 read/proxy layer",
                "Connector kill switches and tripwires",
            ],
            "layout_hint": "diagram",
        },
        deck_context=[],
        research={"source_index_map": {}, "prompt_context": ""},
        design_tokens={},
        index=4,
        structured_context={
            "company": {
                "name": "Barise Match Intelligence",
                "tagline": "Continuous evidence-backed matching",
            },
            "content_directives": {
                "avoid_topics": ["made-up revenue"],
            },
        },
    )

    assert result.headline == "Governed Discovery Architecture"
    assert result.raw["status"] == "structured_fallback"
    assert result.requires_user_input is False
    assert result.data_request_marker is False
    assert result.citations[0]["source"] == "user_input"
