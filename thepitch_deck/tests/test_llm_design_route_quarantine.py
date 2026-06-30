import asyncio

import pytest

from app.services.llm import token_bucket
from app.services.llm.base_client import LLMResponse
from app.services.llm.model_router import ModelRouter, TaskType


class FakeClient:
    def __init__(self, model: str, provider: str, behavior: str) -> None:
        self.model = model
        self.provider = provider
        self.behavior = behavior
        self.calls = 0

    async def complete(self, **_: object) -> LLMResponse:
        self.calls += 1
        if self.behavior == "empty":
            return LLMResponse(content="", model=self.model, provider=self.provider)
        if self.behavior == "timeout":
            raise asyncio.TimeoutError()
        return LLMResponse(content='{"layout": "ok"}', model=self.model, provider=self.provider)


def _router_with_fake_clients() -> ModelRouter:
    router = ModelRouter.__new__(ModelRouter)
    router._clients = {
        "kimi-2.6": FakeClient("kimi-2.6", "azure", "empty"),
        "kimi-k2-thinking": FakeClient("kimi-k2-thinking", "azure", "timeout"),
        "deepseek-v3": FakeClient("deepseek-v3", "azure", "ok"),
    }
    router._request_traces = {}
    router._kimi26_calls = {}
    router._forced_model = None
    return router


@pytest.mark.asyncio
async def test_v4_design_route_quarantines_failing_kimi_models_without_burning_future_budget(monkeypatch):
    router = _router_with_fake_clients()
    quarantined: set[str] = set()
    unhealthy_events: list[tuple[str, float, str]] = []

    async def fake_can_call(model: str) -> bool:
        return model not in quarantined

    async def fake_mark_unhealthy(model: str, cooldown_s: float, reason: str) -> None:
        quarantined.add(model)
        unhealthy_events.append((model, cooldown_s, reason))

    async def fake_mark_healthy(model: str) -> None:
        quarantined.discard(model)

    monkeypatch.setattr(token_bucket, "can_call", fake_can_call)
    monkeypatch.setattr(token_bucket, "mark_unhealthy", fake_mark_unhealthy)
    monkeypatch.setattr(token_bucket, "mark_healthy", fake_mark_healthy)

    first = await router.complete(
        TaskType.DESIGNER_LAYOUT,
        messages=[{"role": "user", "content": "create premium design"}],
        presentation_id="deck-1",
        phase="v4_design_director_premium_0",
        response_format={"type": "json_object"},
    )

    assert first.model == "deepseek-v3"
    assert {event[0] for event in unhealthy_events} == {"kimi-2.6", "kimi-k2-thinking"}
    assert all(event[2] in {"designer_layout:model_error", "designer_layout:timeout"} for event in unhealthy_events)
    assert router._clients["kimi-2.6"].calls == 1
    assert router._clients["kimi-k2-thinking"].calls == 1
    assert router._kimi26_calls["deck-1"] == 1

    second = await router.complete(
        TaskType.DESIGNER_LAYOUT,
        messages=[{"role": "user", "content": "create another premium design"}],
        presentation_id="deck-1",
        phase="v4_design_director_premium_1",
        response_format={"type": "json_object"},
    )

    assert second.model == "deepseek-v3"
    assert router._clients["kimi-2.6"].calls == 1
    assert router._clients["kimi-k2-thinking"].calls == 1
    assert router._clients["deepseek-v3"].calls == 2
    assert router._kimi26_calls["deck-1"] == 1

    trace = router._request_traces["deck-1"]
    skipped_models = {
        attempt["model"]
        for attempt in trace
        if attempt.get("event") == "attempt" and attempt["status"] == "skipped"
    }
    assert {"kimi-2.6", "kimi-k2-thinking"}.issubset(skipped_models)
    quarantined_models = {
        attempt["model"]
        for attempt in trace
        if attempt.get("event") == "attempt" and attempt.get("quarantined") is True
    }
    assert quarantined_models == {"kimi-2.6", "kimi-k2-thinking"}
