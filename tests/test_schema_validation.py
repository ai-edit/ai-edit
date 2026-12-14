"""
Integration-level tests for the `validate_response` helper that validate an
*entire* assistant message (raw JSON string).

These tests focus on the **array-based** response schema that is now required
by the pipeline.  They purposefully exercise scenarios that sit outside the
scope of the unit tests in ``tests/test_response_schema.py``.

Covered cases
-------------
1. Successful validation for multiple well-formed file-operation objects.
2. Failure when the top-level JSON element is *not* an array.
3. Failure when any array element is not an object / dict.
4. Failure when an element object violates the per-item schema.
5. Failure when the assistant output is not valid JSON.
"""

from __future__ import annotations

import json
from typing import List

import pytest

from ai_edit.core.pipeline import ValidationError, validate_response
from ai_edit.schema import AIResponse


# --------------------------------------------------------------------------- #
# Helper: build a minimal but valid AIResponse dict
# --------------------------------------------------------------------------- #
def _make_obj(path: str = "file.txt", action: str = "remove") -> dict:
    dct: dict = {"path": path, "action": action}
    if action != "remove":
        dct["content"] = "dummy"
    return dct


# --------------------------------------------------------------------------- #
# 1) Successful validation
# --------------------------------------------------------------------------- #
def test_validate_success_multiple(monkeypatch: pytest.MonkeyPatch) -> None:
    """A payload with two valid objects should be accepted and returned."""
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "true")

    payload = json.dumps([_make_obj("a.txt", "remove"), _make_obj("b.txt", "create")])
    responses: List[AIResponse] = validate_response(payload)

    assert len(responses) == 2
    assert all(isinstance(r, AIResponse) for r in responses)
    assert [r.path for r in responses] == ["a.txt", "b.txt"]


# --------------------------------------------------------------------------- #
# 2) Top-level must be an array
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "bad_json",
    [
        json.dumps({}),  # Empty object
        json.dumps(_make_obj()),  # Single object not wrapped in list
        json.dumps("just a string"),  # Primitive type
        json.dumps(123),  # Number
    ],
)
def test_top_level_not_array(monkeypatch: pytest.MonkeyPatch, bad_json: str) -> None:
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "1")
    with pytest.raises(ValidationError, match="array"):
        validate_response(bad_json)


# --------------------------------------------------------------------------- #
# 3) All elements must be objects
# --------------------------------------------------------------------------- #
def test_element_not_object(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "yes")
    bad_payload = json.dumps([_make_obj(), "oops string"])
    with pytest.raises(ValidationError, match="index 1"):
        validate_response(bad_payload)


# --------------------------------------------------------------------------- #
# 4) Invalid element object (missing required fields, etc.)
# --------------------------------------------------------------------------- #
def test_invalid_element_schema(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "on")
    # Missing 'path'
    bad_payload = json.dumps([{"action": "remove"}])
    with pytest.raises(ValidationError, match="index 0"):
        validate_response(bad_payload)


# --------------------------------------------------------------------------- #
# 5) Invalid JSON should raise
# --------------------------------------------------------------------------- #
def test_invalid_json(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "true")
    bad_json = "[{ invalid json ]"
    with pytest.raises(ValidationError, match="valid JSON"):
        validate_response(bad_json)