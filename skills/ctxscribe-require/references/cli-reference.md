# `ctxscribe` CLI Reference

Complete reference for the `ai-agent-router` JSON CLI (`ctxscribe`).

## Invocation

Run via `uvx` without cloning the repository or creating a local virtual environment:

```bash
# Primary (from GitHub source)
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe <subcommand> [options]

# When installed from PyPI
uvx --from ctxaiscribe ctxscribe <subcommand> [options]
```

If the `ctxscribe` launcher cannot start (a `uv trampoline` error in a sandbox), call the same CLI through Python:

```bash
python -m ctxscribe <subcommand> [options]                                   # if ctxscribe is installed in that Python
"$(uv tool dir)/ctxaiscribe/bin/python" -m ctxscribe <subcommand> [options]  # Windows: ...\ctxaiscribe\Scripts\python.exe
```

### Global Options

| Flag | Description |
| --- | --- |
| `--version` | Print package version (`2.1.0`) and exit `0`. |
| `--json` | Request JSON envelope output (supported both before and after subcommands; JSON output is always enabled). |
| `-h`, `--help` | Show CLI help and exit `0`. |

---

## Response Envelopes & Exit Codes

All subcommands write a single valid JSON object to `stdout` with no interactive prompts, tables, or progress bars. Diagnostic messages, if any, go to `stderr`.

### Success Envelope (Exit Code `0`)

```json
{
  "success": true,
  "data": {},
  "error": null
}
```

### Failure Envelope (Exit Code `1`)

```json
{
  "success": false,
  "data": null,
  "error": {
    "code": "ERROR_CODE",
    "message": "Human-readable description of the error."
  }
}
```

### Error Codes

| Code | Meaning | Typical Cause |
| --- | --- | --- |
| `PROJECT_UNRESOLVED` | Current working directory does not belong to any registered project and `--project` was omitted. | Running `list-modules`, `classify`, `save`, or `search` in an unregistered directory. Run `ctxscribe register . --json` first. |
| `PROJECT_NOT_FOUND` | Specified `--project` ID does not exist, is disabled, or its folder is missing on disk. | Typo in `--project` or deleted workspace directory. |
| `INVALID_MODULE` | Module ID is not valid for the project. | Note: In `classify` and `save`, an unknown `--module` returns exit `0` with `success: true` and `data.status: "needs_clarification"` (plus `available_modules`), rather than an error envelope. Malformed or duplicate module IDs in `modules.json` raise `INVALID_CONFIGURATION`. |
| `INVALID_ARGUMENT` | Missing required option, unknown subcommand/flag, or wrong argument type. | Omitting `--title` on `save`, omitting `--request` on `classify`, or passing a non-integer `--limit`. |
| `UNSAFE_PATH` | Path traversal, absolute path, or escape outside the registered project root. | A `modules_file` or module `file` path in `modules.json` pointing to `../../outside.md` or an absolute path. |
| `INVALID_CONFIGURATION` | Registry or `.ctxscribe/modules.json` is unreadable or fails schema validation. | Corrupt JSON, missing `modules` list, duplicate module IDs, or invalid module ID characters. |
| `GOVERNANCE_PACK_NOT_FOUND` | Specified governance pack ID does not exist in package packs or fails pack ID format rules. | Typo in `ctxscribe governance pack add <pack_id>` or unknown `--pack`. |
| `VERSION_CONFLICT` | `ctxscribe analysis save --base-version N` but the saved analysis is at another version. | Another agent updated the same subject; re-read it, merge, save again. |
| `ROUTER_ERROR` | General domain validation failure or unexpected runtime error. | Registering a non-existent directory, invalid `--id` format, or blank `--request` in `classify`. |

---

## Subcommands

### 1. `ctxscribe register`

Register a local project in the user's Router registry (`projects.json`) and initialize `.ctxscribe/modules.json` with only the catch-all `general` module if it does not already exist (modules are then discovered by scan or added with `ctxscribe add-modules`). Existing `modules.json` files are never overwritten.

**Syntax:**

```bash
ctxscribe register [path] [--path PATH] [--id ID] [--name NAME] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `path` (positional) | No | `.` | Project directory to register. |
| `--path PATH` | No | `None` | Explicit project directory path (takes precedence over positional `path` if both are supplied). |
| `--id ID` | No | Auto-slugified | Project ID (`2–64` chars matching `[a-zA-Z0-9][a-zA-Z0-9._-]{1,63}`). Derived from folder name if omitted. |
| `--name NAME` | No | Folder name | Human-readable project display name. |
| `--no-scan` | No | `false` | Skip automatic codebase scanning and module discovery. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe register . --json
```

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe register --path ./demo-crm --id demo-crm --name "Demo CRM" --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "name": "Demo CRM",
  "root": "E:\\Web\\demo-crm",
  "modules_file": "E:\\Web\\demo-crm\\.ctxscribe\\modules.json",
  "created_config": true,
  "scan": {
    "scanned": true,
    "generated_modules_count": 3,
    "added_modules": ["orders", "products"]
  }
}
```

- `created_config` is `true` when `.ctxscribe/modules.json` was freshly created, and `false` when an existing config was preserved.
- `scan` reports whether automatic scanning ran and which discovered modules were added directly into `modules.json`.

---

### 2. `ctxscribe list-projects` (alias: `list`)

List all projects currently registered in the local Router registry.

**Syntax:**

```bash
ctxscribe list-projects [--json]
```

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe list-projects --json
```

