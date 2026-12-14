# CLI reference

All `ctxscribe` subcommands emit a single JSON envelope on `stdout` (`--json` is accepted before
or after subcommands and JSON output is always enabled):

- Success (`exit 0`): `{"success": true, "data": {...}, "error": null}`
- Failure (`exit 1`): `{"success": false, "data": null, "error": {"code": "...", "message": "..."}}`

Prefix commands below with `uvx --from git+https://github.com/phuongsky/ctxaiscribe `
when running without a local install.

| Command | Alias | Purpose | Example |
| --- | --- | --- | --- |
| `register` | — | Register a local project and initialize `.ctxscribe/modules.json` if missing | `ctxscribe register . --json` |
| `list-projects` | `list` | List all registered projects and directory availability | `ctxscribe list-projects --json` |
| `list-modules` | `modules` | List modules, target files, and aliases (auto-resolves project from CWD unless `--project` is passed) | `ctxscribe list-modules --json` |
| `scan` | — | Read-only scan of workspace structure to help infer business modules | `ctxscribe scan --json` |
| `add-modules` | — | Append-only batch registration of new modules into `modules.json` | `ctxscribe add-modules --modules-file new_modules.json --json` |
| `classify` | — | Validate semantic `--module` and `--type` against registered modules and local rules | `ctxscribe classify --request "Add birth-date column" --module students --type ui --json` |
| `save` | — | Validate classification, check duplicates, and atomically append Markdown requirement | `ctxscribe save --module students --title "Add birth-date column" --type ui --criteria "Column visible" --json` |
| `search` | — | Diacritic- and case-insensitive search across saved project requirement files | `ctxscribe search --query "birth-date" --limit 20 --json` |
| `sync status` | — | Inspect Git sharing state, uncommitted files, and duplicate requirement IDs | `ctxscribe sync status --json` |
| `sync context` | — | Find & update context files across codebase or create in `.agent/` / `.claude/` / `.gemini/` | `ctxscribe sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md --json` |
| `export` | — | Consolidate all module requirements into a single Markdown bundle for cloud/docs | `ctxscribe export --bundle --json` |
| `governance` | — | Manage Business Rule Governance & modular Governance Packs (`init`, `pack list/add`, `sync`, `validate`, `status`; `--all-modules` scaffolds every registered module instead of only active ones) | `ctxscribe governance pack add investigation --json` |
| `analysis` | — | Analysis cache: `find` an existing analysis before analyzing, `check` freshness (Git/doc hashes, link TTL), `save` ONE canonical file per subject | `ctxscribe analysis find --query "menu X display flow" --json` |
| `plan` | — | Generate or refresh the per-module analysis & implementation plan | `ctxscribe plan --module students --json` (or `--all`) |
| `index` | — | Regenerate `_index.md` and `_routing-rules.md` | `ctxscribe index --json` |
| `token` | `uto` | Universal Token Optimizer (`estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor`) | `ctxscribe token doctor --json` |
| `adapter` | — | Universal Agent Adapter (`detect`, `generate`, `apply --dry-run/--confirm`, `rollback`, `status`) | `ctxscribe adapter detect --json` |
| `upgrade` | — | Refresh skills, upgrade CLI binary, sync governance & `.agent/.claude/.gemini` context | `ctxscribe upgrade --json` |
| `migrate` | — | Bring a pre-2.3 project to the current layout: `.requirement-router/` → `.ctxscribe/`, `governance/.doc/modules` → `analysis/`, then refresh generated files (`--dry-run`, `--project`, `--path`) | `ctxscribe migrate --dry-run --json` |

## Command options

- **`ctxscribe register [path] [--path PATH] [--id ID] [--name NAME] [--no-scan] [--json]`**
  Registers `path` (default `.`) in `projects.json`, creates `.ctxscribe/modules.json` if absent, and automatically scans codebase and registers discovered modules.
- **`ctxscribe list-projects [--json]`**
  Lists all registered projects (`id`, `name`, `root`, `enabled`, `exists`) and registry path.
- **`ctxscribe list-modules [--project PROJECT_ID] [--json]`**
  Lists configured modules for the current workspace project or `--project`.
- **`ctxscribe scan [--project PROJECT_ID] [--max-depth N] [--max-entries N] [--json]`**
  Scans workspace structure (manifests, candidate folders, routes, models, docs) respecting `.gitignore` and skipping secrets.
- **`ctxscribe add-modules [PATH] [--modules-file PATH] [--project PROJECT_ID] [--dry-run] [--json]`**
  Validates and appends new modules to `.ctxscribe/modules.json`. Rejects alias collisions and skips existing IDs without modifying registered modules.
