"""
Enhanced AI response parser.

This version supports the **JSON array schema** described in
``docs/response_schema_overview.md`` while remaining backward-compatible
with the previous fenced-code-block format and ``<tool_call>`` helpers.

Detection order (highest priority first)
----------------------------------------
1. ``<tool_call>`` XML snippets – returned verbatim for the tool runner.
2. Pure JSON array that follows the new response schema (optionally
   wrapped in `` ```json `` fences).
3. Legacy fenced code blocks (full-file or unified diff).

When a JSON array is detected every element is validated against
:class:`ai_edit.schema.AIResponse`.  The function returns a list whose
entries are *either* fully-validated ``AIResponse`` instances (for the
JSON path) *or* the legacy operation dictionaries.
"""

from __future__ import annotations

import json
import re
from typing import Any, Dict, List

from ai_edit.schema import AIResponse

__all__ = ["parse_ai_response"]


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #
def parse_ai_response(response: str) -> List[Any]:  # noqa: ANN401 – mixed types
    """
    Parse *response* coming from the AI assistant.

    Returns
    -------
    list
        • If a JSON array schema is detected → ``List[AIResponse]``  
        • Else → legacy list of operation dictionaries.
    """
    # 1. Tool-calls have absolute priority
    tool_ops = _parse_tool_calls(response)
    if tool_ops:
        return tool_ops

    # 2. Try the new JSON array schema
    json_ops = _parse_json_array(response)
    if json_ops:
        return json_ops

    # 3. Fallback to legacy code-block parsing
    return _parse_code_blocks(response)


# --------------------------------------------------------------------------- #
# JSON-array parsing helpers
# --------------------------------------------------------------------------- #
_JSON_FENCE_RE = re.compile(
    r"```json\s*(?P<json>\[.*?])\s*```", re.DOTALL | re.IGNORECASE
)  # fenced JSON block
# Loose array – first '[' … last ']' in the whole message
_FIRST_BRACKET_RE = re.compile(r"\[")


def _extract_json_candidate(text: str) -> str | None:
    """Return a candidate JSON array string or ``None``."""
    # 1. Fenced ```json block
    fenced_match = _JSON_FENCE_RE.search(text)
    if fenced_match:
        return fenced_match.group("json")

    # 2. Unfenced – look for the first '[' and the last ']'
    start_m = _FIRST_BRACKET_RE.search(text)
    if not start_m:
        return None
    start_idx = start_m.start()
    end_idx = text.rfind("]")
    if end_idx == -1 or end_idx <= start_idx:
        return None
    return text[start_idx : end_idx + 1]


def _parse_json_array(response: str) -> List[AIResponse]:
    """
    Attempt to extract and validate a JSON array based on the official schema.
    If extraction/validation fails an **empty list** is returned so that the
    caller can try other strategies.
    """
    candidate = _extract_json_candidate(response)
    if candidate is None:
        return []

    try:
        data = json.loads(candidate)
    except json.JSONDecodeError:
        return []

    if not isinstance(data, list):
        return []

    validated: List[AIResponse] = []
    try:
        for idx, element in enumerate(data):
            validated.append(AIResponse.from_dict(element))
    except Exception as exc:  # noqa: BLE001 – propagate aggregated validation
        # Early exit on first validation failure – treat as non-JSON response
        # so that legacy parsing may salvage something useful.
        # Optional: log or store exc message for higher layers.
        return []

    return validated


# --------------------------------------------------------------------------- #
# Legacy fenced-code-block parsing (unchanged)
# --------------------------------------------------------------------------- #
_FILE_BLOCK_RE = re.compile(r"```(\w+):(.+)")
_DIFF_LIKE_LANGUAGES = {"diff", "patch"}


def _parse_code_blocks(response: str) -> List[Dict[str, Any]]:
    """
    Extract file operations from fenced code blocks (legacy format).

    Supports nested fences and differentiates between full-file and diff
    payloads.  Includes basic error-recovery for unclosed fences.
    """
    operations: List[Dict[str, Any]] = []

    lines = response.splitlines()
    in_block = False
    fence_depth = 0
    language = ""
    file_path = ""
    content_lines: List[str] = []

    for line in lines:
        if not in_block:
            match = _FILE_BLOCK_RE.match(line)
            if match:
                language, file_path = match.group(1).strip(), match.group(2).strip()
                in_block = True
                fence_depth = 1
                content_lines = []
            continue

        # Inside a block -------------------------------------------------- #
        if line.strip().startswith("```"):
            if line.strip() == "```":
                fence_depth -= 1
            else:
                fence_depth += 1

            if fence_depth == 0:
                kind = "diff" if language.lower() in _DIFF_LIKE_LANGUAGES else "full"
                operations.append(
                    {
                        "type": "modify_file",
                        "path": file_path,
                        "kind": kind,
                        "content": "\n".join(content_lines).strip("\n"),
                    }
                )
                in_block = False
                language = ""
                file_path = ""
                content_lines = []
            continue

        content_lines.append(line)

    # Error-recovery for unclosed fence
    if in_block:
        kind = "diff" if language.lower() in _DIFF_LIKE_LANGUAGES else "full"
        operations.append(
            {
                "type": "modify_file",
                "path": file_path,
                "kind": kind,
                "content": "\n".join(content_lines).strip("\n"),
                "warning": "unclosed_fence_recovered",
            }
        )

    return operations


# --------------------------------------------------------------------------- #
# Tool-call parsing (unchanged)
# --------------------------------------------------------------------------- #
_TOOL_CALL_RE = re.compile(
    r"<tool_call>.*?<name>(?P<name>.*?)</name>.*?"
    r"<path>(?P<path>.*?)</path>.*?</tool_call>",
    re.DOTALL,
)


def _parse_tool_calls(response: str) -> List[Dict[str, Any]]:
    """
    Find and parse ``<tool_call>`` XML snippets.

    Supports the two built-in tools: ``read_file`` and ``list_files``.
    """
    operations: List[Dict[str, Any]] = []
    for match in _TOOL_CALL_RE.finditer(response):
        tool_name = match.group("name").strip()
        path = match.group("path").strip()
        if tool_name in {"read_file", "list_files"}:
            operations.append({"type": tool_name, "path": path})
    return operations
