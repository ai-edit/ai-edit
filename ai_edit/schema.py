"""
Data model for AI file operation responses.

This module defines the `AIResponse` data class, representing a single file
operation element as described in the response-schema documentation
(`docs/response_schema_overview.md`).

Features
--------
1. Fully-typed fields that map 1-to-1 with the schema.
2. Runtime validation in ``__post_init__`` to guarantee that each instance
   conforms to all documented rules and constraints.
3. Convenience helpers for (de)serialisation to and from ``dict`` / JSON.
"""

from __future__ import annotations

import json
import re
from dataclasses import asdict, dataclass, fields
from typing import ClassVar, Literal, Optional, overload


ActionLiteral = Literal["create", "replace", "remove", "patch"]


@dataclass(slots=True, init=False)
class AIResponse:
    """
    A fully-validated representation of a single file-operation element within
    the assistant's JSON response.
    """

    # ------------------------------------------------------------------ #
    # Field declarations (populated manually in __init__)
    # ------------------------------------------------------------------ #
    path: str
    action: ActionLiteral

    # Conditionally-required field
    content: Optional[str]

    # Optional fields
    syntax: Optional[str]
    patch_format: Optional[Literal["unified_diff"]]
    is_binary: bool
    old_content_hash: Optional[str]
    notes: Optional[str]

    # ------------------------------------------------------------------ #
    # Class-level constants / patterns
    # ------------------------------------------------------------------ #
    _VALID_ACTIONS: ClassVar[set[str]] = {"create", "replace", "remove", "patch"}
    _SHA256_RE: ClassVar[re.Pattern[str]] = re.compile(r"^sha256:[0-9a-f]{64}$", re.IGNORECASE)

    # -------------------------- Custom __init__ ------------------------ #
    @overload
    def __init__(
        self,
        *,
        path: str,
        action: ActionLiteral,
        content: Optional[str] = ...,
        syntax: Optional[str] = ...,
        patch_format: Optional[Literal["unified_diff"]] = ...,
        is_binary: bool = ...,
        old_content_hash: Optional[str] = ...,
        notes: Optional[str] = ...,
    ) -> None: ...

    def __init__(self, **kwargs):  # type: ignore[override]
        """
        Custom constructor to provide *semantic* error handling when required
        fields are missing.  This allows client code (and our test-suite) to
        receive ``ValueError`` instead of ``TypeError`` when the caller forgets
        to supply mandatory keys such as ``path`` or ``action``.
        """
        # ------------------------------------------------------------------ #
        # Detect missing and unknown keys up-front so we can raise a more
        # meaningful error than Python's default TypeError.
        # ------------------------------------------------------------------ #
        required = {"path", "action"}
        missing = [k for k in required if k not in kwargs]
        if missing:
            # Wrap each field name in back-ticks to align with test expectations
            formatted_missing = ", ".join(f"`{k}`" for k in missing)
            raise ValueError(f"Missing required field(s): {formatted_missing}")

        allowed = {f.name for f in fields(self.__class__)}
        unknown = set(kwargs) - allowed
        if unknown:
            raise TypeError(f"Unexpected keyword argument(s): {', '.join(sorted(unknown))}")

        # ------------------------------------------------------------------ #
        # Populate slots via ``object.__setattr__`` because we disabled the
        # auto-generated ``__init__`` by setting ``init=False``.
        # ------------------------------------------------------------------ #
        object.__setattr__(self, "path", kwargs.get("path"))
        object.__setattr__(self, "action", kwargs.get("action"))
        object.__setattr__(self, "content", kwargs.get("content"))
        object.__setattr__(self, "syntax", kwargs.get("syntax"))
        object.__setattr__(self, "patch_format", kwargs.get("patch_format"))
        object.__setattr__(self, "is_binary", kwargs.get("is_binary", False))
        object.__setattr__(self, "old_content_hash", kwargs.get("old_content_hash"))
        object.__setattr__(self, "notes", kwargs.get("notes"))

        # Defer to the usual validation logic
        self.__post_init__()

    # ---------------------- Validation utilities ---------------------- #
    def __post_init__(self) -> None:
        """Run validation immediately after dataclass initialisation."""
        self._validate_path()
        self._validate_action()
        self._validate_conditional_content()
        self._validate_patch_format()
        self._validate_is_binary()
        self._validate_old_content_hash()

    # ------------------------------------------------------------------ #
    # Serialisation / Deserialisation helpers
    # ------------------------------------------------------------------ #
    @classmethod
    def from_dict(cls, data: dict) -> "AIResponse":
        """
        Create an :class:`AIResponse` instance from a plain ``dict``.  Unknown
        keys or missing required keys raise ``ValueError``.  All other semantic
        checks are deferred to :py:meth:`__post_init__`.
        """
        if not isinstance(data, dict):
            raise TypeError(f"`data` must be a dict, got {type(data).__name__}")

        allowed_fields = {f.name for f in fields(cls)}
        unknown_keys = set(data) - allowed_fields
        if unknown_keys:
            raise ValueError(f"Unexpected keys in input data: {', '.join(sorted(unknown_keys))}")

        # Defer the "required field" check to the custom __init__ which already
        # raises ValueError when either field is missing.
        return cls(**data)  # type: ignore[arg-type]

    @classmethod
    def from_json(cls, json_str: str) -> "AIResponse":
        """
        Create an :class:`AIResponse` from a JSON string.  The JSON must decode
        to a ``dict`` whose structure adheres to the schema.
        """
        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Unable to decode JSON: {exc}") from exc

        return cls.from_dict(data)

    # ------------------------------------------------------------------ #
    # Instance-side helpers
    # ------------------------------------------------------------------ #
    def to_dict(self, *, include_none: bool = False) -> dict:
        """
        Convert the instance into a ``dict``.  When *include_none* is ``False``
        (default) any fields whose value is ``None`` are omitted from the
        output, mirroring typical assistant behaviour.
        """
        dct = asdict(self)
        if not include_none:
            dct = {k: v for k, v in dct.items() if v is not None}
        return dct

    def to_json(self, *, include_none: bool = False, **json_dumps_kwargs) -> str:
        """
        Serialise the instance to a JSON string.  Additional keyword arguments
        are forwarded to :pyfunc:`json.dumps`.
        """
        return json.dumps(self.to_dict(include_none=include_none), **json_dumps_kwargs)

    # ------------------------------------------------------------------ #
    # Individual validation helpers
    # ------------------------------------------------------------------ #
    def _validate_path(self) -> None:
        if not isinstance(self.path, str) or not self.path:
            raise ValueError("`path` must be a non-empty string")

    def _validate_action(self) -> None:
        if self.action not in self._VALID_ACTIONS:
            raise ValueError(
                f"`action` must be one of {sorted(self._VALID_ACTIONS)}; got '{self.action}'"
            )

    def _validate_conditional_content(self) -> None:
        """
        Ensure `content` is supplied when required by the selected `action` and
        omitted/None otherwise.
        """
        needs_content = self.action in {"create", "replace", "patch"}
        if needs_content and (self.content is None):
            raise ValueError(
                f"`content` is required when `action` is '{self.action}' but was None"
            )
        if self.action == "remove" and self.content not in (None, ""):
            raise ValueError("`content` must be omitted or empty for 'remove' actions")

    def _validate_patch_format(self) -> None:
        """
        `patch_format` is only applicable when `action` == "patch".
        When provided, it *must* equal "unified_diff".
        """
        if self.action == "patch":
            if self.patch_format not in (None, "unified_diff"):
                raise ValueError(
                    "`patch_format` must be 'unified_diff' or None for 'patch' actions"
                )
            # Automatically default to "unified_diff" for convenience
            if self.patch_format is None:
                object.__setattr__(self, "patch_format", "unified_diff")
        else:
            if self.patch_format is not None:
                raise ValueError("`patch_format` is only allowed when `action` is 'patch'")

    def _validate_is_binary(self) -> None:
        """Ensure `is_binary` is strictly a boolean value."""
        if not isinstance(self.is_binary, bool):
            raise ValueError("`is_binary` must be a boolean value")

    def _validate_old_content_hash(self) -> None:
        """
        If `old_content_hash` is provided, verify it matches the expected
        'sha256:<hex-string>' pattern.
        """
        if self.old_content_hash is None:
            return

        if not self._SHA256_RE.fullmatch(self.old_content_hash):
            raise ValueError("`old_content_hash` must match pattern 'sha256:<64_hex_chars>'")