**Response `data`:**

```json
{
  "registry": "C:\\Users\\OS\\AppData\\Local\\AIRequirementRouter\\projects.json",
  "projects": [
    {
      "id": "demo-crm",
      "name": "Demo CRM",
      "root": "E:\\Web\\demo-crm",
      "enabled": true,
      "exists": true
    }
  ]
}
```

---

### 3. `ctxscribe list-modules` (alias: `modules`)

List all valid modules configured for a project, including their target Markdown file paths and keyword aliases.

**Syntax:**

```bash
ctxscribe list-modules [--project PROJECT_ID] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Registered project ID. If omitted, resolves the deepest registered project containing CWD. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe list-modules --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "modules": [
    {
      "id": "students",
      "name": "Students",
      "file": ".ctxscribe/requirements/students/student-requirement.md",
      "aliases": [
        "student",
        "students",
        "student roster",
        "student profiles",
        "learner",
        "trainee"
      ]
    }
  ]
}
```

---

### 4. `ctxscribe classify`

Validate an agent's semantic module selection and requirement type against the project's registered modules and local keyword rules.

**Syntax:**

```bash
ctxscribe classify --request TEXT [--project PROJECT_ID] [--module MODULE] [--type TYPE] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--request TEXT` (alias: `--text`) | Yes | — | Original requirement request text (must be non-empty). |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Registered project ID. |
| `--module MODULE` | No | `""` | Semantic primary module ID chosen by the agent. |
| `--type TYPE` | No | `"feature"` | Requirement type (e.g., `feature`, `ui`, `bug`, `rule`, `report`, `permission`, `integration`). |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe classify --request "Add birth-date column to the student list" --module students --type ui --json
```

**Response `data` (`status: "classified"`):**

```json
{
  "status": "classified",
  "project_id": "demo-crm",
  "module": "students",
  "module_name": "Students",
  "target_file": ".ctxscribe/requirements/students/student-requirement.md",
  "confidence": 0.74,
  "matched_aliases": ["student", "agent-semantic-selection"],
  "alternatives": [
    {
      "id": "teachers",
      "name": "Teachers",
      "file": ".ctxscribe/requirements/teachers/teacher-requirement.md",
      "score": 0.0,
      "matched": []
    }
  ],
  "requirement_type": "ui",
  "reason": "Agent semantic choice validated against registered modules and local rules."
}
```

**Response `data` (`status: "needs_clarification"`):**

Returned (still with exit code `0` and `success: true`) when the module is unknown, evidence is too weak (`confidence < 0.45`), or the agent's `--module` conflicts strongly with rule evidence:

```json
{
  "status": "needs_clarification",
  "project_id": "demo-crm",
  "module": null,
  "confidence": 0.65,
  "reason": "Agent semantic selection conflicts with strong module keyword evidence.",
  "agent_selected_module": "teachers",
  "rule_suggested_module": "students",
  "alternatives": [...]
}
```

Or when an unknown `--module` ID is passed:

```json
{
  "status": "needs_clarification",
  "reason": "Unknown module 'unknown-mod'.",
  "available_modules": ["students", "teachers", "sales", "reports", "permissions", "notifications", "general"]
}
```

---

### 5. `ctxscribe save`

Validate classification, check exact and fuzzy duplicates, and atomically append a formatted Markdown requirement block into the target module file.

**Syntax:**

```bash
ctxscribe save --module MODULE --title TITLE [--request TEXT] [--description DESC] [--type TYPE] [--criteria CRITERIA ...] [--related RELATED ...] [--project PROJECT_ID] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--module MODULE` | Yes | — | Primary target module ID from `list-modules`. |
| `--title TITLE` | Yes | — | Concise requirement title (truncated to 160 chars when saved). |
| `--request TEXT` | No | Value of `--title` | Original user request text. |
| `--description DESC` | No | Value of `--request` | Detailed requirement description preserving business context and constraints. |
| `--type TYPE` | No | `"feature"` | Requirement type. |
| `--criteria CRITERIA` | No | `["Clarify measurable acceptance criteria."]` | Repeatable acceptance criterion. Also accepts JSON arrays and semicolon-separated strings (commas are preserved verbatim). |
| `--related RELATED` | No | `None` | Repeatable related module IDs (also accepts JSON arrays and semicolon/comma-separated strings). Unknown IDs or the primary module ID are ignored. |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Registered project ID. |
| `--json` | No | Enabled | Emit JSON envelope. |

#### `--criteria` and `--related` Formats

Supported formats (evaluated after repeatable flags as JSON array, then `;`-separated, then `,`-separated for `--related` only):

1. **Repeatable flags (Recommended — safest across PowerShell, CMD, and POSIX shells):**

   ```bash
   uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe save \
     --module students \
     --title "Add birth-date column to student list" \
     --request "Add birth-date column to the student list and format it as dd/MM/yyyy" \
     --description "Display each student's birth date in the student roster table." \
     --type ui \
     --criteria "Birth-date column is visible in the student list" \
     --criteria "Dates render in dd/MM/yyyy format" \
     --related permissions \
     --json
   ```

2. **Semicolon-separated string:**

   ```bash
   --criteria "Display birth date; Format as dd/MM/yyyy; Sort ascending/descending"
   ```

3. **Comma-separated string (`--related` only; `--criteria` preserves commas verbatim):**

   ```bash
   --related "teachers,permissions"
   ```

   > **Note:** `--criteria` does not split on commas so natural-language criteria like `"Given X, do Y"` remain a single item. Use repeatable `--criteria` flags, a JSON array, or `;` to supply multiple criteria.

4. **JSON array string (ensure proper shell quoting):**

   ```bash
   --criteria '["Display birth date", "Format as dd/MM/yyyy"]'
   ```

**Response `data` (`status: "saved"`):**

```json
{
  "status": "saved",
  "project_id": "demo-crm",
  "module": "students",
  "requirement_id": "REQ-STU-0001",
  "file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement.md",
  "analysis_plan_file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement-analysis-plan.md",
  "fingerprint": "a1b2c3d4e5f60718293a",
  "classification_confidence": 0.74
}
```

**Response `data` (Not Saved — Duplicate or Ambiguous):**

- `"status": "duplicate"` — Exact SHA-256 normalized fingerprint (`<!-- arr-fingerprint:... -->`) already exists in the module file.
- `"status": "possible_duplicate"` — Normalized request text matches existing text in the module file; no write is performed.
- `"status": "needs_clarification"` — Classification failed validation gate; no write is performed.

```json
{
  "status": "duplicate",
  "project_id": "demo-crm",
  "module": "students",
  "file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement.md",
  "fingerprint": "a1b2c3d4e5f60718293a",
  "message": "Exact request already saved."
}
```

---

### 6. `ctxscribe search`

Search previously saved requirements across all configured module Markdown files in the project. Matching is diacritic- and case-insensitive.

**Syntax:**

```bash
ctxscribe search --query QUERY [--project PROJECT_ID] [--limit LIMIT] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--query QUERY` | Yes | — | Search text to match against requirement lines. |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Registered project ID. |
| `--limit LIMIT` | No | `20` | Maximum number of matching lines returned (clamped to `1..100`). |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe search --query "birth-date" --limit 10 --json
```

