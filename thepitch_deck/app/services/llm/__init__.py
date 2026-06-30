from types import SimpleNamespace
from typing import Any, Optional

from app.services.llm.model_router import ModelRouter, TaskType, get_model_router
from app.services.llm.base_client import BaseLLMClient, LLMResponse


class RouterChatCompletions:
    """OpenAI-compatible chat facade backed by Server4's ModelRouter.

    Some V4 adapters still call ``llm_client.chat.completions.create(...)``
    while the production LLM stack now routes through ``ModelRouter.complete``.
    This facade preserves the old call shape without bypassing routing,
    retry, quota, trace, and fallback behavior.
    """

    def __init__(self, router: ModelRouter) -> None:
        self._router = router

    async def create(
        self,
        *,
        model: Optional[str] = None,
        messages: list[dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict[str, Any]] = None,
        **_: Any,
    ) -> Any:
        response = await self._router.complete(
            TaskType.NARRATIVE_STORYTELLING,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            response_format=response_format,
            phase="v4_writer_compat",
        )
        return SimpleNamespace(
            choices=[
                SimpleNamespace(
                    message=SimpleNamespace(content=response.content),
                )
            ],
            model=response.model or model,
            usage=SimpleNamespace(total_tokens=response.tokens_used),
            raw_response=response.raw_response,
        )


class RouterChat:
    def __init__(self, router: ModelRouter) -> None:
        self.completions = RouterChatCompletions(router)


class RouterLLMClient:
    """Legacy client object returned by ``get_llm_client``."""

    def __init__(self, router: ModelRouter) -> None:
        self.chat = RouterChat(router)


_legacy_llm_client: Optional[RouterLLMClient] = None


def get_llm_client() -> RouterLLMClient:
    """Return a cached OpenAI-shaped client facade for legacy V4 code."""
    global _legacy_llm_client
    if _legacy_llm_client is None:
        _legacy_llm_client = RouterLLMClient(get_model_router())
    return _legacy_llm_client


__all__ = [
    "BaseLLMClient",
    "LLMResponse",
    "ModelRouter",
    "TaskType",
    "RouterLLMClient",
    "get_llm_client",
    "get_model_router",
]
