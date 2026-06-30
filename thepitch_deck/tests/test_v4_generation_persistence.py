from __future__ import annotations

from datetime import datetime, timezone

from app.routers.generation_v4 import _mongo_safe_document


def test_mongo_safe_document_stringifies_nested_integer_keys() -> None:
    now = datetime.now(timezone.utc)
    raw = {
        "trust_data": {
            "provenance_labels": {
                0: {"headline": "verified"},
                1: {"body": "narrative"},
            }
        },
        "deck_spec": {
            "slide_contracts": {
                0: {"layout": "title-only"},
            }
        },
        "compiled_slides": [
            {
                "slide_index": 0,
                "frames_by_index": {0: {"x": 0.1}},
            }
        ],
        "completed_at": now,
    }

    safe = _mongo_safe_document(raw)

    assert safe["trust_data"]["provenance_labels"] == {
        "0": {"headline": "verified"},
        "1": {"body": "narrative"},
    }
    assert safe["deck_spec"]["slide_contracts"] == {
        "0": {"layout": "title-only"},
    }
    assert safe["compiled_slides"][0]["frames_by_index"] == {"0": {"x": 0.1}}
    assert safe["completed_at"] is now