**Response `data`:**

```json
{
  "results": [
    {
      "module": "students",
      "file": "E:\\Web\\demo-crm\\requirements\\students\\student-requirement.md",
      "line": 12,
      "text": "## REQ-STU-0001: Add birth-date column to student list"
    }
  ]
}
```

---

### 7. `ctxscribe scan`

Read-only summary of the workspace structure to help an agent infer business modules. Never reads file contents except manifest names; never reads or lists secret files.

**Syntax:**

```bash
ctxscribe scan [--project PROJECT_ID] [--max-depth N] [--max-entries N] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Project to scan (its registered root). |
| `--max-depth N` | No | `3` | Directory depth to report. |
| `--max-entries N` | No | `500` | Cap on reported paths to keep output small. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Behavior:**

- Respects `.gitignore` plus a built-in ignore list (`.git`, `node_modules`, `vendor`, `dist`, `build`, `.next`, `target`, `bin`, `obj`, `__pycache__`, `.venv`, `.idea`, `.vscode`, caches).
- Always skips `.env*`, `*.pem`, `*.key`, `id_rsa*`, `credentials*`, `secrets*`.
- Does not follow symlinks that leave the project root.
- Automatically infers candidate business modules from models and features, returning draft module definitions in `generated_modules` (without writing `.ctxscribe/new_modules.json`).

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe scan --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "root": ".",
  "manifests": [{"path": "package.json", "kind": "node"}],
  "top_dirs": [{"path": "src", "file_count": 214}],
  "candidate_dirs": [
    {"path": "src/features/orders", "role": "feature", "file_count": 31},
    {"path": "app/Http/Controllers", "role": "controllers", "file_count": 18}
  ],
  "model_files": ["app/Models/Order.php"],
  "route_files": ["routes/web.php"],
  "docs": ["README.md", "docs/overview.md"],
  "generated_modules": [
    {
      "id": "orders",
      "name": "Orders",
      "file": ".ctxscribe/requirements/orders/orders-requirement.md",
      "aliases": ["orders", "order", "purchase orders", "sales orders"]
    }
  ],
  "truncated": false
}
```

`role` is one of `feature`, `module`, `controllers`, `models`, `routes`, `pages`, `components`, `migrations`, `docs`, `other`.

---

### 8. `ctxscribe add-modules`

Append-only registration of new modules in the project's `.ctxscribe/modules.json`.

**Syntax:**

```bash
ctxscribe add-modules [[--modules-file] PATH] [--project PROJECT_ID] [--dry-run] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--modules-file PATH` | No | `.ctxscribe/new_modules.json` | JSON file with `{"modules": [{id, name, file, aliases}]}`. If omitted or given as `new_modules.json`, automatically looks inside `.ctxscribe/`. Use `-` for stdin. |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project when not resolvable from CWD. |
| `--dry-run` | No | `false` | Validate and report without writing to disk. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Validation per module:**

- `id`: matches `^[a-z0-9]+(-[a-z0-9]+)*$`, length ≤ 40.
- `name`: non-empty string.
- `file`: relative POSIX path ending in `.md`; no `..`, no absolute path, no drive letter; must resolve inside the project root (default: `.ctxscribe/requirements/<id>/<id>-requirement.md`).
- `aliases`: list of non-empty strings; lowercased, trimmed, de-duplicated by the CLI.
- No unknown keys.

**Merge rules:**

