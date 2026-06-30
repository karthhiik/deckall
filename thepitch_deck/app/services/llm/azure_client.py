"""
Azure AI / OpenAI-compatible clients — handles GPT-4o-mini, DeepSeek-V3, Kimi-K2-Thinking, Mistral-medium.
All use the standard OpenAI SDK (not Azure-specific) with custom base_url endpoints.
"""

import asyncio
import json
import re
import time
from typing import Optional

from openai import AsyncOpenAI

from app.config import settings
from app.services.llm.base_client import BaseLLMClient, LLMResponse

import structlog

logger = structlog.get_logger()


_KIMI_THINKING_SEMAPHORE = asyncio.Semaphore(1)
_KIMI26_SEMAPHORE = asyncio.Semaphore(1)


def _normalize_openai_v1_endpoint(endpoint: str) -> str:
    """Normalize Azure AI Foundry OpenAI-compatible endpoints.

    The Kimi smoke harness in ``server4/testing.py`` uses the newer
    ``.../openai/v1`` surface with the regular OpenAI SDK. Some env values in
    this repo already include that suffix; others historically held only the
    Azure service root. Normalizing here keeps the client compatible with both.
    """
    endpoint = (endpoint or "").strip().strip('"').rstrip("/")
    if not endpoint:
        return endpoint
    if endpoint.endswith("/openai/v1"):
        return endpoint
    if endpoint.endswith("/openai"):
        return f"{endpoint}/v1"
    return f"{endpoint}/openai/v1"


def _extract_first_json_object(text: str) -> str:
    """Return the first balanced JSON object from ``text`` if one exists."""
    if not text:
        return ""
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            obj, end = decoder.raw_decode(text[match.start():])
        except json.JSONDecodeError:
            continue
        if isinstance(obj, dict):
            return json.dumps(obj, ensure_ascii=False)
        if end:
            continue
    return ""


def _message_text(message: object, response_format: Optional[dict] = None) -> str:
    """Extract assistant text from Azure/OpenAI-compatible message objects.

    Kimi thinking-family deployments can return a non-empty token usage with
    an empty ``message.content`` while placing provider-specific material under
    ``reasoning_content``. For JSON-mode calls we only salvage a balanced JSON
    object from that field so internal reasoning text is never passed through
    as slide content.
    """
    content = getattr(message, "content", None) or ""
    if isinstance(content, str) and content.strip():
        return content

    reasoning = getattr(message, "reasoning_content", None) or ""
    if not isinstance(reasoning, str) or not reasoning.strip():
        return ""

    if (response_format or {}).get("type") == "json_object":
        return _extract_first_json_object(reasoning)
    return ""


