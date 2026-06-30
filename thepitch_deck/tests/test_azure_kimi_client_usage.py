from types import SimpleNamespace

from app.services.llm.azure_client import (
    _extract_first_json_object,
    _message_text,
    _normalize_openai_v1_endpoint,
)


def test_normalize_openai_v1_endpoint_accepts_service_root():
    endpoint = "https://example.services.ai.azure.com"

    assert _normalize_openai_v1_endpoint(endpoint) == (
        "https://example.services.ai.azure.com/openai/v1"
    )


def test_normalize_openai_v1_endpoint_does_not_duplicate_suffix():
    endpoint = "https://example.services.ai.azure.com/openai/v1/"

    assert _normalize_openai_v1_endpoint(endpoint) == (
        "https://example.services.ai.azure.com/openai/v1"
    )


def test_message_text_prefers_normal_content():
    message = SimpleNamespace(content='{"ok": true}', reasoning_content="hidden")

    assert _message_text(message, {"type": "json_object"}) == '{"ok": true}'


def test_message_text_salvages_json_from_reasoning_content_only_in_json_mode():
    message = SimpleNamespace(
        content="",
        reasoning_content='thinking... final answer: {"status": "ok", "score": 1}',
    )

    assert _message_text(message, {"type": "json_object"}) == (
        '{"status": "ok", "score": 1}'
    )
    assert _message_text(message, None) == ""


def test_extract_first_json_object_ignores_non_json_prefix():
    assert _extract_first_json_object('prefix {"a": 1} suffix {"b": 2}') == '{"a": 1}'