- If `id` already exists: skip (`skipped_existing`), never modify the existing entry.
- If any alias equals an alias or `id` of another module (existing or in the same batch): reject that module (`ALIAS_CONFLICT`) and continue with the rest.
- Existing modules are never changed, reordered, or removed. New modules are appended in input order.
- Writes atomically (temp file + rename). Creates `modules.json` with `schema_version: 1` if missing. Does not create requirement `.md` files; those are created on first `save`.
- If nothing is added, the file is left byte-for-byte unchanged.

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe add-modules --modules-file new_modules.json --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "dry_run": false,
  "added": ["orders", "calendar"],
  "skipped": [{"id": "reports", "reason": "skipped_existing"}],
  "rejected": [
    {"id": "billing", "code": "ALIAS_CONFLICT", "message": "alias 'invoice' already used by module 'orders'"}
  ],
  "total_modules": 7
}
```

`success` is `true` even when some modules are skipped or rejected, as long as the input was valid and the file was handled correctly. It is `false` only for whole-request errors.

---

### 9. `ctxscribe sync status`

Read-only inspection of the project's Git sharing state, uncommitted changes, duplicate requirement IDs across branches, and context block freshness.

**Syntax:**

```bash
ctxscribe sync status [--project PROJECT_ID] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe sync status --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "git_available": true,
  "files": [
    {"path": ".ctxscribe/modules.json", "exists": true, "git_state": "committed"},
    {"path": ".ctxscribe/requirements/students/student-requirement.md", "exists": true, "git_state": "modified"}
  ],
  "has_uncommitted": true,
  "has_ignored": false,
  "duplicate_ids": [],
  "context_block": {
    "exists": true,
    "stale": false,
    "target": "AGENTS.md"
  }
}
```

---

### 10. `ctxscribe sync context`

Inject or refresh the managed requirements index block into `AGENTS.md` (and optional secondary targets `CLAUDE.md`, `GEMINI.md`).

**Syntax:**

```bash
ctxscribe sync context [--project PROJECT_ID] [--targets TARGETS] [--inline] [--dry-run] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--targets TARGETS` | No | `AGENTS.md` | Comma-separated target context files (e.g. `AGENTS.md,CLAUDE.md,GEMINI.md`). |
| `--inline` | No | `false` | Inline full index into secondary targets instead of `@AGENTS.md` import. |
| `--dry-run` | No | `false` | Validate and report without writing to disk. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe sync context --targets AGENTS.md,CLAUDE.md --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "dry_run": false,
  "targets_updated": ["AGENTS.md"],
  "targets_created": [],
  "block_bytes": 482,
  "size_warning": null
}
```

---

### 11. `ctxscribe export`

Consolidate all module requirements into a single bundled Markdown file for non-Git stakeholders, Google Drive, or cloud AI services.

**Syntax:**

```bash
ctxscribe export [--project PROJECT_ID] [--bundle] [--output PATH] [--dry-run] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--bundle` | No | `true` | Export as a single consolidated Markdown file. |
| `--output PATH` | No | `.ctxscribe/export/requirements-bundle.md` | Target output path. |
| `--dry-run` | No | `false` | Report preview count without writing to disk. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe export --bundle --json
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "dry_run": false,
  "output_file": ".ctxscribe/export/requirements-bundle.md",
  "modules_exported": 5,
  "requirements_count": 12,
  "total_bytes": 15420
}
```

---

### 12. `ctxscribe plan`

Generate or update **two companion files** for a specific module or all modules in the project:

1. **`<module>-requirement.md`** — The requirement listing file. Created with an empty standard template if it does not exist yet, so the file is always ensured.
2. **`<module>-requirement-analysis-plan.md`** — The analysis and implementation plan file. Breaks requirements down into domain scope, architectural impact, technical phases, and an interactive verification checklist.

> **Note:** `ctxscribe save` automatically generates and updates both companion files upon saving requirements. Use `ctxscribe plan` when you want to explicitly generate, resynchronize, or refresh plans across one or all modules — even before any requirements have been recorded.

**Syntax:**

```bash
ctxscribe plan (--module MODULE | --all) [--project PROJECT_ID] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--module MODULE`, `-m` | Conditional | None | Target module ID to generate/update both files for. |
| `--all` | Conditional | `false` | Generate/update both files for all registered modules in the project. |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example (single module):**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe plan --module students --json
```

**Response `data` (single module):**

```json
{
  "status": "updated",
  "project_id": "demo-crm",
  "module": "students",
  "requirement_file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\students\\student-requirement.md",
  "relative_requirement_file": ".ctxscribe/requirements/students/student-requirement.md",
  "requirement_file_created": false,
  "file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\students\\student-requirement-analysis-plan.md",
  "relative_file": ".ctxscribe/requirements/students/student-requirement-analysis-plan.md",
  "requirements_count": 3
}
```

> **`requirement_file_created`** is `true` when the requirement listing file was absent and was automatically initialized with an empty template. It is `false` when the file already existed.