class AzureGPT4oMiniClient(BaseLLMClient):
    """T2: GPT-4o-mini — Fast structured JSON, workhorse."""

    name = "gpt-4o-mini"
    provider = "azure-openai"

    def __init__(self):
        endpoint = settings.AZURE_GPT4O_MINI_ENDPOINT.strip().strip('"')
        api_key = settings.AZURE_GPT4O_MINI_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint.rstrip("/") if endpoint else None,
                api_key=api_key,
                timeout=12.0,
                max_retries=0,
            )
            if endpoint
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("GPT-4o-mini not configured")

        start = time.monotonic()
        kwargs: dict = {
            "model": model or settings.AZURE_GPT4O_MINI_DEPLOYMENT.strip().strip('"'),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=_message_text(resp.choices[0].message, response_format),
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzurePhi4Client(BaseLLMClient):
    """T0.5: Phi-4-reasoning — Reasoning and problem solving."""

    name = "phi-4-reasoning"
    provider = "azure-ai"

    def __init__(self):
        endpoint = settings.PHI4_REASONING_ENDPOINT.strip().strip('"')
        api_key = settings.PHI4_REASONING_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint.rstrip("/") if endpoint else None,
                api_key=api_key,
            )
            if endpoint
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("Phi-4-reasoning not configured")

        start = time.monotonic()
        deployment = settings.PHI4_REASONING_DEPLOYMENT.strip().strip('"')
        kwargs: dict = {
            "model": model or deployment,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        content = _message_text(resp.choices[0].message, response_format)

        # Handle reasoning model - content may be None but reasoning in reasoning_content
        if not content and hasattr(resp.choices[0].message, "reasoning_content"):
            reasoning = resp.choices[0].message.reasoning_content
            if reasoning:
                # Extract final answer from reasoning
                lines = reasoning.split("\n")
                content = lines[-1] if lines else "[See reasoning]"

        return LLMResponse(
            content=content,
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzureDeepSeekClient(BaseLLMClient):
    """T1: DeepSeek-V3.2 — Storytelling & narrative content."""

    name = "deepseek-v3"
    provider = "azure-ai"

    def __init__(self):
        endpoint = settings.DEEPSEEK_ENDPOINT.strip().strip('"')
        api_key = settings.DEEPSEEK_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint.rstrip("/") if endpoint else None,
                api_key=api_key,
            )
            if endpoint
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("DeepSeek-V3 not configured")

        start = time.monotonic()
        kwargs: dict = {
            "model": model or settings.DEEPSEEK_MODEL_NAME.strip().strip('"'),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=_message_text(resp.choices[0].message, response_format),
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzureKimiClient(BaseLLMClient):
    """T0: Kimi-K2-Thinking — Deep reasoning & planning."""

    name = "kimi-k2-thinking"
    provider = "azure-ai"

    def __init__(self):
        endpoint = _normalize_openai_v1_endpoint(settings.AZURE_KIMI_ENDPOINT)
        api_key = settings.AZURE_KIMI_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint if endpoint else None,
                api_key=api_key,
                timeout=80.0,
                max_retries=0,
            )
            if (endpoint and api_key)
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 8192,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("Kimi-K2 not configured")

        start = time.monotonic()
        completion_budget = max_tokens
        if (response_format or {}).get("type") == "json_object":
            # Kimi-K2-Thinking spends part of the completion budget in
            # provider-side reasoning. The design director previously sent
            # 800 tokens, causing finish_reason=length and empty content even
            # though the deployment was healthy. Give JSON-mode calls enough
            # room to reach the final assistant content.
            completion_budget = max(max_tokens, 4096)
        kwargs: dict = {
            "model": model or settings.AZURE_KIMI_DEPLOYMENT.strip().strip('"'),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": completion_budget,
        }
        if response_format:
            kwargs["response_format"] = response_format

        async with _KIMI_THINKING_SEMAPHORE:
            resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=_message_text(resp.choices[0].message, response_format),
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzureKimi26Client(BaseLLMClient):
    """T0+: Kimi-K2.6 — Premium strategist and targeted rewriter.

    Narrowly wired: only two router TaskTypes route here, and the router
    enforces a per-project call budget so cost never blows up. All the
    client does is speak the OpenAI-compatible REST API against the Azure
    AI endpoint defined under the `Kimi2.6_*` env keys.
    """

    name = "kimi-2.6"
    provider = "azure-ai"

    def __init__(self):
        endpoint = _normalize_openai_v1_endpoint(settings.AZURE_KIMI26_ENDPOINT)
        api_key = settings.AZURE_KIMI26_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint if endpoint else None,
                api_key=api_key,
                timeout=80.0,
                max_retries=0,
            )
            if (endpoint and api_key)
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.6,
        max_tokens: int = 8192,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("Kimi-K2.6 not configured")

        start = time.monotonic()
        completion_budget = max_tokens
        if (response_format or {}).get("type") == "json_object":
            completion_budget = max(max_tokens, 4096)
        kwargs: dict = {
            "model": model or settings.AZURE_KIMI26_DEPLOYMENT.strip().strip('"'),
            "messages": messages,
            "temperature": temperature,
            "max_tokens": completion_budget,
        }
        if response_format:
            kwargs["response_format"] = response_format

        async with _KIMI26_SEMAPHORE:
            resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=_message_text(resp.choices[0].message, response_format),
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzureMistralClient(BaseLLMClient):
    """T3: Mistral-medium-2505 — Technical & code content."""

    name = "mistral-medium"
    provider = "azure-ai"

    def __init__(self):
        endpoint = settings.MISTRAL_ENDPOINT.strip().strip('"')
        api_key = settings.MISTRAL_API_KEY.strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint.rstrip("/") if endpoint else None,
                api_key=api_key,
            )
            if endpoint
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("Mistral not configured")

        deployment = settings.MISTRAL_DEPLOYMENT.strip().strip('"')
        start = time.monotonic()
        kwargs: dict = {
            "model": model or deployment,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=resp.choices[0].message.content or "",
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )


class AzureGPTOssClient(BaseLLMClient):
    """T2.5: gpt-oss-120b — Open-weights 120B workhorse (Azure deployment).

    Use cases: long-context structured generation, narrative drafting,
    a strong general fallback when proprietary Azure quotas are saturated.
    """

    name = "gpt-oss-120b"
    provider = "azure-openai"

    def __init__(self):
        endpoint = (settings.GPT_OSS_ENDPOINT or "").strip().strip('"')
        api_key = (settings.GPT_OSS_API_KEY or "").strip().strip('"')
        self._client = (
            AsyncOpenAI(
                base_url=endpoint.rstrip("/") if endpoint else None,
                api_key=api_key,
            )
            if endpoint and api_key
            else None
        )

    async def complete(
        self,
        messages: list[dict[str, str]],
        model: Optional[str] = None,
        temperature: float = 0.7,
        max_tokens: int = 4096,
        response_format: Optional[dict] = None,
    ) -> LLMResponse:
        if not self._client:
            raise ConnectionError("gpt-oss-120b not configured")

        deployment = (settings.GPT_OSS_DEPLOYMENT or "gpt-oss-120b").strip().strip('"')
        start = time.monotonic()
        kwargs: dict = {
            "model": model or deployment,
            "messages": messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if response_format:
            kwargs["response_format"] = response_format

        resp = await self._client.chat.completions.create(**kwargs)
        elapsed = int((time.monotonic() - start) * 1000)

        return LLMResponse(
            content=resp.choices[0].message.content or "",
            model=self.name,
            provider=self.provider,
            tokens_used=resp.usage.total_tokens if resp.usage else 0,
            latency_ms=elapsed,
        )
