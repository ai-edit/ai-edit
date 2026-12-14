"""
ai_edit.core.pipeline
=====================

Light-weight validation pipeline for AI assistant responses.

This module provides two public symbols that are used by both the
CLI layer *and* the test-suite:

1. ``validate_response`` – Validate an *assistant* message (raw text)
   according to the canonical JSON array schema.  Validation is only
   performed when the environment variable ``AI_EDIT_VALIDATE_RESPONSES``
   is *truthy* – otherwise the function becomes a no-op and returns an
   empty list.

2. ``ValidationError`` – Raised when the input payload violates the
   schema while validation is enabled.

The design purposefully keeps the implementation minimal so that the
pipeline can be swapped out by a more sophisticated version in the
future without touching the public interface.
"""

from __future__ import annotations

import json
import os
from typing import List

from ai_edit.schema import AIResponse

__all__ = ["ValidationError", "validate_response"]


class ValidationError(RuntimeError):
    """Raised when a response fails schema validation."""


# --------------------------------------------------------------------------- #
# Public helper
# --------------------------------------------------------------------------- #
def _truthy_env(var_name: str) -> bool:
    """
    Return ``True`` when *var_name* exists in the environment and is set to a
    *truthy* value (``1``, ``true``, ``yes`` – case-insensitive).
    """
    value = os.getenv(var_name)
    if value is None:
        return False
    return value.strip().lower() in {"1", "true", "yes", "on"}


def validate_response(raw_text: str) -> List[AIResponse]:
    """
    Validate *raw_text* (assistant output) against the official response
    schema.

    Behaviour depends on the ``AI_EDIT_VALIDATE_RESPONSES`` feature flag:

    • Flag **enabled**  →  Perform validation, returning a *list* of
      :class:`ai_edit.schema.AIResponse` objects on success or raising
      :class:`ValidationError` on failure.

    • Flag **disabled** →  Short-circuit early and return an **empty**
      list.  This allows the rest of the pipeline to keep working while
      the schema is being rolled out incrementally.
    """
    if not _truthy_env("AI_EDIT_VALIDATE_RESPONSES"):
        # Validation disabled – short-circuit
        return []

    # ------------------------------------------------------------------ #
    # Attempt to parse the text as *pure* JSON.  The CLI already strips
    # Markdown fences before invoking this helper, so we go straight to
    # json.loads.
    # ------------------------------------------------------------------ #
    try:
        data = json.loads(raw_text)
    except json.JSONDecodeError as exc:
        raise ValidationError(f"Assistant output is not valid JSON: {exc}") from exc

    if not isinstance(data, list):
        raise ValidationError("Top-level JSON element must be an array (list)")

    validated: List[AIResponse] = []
    try:
        for idx, element in enumerate(data):
            try:
                validated.append(AIResponse.from_dict(element))
            except Exception as inner_exc:  # noqa: BLE001 – propagate with context
                raise ValidationError(
                    f"Element at index {idx} does not conform to the schema: {inner_exc}"
                ) from inner_exc
    except ValidationError:
        # Re-raise unchanged to keep caller logic simple.
        raise

    return validated