**Example (all modules):**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe plan --all --json
```

**Response `data` (`--all`):**

```json
{
  "project_id": "demo-crm",
  "plans": [
    {
      "status": "updated",
      "project_id": "demo-crm",
      "module": "students",
      "requirement_file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\students\\student-requirement.md",
      "relative_requirement_file": ".ctxscribe/requirements/students/student-requirement.md",
      "requirement_file_created": false,
      "file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\students\\student-requirement-analysis-plan.md",
      "relative_file": ".ctxscribe/requirements/students/student-requirement-analysis-plan.md",
      "requirements_count": 3
    },
    {
      "status": "created",
      "project_id": "demo-crm",
      "module": "teachers",
      "requirement_file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\teachers\\teacher-requirement.md",
      "relative_requirement_file": ".ctxscribe/requirements/teachers/teacher-requirement.md",
      "requirement_file_created": true,
      "file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\teachers\\teacher-requirement-analysis-plan.md",
      "relative_file": ".ctxscribe/requirements/teachers/teacher-requirement-analysis-plan.md",
      "requirements_count": 0
    }
  ]
}
```

---

### 13. `ctxscribe governance`

Scaffold and manage the Business Rule Governance (BRG 1.0) platform under `.ctxscribe/governance/`. This establishes an immutable Single Source of Truth for system invariants, policies, schemas, templates, and domain-specific rule directories (`rules/<module_id>/`) derived from `modules.json`.

#### `ctxscribe governance init`

Scaffolds the lean project governance structure (no README-only stub folders; the analysis cache lives in `.ctxscribe/analysis/`, created by `ctxscribe analysis save`):
- `business-rules/`:
  - `.schemas/`: `business-rule.schema.json`, `change-request.schema.json`, `impact-report.schema.json`
  - `.templates/`: `rule.template.yaml`, `rule.template.md`, `change.template.yaml`, `impact.template.yaml`
  - `changes/`: `proposals/`, `approved/`, `rejected/`
  - `changelog/`: `CHANGELOG.md`
  - `rules/core/`: Platform core rule `BR-CORE-001` (`rule.yaml` and `rule.md`)
  - `rules/<module_id>/`: created by you with the first real rule of a module (no placeholder rules are generated)
  - Core documents: `README.md`, `.GOVERNANCE.md`, `RULE-INDEX.md`, `.RULE-CHANGE-POLICY.md`, `.RULE-PRIORITY.md`
- Validation is `ctxscribe governance validate` (cross-platform); no PowerShell scripts are generated.
- `.ai/brg/`: AI compliance directives (`BRG-MASTER.md`, `AI-WORKFLOW.md`, `IMPACT-ANALYSIS.md`, `DEVELOPMENT-CHECKLIST.md`)

**Syntax:**

```bash
ctxscribe governance init [--project PROJECT_ID] [--dry-run] [--force] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--dry-run` | No | `false` | Preview planned files and `_base` pack changes without writing to disk. |
| `--force` | No | `false` | Force overwrite of existing or user-modified files (requires explicit user approval). |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe governance init --json
```

**Response `data`:**

```json
{
  "status": "initialized",
  "dry_run": false,
  "project_id": "demo-crm",
  "governance_dir": "E:\\Web\\demo-crm\\.ctxscribe\\governance",
  "business_rules_dir": "E:\\Web\\demo-crm\\.ctxscribe\\governance\\business-rules",
  "relative_governance_dir": ".ctxscribe/governance",
  "relative_business_rules_dir": ".ctxscribe/governance/business-rules",
  "modules": ["general", "students"],
  "created_files": [
    ".ctxscribe/governance/business-rules/.schemas/business-rule.schema.json",
    ".ctxscribe/governance/business-rules/rules/core/BR-CORE-001/rule.yaml",
    ".ctxscribe/governance/.ai/brg/BRG-MASTER.md"
  ],
  "rules_count": 1,
  "base": {
    "pack": "_base",
    "version": "0.1.0",
    "dir": ".",
    "dry_run": false,
    "created": [
      ".ctxscribe/governance/AGENTS.md",
      ".ctxscribe/governance/.ai/common/GUARDRAILS.md"
    ],
    "updated": [],
    "unchanged": [],
    "skipped_modified": []
  }
}
```

#### `ctxscribe governance pack list` & `ctxscribe governance pack add <pack_id>`

Manage optional modular governance packs (such as `investigation` -> `.ctxscribe/governance/.investigation/`).

```bash
ctxscribe governance pack list [--project PROJECT_ID] [--json]
ctxscribe governance pack add <pack_id> [--project PROJECT_ID] [--dry-run] [--force] [--json]
```

- Uses `.arr-lock.json` SHA-256 hashes to classify files into `created`, `updated`, `unchanged`, and `skipped_modified`.
- User-edited `seed` files are preserved unless `--force` is passed.
- Automatically expands module domains (`domains/<module_id>/`) for every registered module and builds `.manifest.json` from on-disk frontmatter.

#### `ctxscribe governance sync`

Regenerate `managed` files (`.manifest.json`, `governance.json`, `governance/README.md` pack block), scaffold domains for newly added modules in `modules.json`, and refresh the root `AGENTS.md` managed block:

```bash
ctxscribe governance sync [--pack PACK_ID] [--project PROJECT_ID] [--dry-run] [--json]
```

#### `ctxscribe governance add-rule`

Scaffold a new business rule from the BRG templates. Requires `ctxscribe governance init`. The id is `BR-<MODULE>-NNN` (next free number for that module; `--module core` gives `BR-CORE-NNN`, scope `PLATFORM`). Creates `business-rules/rules/<module>/<id>/rule.yaml` + `rule.md` with `TODO` placeholders and appends a row to `RULE-INDEX.md`. Never overwrites existing rules. New rules start as `DRAFT`; the agent fills the TODOs, then runs `ctxscribe governance validate`.

