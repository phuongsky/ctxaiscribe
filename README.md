# ctxaiscribe

**Context layer for AI coding agents** — CLI: `ctxscribe`

> Capture software requirements, business rules, and code-flow analyses **once**, so every AI coding agent (Claude Code, Codex, Antigravity, Cursor, Gemini CLI) reuses them instead of re-reading the whole codebase — **fewer tokens, zero duplicate report files**.

IDE-agnostic · Local-first (no external LLM calls, no telemetry) · Git-first · JSON CLI + Agent Skills + optional MCP

[Quick Start](#quick-start) · [Core Commands](#core-commands) · [How It Works](#how-it-works) · [Security](#security) · [Documentation](#documentation) · [Contributing](#contributing)

---

## Quick Start

Requirements: Python 3.11+ or [`uv`](https://docs.astral.sh/uv/getting-started/installation/), Git. Works on Windows, macOS, and Linux.

```bash
# 1. Install the Skills for this project (add -g to install globally)
npx skills add phuongsky/ctxaiscribe --skill ctxscribe-require ctxscribe-idea ctxscribe-rule ctxscribe-investigation ctxscribe-token -y

# 2. Verify ctxscribe without cloning
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe --help

# 3. Register the project (auto-scans codebase and suggests business modules)
ctxscribe register . --json

# 4. Capture a requirement
ctxscribe save --module students --title "Add birth-date column" --type ui \
  --criteria "Column visible" --json

# 5. Upgrade an existing project later in one command (skills + CLI + governance + context)
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe upgrade
```

> Prefix commands with `uvx --from git+https://github.com/phuongsky/ctxaiscribe` if `ctxscribe` is not installed globally (the distribution is named `ctxaiscribe`, the command is `ctxscribe`; `arr` still works as a deprecated alias).  
> Every CLI command prints one JSON envelope: `{"success": true, "data": {...}, "error": null}` (or `exit 1` with `error.code` and `error.message`).

## Core Commands

| Group | Commands | Purpose |
| --- | --- | --- |
| Project | `register`, `list-projects`, `list-modules`, `scan`, `add-modules` | Register workspace, discover and maintain `modules.json` |
| Requirements | `classify`, `save`, `search`, `plan`, `index`, `export` | Classify, save (with duplicate guard), search, plan, bundle |
| Context Sync | `sync status`, `sync context` | Inspect Git state; discover or create `.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md` |
| Governance | `governance init`, `pack list/add`, `sync`, `validate`, `status` | Scaffold Business Rule Governance and packs (e.g. `investigation`) |
| Analysis Cache | `analysis find`, `check`, `save`, `list`, `index` | Keep **one canonical doc per subject** checked via Git blobs, file hashes, and URL TTL |
| Token (UTO) | `token estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor` | Estimate tokens, trim noisy logs, redacted workspace search, local stats |
| Adapter | `adapter detect`, `generate`, `apply`, `rollback`, `status` | Configure IDE MCP servers safely (`--dry-run` preview, `--confirm` to write) |
| Upgrade | `upgrade`, `migrate` | One-command update: refresh skills, upgrade CLI, sync Governance & `.agent/.claude/.gemini` context |

**Upgrading from 2.2 or earlier:** project data moved from `.requirement-router/` to `.ctxscribe/`. Run `ctxscribe migrate` once per project (or `ctxscribe upgrade`, which does it for you); until then commands stop with `MIGRATION_REQUIRED` so nothing is written to the wrong place. `import requirement_router` still works but is deprecated.

Full flags and JSON schemas: [docs/cli-reference.md](docs/cli-reference.md) or `ctxscribe <command> --help`.

## How It Works

```text
Chat ─► AI Agent (semantic intent) ─► Skill / AGENTS.md ─► ctxscribe (JSON CLI or MCP)
                                                             │
                    ┌────────────────────────────────────────┴──────────────────┐
                    ▼ Share via Git (committed)                                 ▼ Local-only (git-ignored)
      .ctxscribe/modules.json                              .ctxscribe/new_modules.json, *.arr-tmp, *.lock
      .ctxscribe/requirements/<module>/                    ~/.local/share/UTO (or %LOCALAPPDATA%\UTO on Windows)
      .ctxscribe/governance/ + .ctxscribe/analysis/ (cache)
```

- **Agent handles semantics; `ctxscribe` enforces structure:** validates modules, prevents collisions/duplicates, and writes files atomically with inter-process file locks.
- **Reuse analyses first:** before reading source code to explain a flow or screen, agents call `ctxscribe analysis find`; fresh hits return the `## TL;DR` without re-reading files or spawning stray `report.md` files.
- **Zero-copy references:** code sources track Git blob IDs (`git diff` delta on changes), repo documents (`.docx`, `.pdf`, ...) track SHA-256 hashes in place, and web links track TTL (offline by default).
- **Short investigation trigger:** prompt `ctxscribe-investigation/ <question>` (or `/ctxscribe-investigation <question>`) to run read-only root-cause checks and auto-save into `.ctxscribe/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`.

Workflow, discovery, and format details: [docs/concepts.md](docs/concepts.md).

## Example: Avoid Re-Analyzing Code

```bash
ctxscribe analysis find  --query "menu X display flow" --json        # fresh hit? -> use_cached
ctxscribe analysis check --subject menu-x-display-flow --json        # stale? -> update_incremental
ctxscribe analysis save  --module general --subject menu-x-display-flow --source src/... --body-file note.md --json
```

## Security

- **Local & offline by default:** no external LLM calls and no network access unless `--online` or `--fetch-urls` is explicitly passed to `ctxscribe analysis`.
- **Path & workspace boundaries:** rejects path traversal (`UNSAFE_PATH`); `ctxscribe token search` defaults to CWD + registered projects (use `UTO_WORKSPACES` to expand) and redacts likely secrets in snippets.
- **Safe IDE adapter mutations:** requires `--confirm`, creates `.uto-backup` backups, supports targeted `rollback`, and keeps an audit journal.
- Vulnerability reporting: see [SECURITY.md](SECURITY.md).

## Documentation

| Topic | File |
| --- | --- |
| Concepts, agent workflow & format | [docs/concepts.md](docs/concepts.md) |
| CLI reference | [docs/cli-reference.md](docs/cli-reference.md) |
| Governance packs & investigations | [docs/governance.md](docs/governance.md) |
| Analysis cache | [docs/analysis-cache.md](docs/analysis-cache.md) |
| Token optimizer (UTO) & storage paths | [docs/token-optimizer.md](docs/token-optimizer.md) |
| Step-by-step usage guide | [docs/usage.md](docs/usage.md) |
| IDE & MCP client adapters | [adapters/README.md](adapters/README.md) |
| Agent skill & full schemas | [skills/ctxscribe-require/SKILL.md](skills/ctxscribe-require/SKILL.md) |
| Changelog | [CHANGELOG.md](CHANGELOG.md) |

## Contributing

```bash
pip install -e ".[dev]"
pytest -q && ruff check . && mypy src
```

See [CONTRIBUTING.md](CONTRIBUTING.md). License: Apache-2.0.
