# ai-edit Usage Guide

This document explains how to use **ai-edit** after the introduction of the new *JSON-array response schema*.  
For a detailed reference of every response-object field see `docs/response_schema_overview.md`.

---

## Quick Example

ai-edit "Add a new helper function to utils/math.py"

If the assistant decides to create a new file it will now respond with something like:

[
  {
    "path": "utils/math.py",
    "action": "create",
    "syntax": "python",
    "content": "def add(a, b):\n    return a + b\n"
  }
]

You can preview the generated changes with the **dry-run** flag:

ai-edit --dry-run "Add docstrings to all public functions"

---

## Safety Flags

| Flag            | Purpose                                               |
|-----------------|-------------------------------------------------------|
| `--dry-run`     | Show the diff / file contents without applying them.  |
| `--backup`      | Create a copy of every file **before** it gets edited |
| `--interactive` | Ask for confirmation before each file is modified     |

---

## Advanced Examples

### 1. Replacing a File

[
  {
    "path": "services/email.py",
    "action": "replace",
    "syntax": "python",
    "content": "<full file text here>"
  }
]

### 2. Applying a Patch

[
  {
    "path": "utils/strings.py",
    "action": "patch",
    "patch_format": "unified_diff",
    "syntax": "python",
    "content": "--- utils/strings.py\n+++ utils/strings.py\n@@\n-return -1\n+return None\n"
  }
]

### 3. Removing a File

[
  {
    "path": "obsolete/config.yml",
    "action": "remove"
  }
]

---

## Notes

1. Always commit your work before running **ai-edit** so you can easily revert if needed.
2. The tool stores backups in `.ai-edit-backups/` when `--backup` is enabled.
3. Combine `--interactive` and `--dry-run` for maximum safety during large refactors.

Happy coding! 🎉