```bash
ctxscribe governance add-rule --module MODULE_ID --title "Imperative title" \
  [--description TEXT] [--constraint TEXT ...] [--priority CRITICAL|HIGH|MEDIUM|LOW] \
  [--category CORE|PROCESS|CONFIG|TECH] [--status DRAFT|ACTIVE|DEPRECATED|RETIRED] \
  [--protection STRICT|CONTROLLED|FLEXIBLE] [--project PROJECT_ID] [--dry-run] [--json]
```

**Response `data`:** `rule_id`, `module`, `status`, `files` (project-relative), `index_updated`, `next_steps`, `dry_run`.

#### `ctxscribe governance validate`

Cross-platform Python validation of installed packs (`errors` and `warnings`): verifies workflow domains, capabilities, output templates, module domain coverage, relative Markdown link targets, and line-count limits (`AGENTS.md` <= 60 lines, `.md` <= 300 lines):

```bash
ctxscribe governance validate [--pack PACK_ID] [--project PROJECT_ID] [--json]
```

#### `ctxscribe governance status`

Inspect active governance status, list configured module rule directories, report cataloged rules, and list installed packs + modified seed files.

**Syntax:**

```bash
ctxscribe governance status [--project PROJECT_ID] [--json]
```

**Response `data`:**

```json
{
  "project_id": "demo-crm",
  "initialized": true,
  "governance_dir": "E:\\Web\\demo-crm\\.ctxscribe\\governance",
  "business_rules_dir": "E:\\Web\\demo-crm\\.ctxscribe\\governance\\business-rules",
  "relative_governance_dir": ".ctxscribe/governance",
  "relative_business_rules_dir": ".ctxscribe/governance/business-rules",
  "modules": ["students", "teachers", "sales", "reports", "permissions", "notifications", "general"],
  "configured_module_rules_dirs": ["students", "teachers", "sales", "reports", "permissions", "notifications", "general"],
  "rules_count": 8,
  "rules": [
    {
      "id": "BR-CORE-001",
      "title": "Platform Core Access Control and Invariant Protection",
      "domain": "Platform",
      "category": "CORE",
      "priority": "CRITICAL",
      "status": "ACTIVE",
      "protection": "STRICT",
      "file": ".ctxscribe/governance/business-rules/rules/core/BR-CORE-001/rule.yaml"
    }
  ],
  "packs": [
    {"id": "_base", "version": "0.1.0", "dir": "."},
    {"id": "investigation", "version": "0.1.0", "dir": ".investigation"}
  ],
  "modified_files": [],
  "skipped_modified_count": 0
}
```

---

### 14. `ctxscribe index`

Generate or refresh the requirements Master Index (`_index.md`) and Routing Rules dictionary (`_routing-rules.md`) inside `.ctxscribe/requirements/`.

> **Note:** These two companion files are generated only after the `.ctxscribe/requirements` folder is created. Once created, `ctxscribe save` and `ctxscribe plan` automatically keep them synchronized. Use `ctxscribe index` to explicitly refresh or inspect them.

**Syntax:**

```bash
ctxscribe index [--project PROJECT_ID] [--json]
```

**Options:**

| Option | Required | Default | Description |
| --- | --- | --- | --- |
| `--project PROJECT_ID` | No | Auto-detected from CWD | Target project ID. |
| `--json` | No | Enabled | Emit JSON envelope. |

**Example:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe index --json
```

**Response `data`:**

```json
{
  "status": "generated",
  "project_id": "demo-crm",
  "index_file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\_index.md",
  "relative_index_file": ".ctxscribe/requirements/_index.md",
  "routing_file": "E:\\Web\\demo-crm\\.ctxscribe\\requirements\\_routing-rules.md",
  "relative_routing_file": ".ctxscribe/requirements/_routing-rules.md",
  "total_requirements": 3
}
```

---

### 15. `ctxscribe token` (alias `ctxscribe uto`)

Local-first Universal Token Optimizer (UTO) subcommands for token estimation, safe log compression, lexical workspace search, local JSONL memory retrieval, SQLite savings statistics, token inventory, protection audit, and environment diagnostics.

**Subcommands:**

1. **`ctxscribe token estimate [file] [--file PATH] [--text TEXT] [--json]`**
   Estimate tokens using the `ceil(characters / 4)` heuristic (pass `-` to read stdin). Refuses likely secret files and files > 2 MB.
2. **`ctxscribe token optimize [file] [--file PATH] [--text TEXT] [--project LABEL] [--json]`**
   Collapse repetitive non-critical/progress lines while preserving all errors, warnings, SQL exceptions, stack traces, and test assertions (fail-safe returns original if validation fails). Records savings to `uto_stats.sqlite3`.
3. **`ctxscribe token search --query QUERY [--workspace PATH] [--project ID] [--max-results N] [--max-chars N] [--glob PATTERN] [--json]`**
   Read-only lexical search returning top `1..30` snippets (`±3` lines). Skips build/VCS folders, symlinks, likely secrets, binaries, and files > 1 MB. Respects `UTO_WORKSPACES` allow-list.
4. **`ctxscribe token memory [--project LABEL] [--scope project|session|all] [--query FILTER] [--limit N] [--json]`**
   Read-only retrieval from `%LOCALAPPDATA%\UTO\data\memory` JSONL files (overridable via `UTO_DATA_DIR`).
5. **`ctxscribe token stats [--days N] [--project LABEL] [--json]`**
   Aggregate local SQLite token call and savings estimates for the last `1..3650` days.
6. **`ctxscribe token inventory [--workspace PATH] [--project ID] [--top N] [--glob PATTERN] [--json]`**
   Rank the largest token consumers in a workspace, tagging protected files and budget status (`ok` / `warning >= 4000` / `critical >= 12000`).
7. **`ctxscribe token audit [--workspace PATH] [--project ID] [--json]`**
   Audit protected files (`agent-instructions`, `localization`, `business-rules`, `requirements`), secret filenames (paths only, contents never read), and oversized files.
8. **`ctxscribe token doctor [--workspace PATH] [--json]`**
   Report Python/SQLite versions, MCP SDK availability, UTO storage paths, workspace allow-list checks, and optional companion tools (`rtk`, `repomix`, `git`, `node`, `uv`).

**Examples:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token estimate README.md --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token optimize --text "INFO ok\nINFO ok\nERROR build failed" --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token search --query "StudentService" --workspace . --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token inventory --top 30 --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token audit --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token stats --days 30 --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe token doctor --json
```