- **`ctxscribe classify --request TEXT [--project PROJECT_ID] [--module MODULE] [--type TYPE] [--json]`**
  Validates `--module` against the project's module registry and keyword evidence (`--text` is an alias for `--request`). Returns `status: "classified"` or `status: "needs_clarification"`.
- **`ctxscribe save --module MODULE --title TITLE [--request TEXT] [--description DESC] [--type TYPE] [--criteria CRITERIA ...] [--related RELATED ...] [--project PROJECT_ID] [--json]`**
  Repeatable `--criteria` and `--related` flags are recommended across PowerShell, CMD, and POSIX shells (JSON arrays and semicolon-separated strings are also supported). Returns `status: "saved"`, `"duplicate"`, `"possible_duplicate"`, or `"needs_clarification"`.
- **`ctxscribe idea add|list|show|update|append|promote ...`**
  Idea incubator under `.ctxscribe/ideas/` (outside `requirements/`; the module may not exist yet). `promote` writes a short requirement and links back. See `docs/usage.md` section D2.
- **`ctxscribe search --query QUERY [--project PROJECT_ID] [--limit LIMIT] [--json]`**
  Searches all configured module Markdown files (clamped `--limit` `1..100`, default `20`).
- **`ctxscribe sync status [--project PROJECT_ID] [--json]`**
  Reports Git tracking status of requirements files, duplicate sequence IDs between branches, and agent context block freshness.
- **`ctxscribe sync context [--project PROJECT_ID] [--targets TARGETS] [--inline] [--dry-run] [--json]`**
  Scans the project codebase to update matching `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, etc. in place, or creates missing targets inside hidden folders (`.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md`, `.<name>/<FILE>.md`) with a relative `@...` import (`@../.agent/AGENTS.md` or `@../AGENTS.md`) bounded by `<!-- arr:begin v1 --> ... <!-- arr:end -->`.
- **`ctxscribe export [--project PROJECT_ID] [--bundle] [--output PATH] [--dry-run] [--json]`**
  Consolidates all module requirements into `.ctxscribe/export/requirements-bundle.md` (or custom `--output`).
- **`ctxscribe analysis (find|check|save|list|index) [options] [--json]`**
  `find --query Q [--module M] [--limit N]` looks up a saved analysis; `check --subject S [--module M] [--online]` reports freshness; `save` writes the one canonical file per subject. See [analysis-cache.md](analysis-cache.md).
- **`ctxscribe governance (init|pack list|pack add|sync|validate|status) [options] [--json]`**
  Scaffolds BRG + `_base` pack (`init --dry-run`), installs optional packs (`pack add investigation`), regenerates domain profiles/manifests (`sync`), and runs cross-platform Python validation (`validate`). With the `ctxscribe-investigation` skill installed (or after `ctxscribe sync context`), you can prompt concisely with `ctxscribe-investigation/ <question>` or `/ctxscribe-investigation <question>` and reports auto-save to `.ctxscribe/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`. See [governance.md](governance.md).
- **`ctxscribe token <subcommand> [options] [--json]`** (alias **`ctxscribe uto`**)
  Runs Universal Token Optimizer subcommands: `estimate`, `optimize`, `search`, `memory`, `stats`, `inventory`, `audit`, `doctor`. See [token-optimizer.md](token-optimizer.md).
- **`ctxscribe adapter (detect|generate|apply|rollback|status) [options] [--json]`**
  Detects Antigravity, Claude Code, and Codex, generates separate MCP config fragments, simulates (`--dry-run`) or safely merges configs (`--confirm`, checking `<cli> mcp get` before `mcp add`), and rolls back only UTO-managed changes (`rollback --confirm`).
- **`ctxscribe upgrade [--targets TARGETS] [-g|--global-skills] [--source SPEC] [--inline] [--skip-skills] [--skip-cli] [--skip-governance] [--skip-context] [--dry-run] [--project ID] [--json]`**
  Runs `npx skills add ...`, `uv tool install --force ...` (automatically adding `--editable` for local directories), `ctxscribe governance sync`, and `ctxscribe sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md` in a single command (auto-registering the workspace if unregistered).

For complete payload schemas and error codes (`PROJECT_UNRESOLVED`, `PROJECT_NOT_FOUND`,
`INVALID_ARGUMENT`, `UNSAFE_PATH`, `INVALID_CONFIGURATION`, `GOVERNANCE_PACK_NOT_FOUND`,
`VERSION_CONFLICT`, `ROUTER_ERROR`), see
[skills/ctxscribe-require/references/cli-reference.md](../skills/ctxscribe-require/references/cli-reference.md).
