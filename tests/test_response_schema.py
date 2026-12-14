"""
Unit tests for the ``ai_edit.schema.AIResponse`` model and the response-
validation pipeline.

These tests cover:
1. Successful object creation for every allowed ``action`` value.
2. Validation failures for a variety of error scenarios.
3. (De)serialisation helpers: ``to_dict``/``to_json`` and
   ``from_dict``/``from_json`` round-trips.
4. Integration with the validation pipeline when the feature flag
   ``AI_EDIT_VALIDATE_RESPONSES`` is enabled.
"""

from __future__ import annotations

import json
import os
from typing import Any, Dict, List, Tuple

import pytest

from ai_edit.schema import AIResponse
from ai_edit.core.pipeline import ValidationError, validate_response


# --------------------------------------------------------------------------- #
# Helper utilities
# --------------------------------------------------------------------------- #
def _make_valid_cases() -> List[Tuple[Dict[str, Any], AIResponse]]:
    """Return a list of (input_dict, expected_object) tuples for success cases."""
    cases: List[Tuple[Dict[str, Any], AIResponse]] = []

    # 1) create
    create_d = {"path": "dist/new.txt", "action": "create", "content": "hello"}
    cases.append((create_d, AIResponse(**create_d)))

    # 2) replace
    replace_d = {"path": "dist/old.txt", "action": "replace", "content": "updated"}
    cases.append((replace_d, AIResponse(**replace_d)))

    # 3) remove
    remove_d = {"path": "obsolete.cfg", "action": "remove"}
    cases.append((remove_d, AIResponse(**remove_d)))

    # 4) patch
    patch_content = "--- obsolete.cfg\n+++ obsolete.cfg\n@@\n-old\n+new\n"
    patch_d = {"path": "obsolete.cfg", "action": "patch", "content": patch_content}
    expected_patch = AIResponse(**patch_d)
    # Patch actions should default `patch_format` to "unified_diff"
    assert expected_patch.patch_format == "unified_diff"
    cases.append((patch_d, expected_patch))

    return cases


# --------------------------------------------------------------------------- #
# Successful creation
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize("data, expected", _make_valid_cases())
def test_successful_creation(data: Dict[str, Any], expected: AIResponse) -> None:
    obj = AIResponse(**data)
    assert obj == expected
    # Ensure __post_init__ side-effects (e.g. default patch_format) took place
    assert obj.to_dict(include_none=True) == expected.to_dict(include_none=True)


# --------------------------------------------------------------------------- #
# Validation failures
# --------------------------------------------------------------------------- #
@pytest.mark.parametrize(
    "bad_kwargs, err_fragment",
    [
        ({"action": "create", "content": "hi"}, "`path`"),  # Missing path
        ({"path": "foo.txt", "action": "unknown"}, "`action`"),  # Invalid action
        ({"path": "foo.txt", "action": "create"}, "`content`"),  # Missing content
        (
            {
                "path": "foo.txt",
                "action": "patch",
                "content": "---\n+++",
                "patch_format": "context",
            },
            "`patch_format`",
        ),  # Invalid patch_format
        (
            {
                "path": "foo.txt",
                "action": "remove",
                "content": "something",
            },
            "omit",
        ),  # content not allowed for remove
        (
            {
                "path": "foo.txt",
                "action": "replace",
                "content": "hi",
                "old_content_hash": "bad-hash",
            },
            "`old_content_hash`",
        ),  # Invalid hash format
    ],
)
def test_validation_failures(bad_kwargs: Dict[str, Any], err_fragment: str) -> None:
    with pytest.raises(ValueError) as exc:
        AIResponse(**bad_kwargs)
    assert err_fragment in str(exc.value)


# --------------------------------------------------------------------------- #
# Serialisation / Deserialisation helpers
# --------------------------------------------------------------------------- #
def test_serialisation_roundtrip() -> None:
    original = AIResponse(path="foo.txt", action="remove")
    json_str = original.to_json()  # serialise
    reconstructed = AIResponse.from_json(json_str)  # deserialise
    assert reconstructed == original


# --------------------------------------------------------------------------- #
# Pipeline integration with feature flag
# --------------------------------------------------------------------------- #
def test_pipeline_validation_enabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When the feature flag is enabled, valid payloads should be returned as a
    list of ``AIResponse`` objects, whereas invalid payloads raise
    ``ValidationError``.
    """
    monkeypatch.setenv("AI_EDIT_VALIDATE_RESPONSES", "1")

    # Valid payload → returns list with one AIResponse
    payload = json.dumps([{"path": "foo.txt", "action": "remove"}])
    responses = validate_response(payload)
    assert len(responses) == 1
    assert isinstance(responses[0], AIResponse)

    # Invalid payload → raises ValidationError
    bad_payload = json.dumps([{"action": "remove"}])  # Missing path
    with pytest.raises(ValidationError):
        validate_response(bad_payload)


def test_pipeline_validation_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    """
    When the feature flag is NOT enabled, the function should short-circuit and
    return an empty list without validating the JSON payload.
    """
    monkeypatch.delenv("AI_EDIT_VALIDATE_RESPONSES", raising=False)

    # Even an invalid payload should not raise when validation is disabled
    invalid_json = json.dumps([{"action": "remove"}])  # Missing path
    assert validate_response(invalid_json) == []