**Response `data` (`ctxscribe token doctor`):**

```json
{
  "status": "ok",
  "python_version": "3.13.6",
  "sqlite_version": "3.49.1",
  "mcp_sdk_installed": true,
  "data_home": "C:\\Users\\OS\\AppData\\Local\\UTO\\data",
  "memory_directory": "C:\\Users\\OS\\AppData\\Local\\UTO\\data\\memory",
  "stats_database": "C:\\Users\\OS\\AppData\\Local\\UTO\\data\\uto_stats.sqlite3",
  "uto_workspaces_env": null,
  "workspace_check": null,
  "companions": {
    "rtk": {"installed": false, "path": null},
    "repomix": {"installed": false, "path": null},
    "git": {"installed": true, "path": "git"},
    "node": {"installed": true, "path": "node"},
    "uv": {"installed": true, "path": "uv"}
  }
}
```

---

### 16. `ctxscribe adapter`

Universal Agent Adapter (UTO v1.2 / v1.3) for detecting **Antigravity**, **Claude Code**, and **Codex**, generating separate per-IDE MCP configuration fragments, simulating or safely applying MCP registrations without overwriting existing servers, and rolling back only UTO-managed entries.

**Subcommands:**

1. **`ctxscribe adapter detect [--json]`**
   Detect Antigravity, Claude Code, and Codex executables and configuration paths.
