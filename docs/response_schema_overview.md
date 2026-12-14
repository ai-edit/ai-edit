# Response Schema Overview

The assistant must return **one JSON array** where each element is an object that describes a single file operation.

## Required Fields (every object)

| Field | Type | Description | Constraints |
|-------|------|-------------|-------------|
| `path` | string | Repository-relative file path. | Use `"dist/"` as the root when creating files inside a distribution folder. |
| `action` | enum (`"create"`, `"replace"`, `"remove"`, `"patch"`) | The file operation to perform. | Must be **exactly** one of the four allowed strings. |

## Conditionally-Required Field

| Field | Type | Required When | Description |
|-------|------|---------------|-------------|
| `content` | string | • Always required for `"create"` and `"replace"` (full file text).<br>• Required for `"patch"` (unified diff).<br>• Optional for `"remove"` (may be empty or omitted). | File contents or diff, depending on `action`. |

## Optional Fields

| Field | Type | Applies To | Default / Notes |
|-------|------|------------|-----------------|
| `syntax` | string | Any `action` | Language identifier for syntax highlighting. |
| `patch_format` | string (`"unified_diff"`) | `"patch"` only | Identifies diff format. |
| `is_binary` | boolean | Any `action` | Defaults to `false`. |
| `old_content_hash` | string (`sha256:…`) | Typically `"patch"` | Include when `read_file()` was used to verify the patch. |
| `notes` | string | Any `action` | Optional human-readable explanation. |

## Global Rules & Constraints

1. Output **valid JSON only** – no Markdown or extra text.
2. Each element **must** have the required fields (`path`, `action`) and any additional fields mandated by the chosen `action`.
3. `content` format depends on `action`:  
   • `"create"` & `"replace"` – full file text  
   • `"patch"` – unified diff (`--- file\n+++ file\n@@ …`)  
   • `"remove"` – empty string or omitted  
4. When a diff is provided (`"patch"`), set `"patch_format": "unified_diff"`.  
5. If `read_file()` was invoked, include `"old_content_hash"` exactly as returned to ensure patch verification.  
6. Only use `"notes"` for explanations; do not add commentary elsewhere.  
7. The `is_binary` flag is optional; omit or set to `false` for text files.