2. **`ctxscribe adapter generate [--output DIR] [--workspace DIR] [--uvx] [--server-name NAME] [--json]`**
   Generate `antigravity.mcp_config.json`, `claude.project.mcp.json`, and validated `codex.config.toml` (defaults to `%LOCALAPPDATA%\UTO\generated-configs\` on Windows or `$XDG_DATA_HOME/UTO/generated-configs/` on macOS/Linux, overridable via `UTO_GENERATED_DIR`). Preserves existing artifacts and never edits IDE files.
3. **`ctxscribe adapter apply (--confirm | --dry-run) [--agent antigravity|claude-code|codex ...] [--workspace DIR] [--uvx] [--server-name NAME] [--json]`**
   Simulate (`--dry-run`) or safely register (`--confirm`) the MCP server without overwriting existing servers or removing other entries:
   - Requires explicit `--confirm` (unless `--dry-run` is specified).
   - **Antigravity**: atomically merges `~/.gemini/config/mcp_config.json` after creating a `.uto-backup` backup (skips if `server_name` already exists; fails closed on malformed JSON).
   - **Claude Code**: writes `<workspace>/.mcp.json` when `--workspace` is passed, or checks `claude mcp get` (fails closed on unknown state) before calling `claude mcp add --transport stdio --scope user` (never hand-edits `~/.claude.json`).
   - **Codex**: checks `codex mcp get` (fails closed on unknown state) before calling `codex mcp add`.
   - Records every applied change into `adapter-history.jsonl` for safe rollback.
4. **`ctxscribe adapter rollback (--confirm | --dry-run) [--agent antigravity|claude-code|codex ...] [--workspace DIR] [--server-name NAME] [--json]`**
   Safely roll back **only** UTO-managed registrations recorded in `adapter-history.jsonl`:
   - Leaves unmanaged/user-created configurations untouched (`skipped-unmanaged`).
   - Restores `.uto-backup` verbatim if unchanged since apply, removes a newly created file if unchanged, or removes only the `server_name` JSON key while preserving any newer user MCP servers added after UTO applied.
   - Delegates CLI-managed removals to `claude mcp remove` / `codex mcp remove` after checking `mcp get`.
5. **`ctxscribe adapter status [--uvx] [--json]`**
   Report detected agents, resolved MCP command/args, generated configs path, audit journal path (`history_log`), and `UTO_WORKSPACES`.

**Examples:**

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter detect --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter generate --uvx --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter apply --agent claude-code --workspace . --uvx --dry-run --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter apply --agent claude-code --workspace . --uvx --confirm --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter rollback --agent claude-code --workspace . --confirm --json
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe adapter status --json
```

---

### 17. `ctxscribe analysis`

Analysis cache: keep **one canonical, freshness-checked analysis per subject** (instead of one `report.md` per agent chat). Files live in `.ctxscribe/analysis/<module>/<subject>.md` (+ `<subject>.sources.json`, + generated `_index.md`). See [analysis-cache.md](analysis-cache.md) for the workflow.

```bash
ctxscribe analysis find  --query "<question or keywords>" [--module M] [--limit N] [--project ID] [--json]
ctxscribe analysis check --subject SLUG [--module M] [--online] [--project ID] [--json]
ctxscribe analysis save  --subject SLUG --module M [--title T] [--alias A ...] [--source FILE|URL ...]
                   [--drop-source X ...] [--body TEXT | --body-file PATH|-] [--agent NAME]
                   [--base-version N] [--ttl-days N] [--fetch-urls] [--project ID] [--json]
ctxscribe analysis list  [--module M] [--check] [--project ID] [--json]
ctxscribe analysis index [--project ID] [--json]
```

- **`find`** returns `decision` (`use_cached` | `update_incremental` | `analyze_new`), `next_step`, and `hits[]` (`subject`, `module`, `score`, `status`, `file`, `version`, `tldr`, and `stale_sources`/`delta` when stale). Matching is lexical (diacritic-insensitive) over subject, title, aliases and module; the agent still confirms it is the same subject. A `use_cached` hit records an estimated token saving in the UTO stats (`ctxscribe token stats`).
- **`check`** returns `status` (`fresh` | `stale` | `missing`), per-source `sources[]`, `stale_sources[]`, `delta[]` (`git diff` command and `+added/-removed` per changed code file) and a `hint`.
- **`save`** creates or updates the subject (`status`: `saved` | `updated` | `unchanged` | `needs_clarification` for an unknown module). `--source` is merged with existing sources and **all local sources are re-hashed** (re-baselined). At least one source is required. Omit the body on an existing subject to only re-baseline. The body must contain a `## TL;DR` section of at most 40 lines. Writes are atomic and serialized with a lock; `--base-version` guards against concurrent edits (`VERSION_CONFLICT`).
- **Source kinds** (detected automatically): `code` (text files; Git blob id when the project is a Git work tree, otherwise sha256), `doc` (`.docx .pdf .xlsx .pptx ...`; sha256 of the bytes), `url` (`http(s)` links; TTL, default 30 days; `check --online` / `save --fetch-urls` compare ETag, then body hash, then Last-Modified).
- **Safety:** paths must stay inside the project root; secret files (`.env*`, keys) and URLs with credentials or secret query parameters are refused; online access is opt-in, public hosts only, redirects are not followed; the CLI never commits, pushes or deletes.

---

### 18. `ctxscribe upgrade`

Run the full project upgrade pipeline in a single command (`npx skills add phuongsky/ctxaiscribe --skill ctxscribe-require ctxscribe-investigation -y`, `uv tool install --force ...`, `ctxscribe governance sync`, and `ctxscribe sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md`):

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe upgrade [--global-skills|-g] [--targets AGENTS.md,CLAUDE.md,GEMINI.md] [--source SPEC_OR_PATH] [--inline] [--skip-skills] [--skip-cli] [--skip-governance] [--skip-context] [--dry-run] [--project ID] [--json]
```

- Auto-registers CWD if not yet in `projects.json` (unless `--dry-run`).
- When `--source` is an existing local directory, automatically adds `--editable` before `--force` install.
- Uses the newly installed `ctxscribe` binary for `governance sync` and `sync context` when Step 2 upgrades the CLI.

---

### 19. `ctxscribe idea`

Idea incubator: drafts kept in `.ctxscribe/ideas/<module>/IDEA-<MODULE>-NNN-<slug>.md`, **outside `requirements/`**. Nothing in `ideas/` is implemented automatically. An idea may be long (solutions, wireframes, code sketches) and grows over time; only `promote` writes a short requirement. The module does **not** have to exist yet.

```bash
ctxscribe idea add     --module M --title "T" [--text TEXT | --file PATH|-] [--status S] [--project ID] [--json]
ctxscribe idea list    [--module M] [--status S] [--query TEXT] [--project ID] [--json]
ctxscribe idea show    IDEA_ID [--full] [--project ID] [--json]
ctxscribe idea update  IDEA_ID [--status S] [--title T] [--note TEXT] [--project ID] [--json]
ctxscribe idea append  IDEA_ID [--section NAME] [--text TEXT | --file PATH|-] [--project ID] [--json]
ctxscribe idea promote IDEA_ID [--title T] [--type TYPE] [--criteria C ...] [--project ID] [--json]
```

- **Statuses:** `new`, `exploring`, `ready`, `promoted`, `parked`, `dropped`.
- **`add`:** `--module` is a lowercase slug. `--file`/`--text` becomes the `## Idea` section; a file that already has `## ` sections is kept as the whole draft. Response: `idea_id`, `module_registered`, `file`, `next_steps`.
- **`append`:** adds text at the end of `## <section>` (default `Solution`), creating the section before `## Log` when missing. Use it to add hundreds of lines without rewriting the file.
- **`show`:** metadata + section outline (cheap); `--full` returns the content.
- **`promote`:** requires a registered module (else add it with `add-modules`). Calls the normal `save` flow with a short description taken from `## Idea` plus a `Source idea:` pointer, then sets the idea `promoted` and records `promoted_to`. `duplicate` / `needs_clarification` results leave the idea unchanged.
- `ideas/_index.md` is regenerated after every change.


