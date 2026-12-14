# Universal Token Optimizer (UTO) Reference

Local-first, Windows-native token optimization engine integrated directly into `ctxscribe` CLI (`ctxscribe token` / `ctxscribe uto`) and `ctxscribe-mcp` / `uto-mcp`.

- **Zero external LLM / proxy / gateway calls**: all operations run locally with Python standard library.
- **Fail-safe protection**: never truncates or alters protected Business Rules, `.resx` files, `AGENTS.md`, or requirements; never strips errors, SQL exceptions, stack traces, or test assertions.

---

## 1. Five MCP Tools (v1.1)

Exposed on `ctxscribe-mcp` and `uto-mcp` (`python -m ctxscribe.server`):

| Tool | Inputs | Behavior |
| --- | --- | --- |
| `uto_estimate_tokens` | `text` OR `file_path` | Approximate count using `ceil(characters / 4)` heuristic (not provider tokenization). |
| `uto_optimize_output` | `output`, optional `project` | Collapses repetitive non-critical/progress lines; preserves all critical error/warning/SQL/stack lines; returns original if preservation check fails. |
| `uto_search_context` | `workspace`, `query`, `max_results`, `max_chars`, `include_globs` | Read-only lexical search with `±3` line snippets; skips build/cache dirs, secrets, symlinks, and binaries. |
| `uto_get_memory` | `project`, `scope` (`project`/`session`/`all`), `query`, `limit` | Read-only lookup from `%LOCALAPPDATA%\UTO\data\memory` JSONL files. |
| `uto_get_stats` | `days` (default `30`), optional `project` | Queries local SQLite usage and estimated token savings (`uto_stats.sqlite3`). |

---

## 2. CLI Subcommands (`ctxscribe token` / `ctxscribe uto`)

All commands emit the standard `ctxscribe` JSON envelope:

- `ctxscribe token estimate (--text TEXT | --file PATH | FILE) [--json]`
- `ctxscribe token optimize (--text TEXT | --file PATH | FILE) [--project LABEL] [--json]`
- `ctxscribe token search --query QUERY [--workspace PATH] [--project ID] [--max-results N] [--max-chars N] [--glob PATTERN ...] [--json]`
- `ctxscribe token memory [--project LABEL] [--scope project|session|all] [--query FILTER] [--limit N] [--json]`
- `ctxscribe token stats [--days N] [--project LABEL] [--json]`
- `ctxscribe token inventory [--workspace PATH] [--project ID] [--top N] [--glob PATTERN ...] [--json]`
- `ctxscribe token audit [--workspace PATH] [--project ID] [--json]`
- `ctxscribe token doctor [--workspace PATH] [--json]`

---

## 3. Environment Variables & Local Storage

- **`UTO_WORKSPACES`**: Optional `os.pathsep`-separated (`;` on Windows, `:` on POSIX) workspace root allow-list enforced by `search`, `inventory`, `audit`, and file-based `estimate`/`optimize`. When unset, only the current directory tree and registered projects are allowed. `search` also masks likely secrets in snippets (`redacted` count in each result).
- **`UTO_DATA_DIR`**: Optional override for UTO local storage directory. Defaults to `%LOCALAPPDATA%\UTO\data` on Windows (`$XDG_DATA_HOME/UTO/data`, default `~/.local/share/UTO/data`, on macOS/Linux).
- **Memory JSONL (`<data_home>/memory/<project>.jsonl`)**: User-curated, read-only lookup (`title`, `content`, `tags`, `updated_at`, `source`). Never store credentials, API keys, passwords, or connection strings.
- **Stats SQLite (`<data_home>/uto_stats.sqlite3`)**: Local `events` table tracking call counts and heuristic `chars/4` savings.

---

## 4. Protected Files & Safety Guarantees

1. **Protected Categories (`audit` & `inventory`)**:
   - `agent-instructions`: `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`
   - `localization`: `*.resx`
   - `business-rules`: `**/business-rules/**`, `rule.yaml`, `rule.md`, `.GOVERNANCE.md`, `RULE-INDEX.md`, `.RULE-CHANGE-POLICY.md`, `.RULE-PRIORITY.md`, `*rulebook*`
   - `requirements`: `*-requirement.md`, `*-requirement-analysis-plan.md`, `_index.md`, `_routing-rules.md`, `.ctxscribe/modules.json`
2. **Secret Exclusion**: `.env*`, `secrets.json`, `credentials.json`, `id_rsa`, `id_ed25519`, `*.pem`, `*.key`, `*.pfx`, `*.p12` are skipped from search/estimate/inventory and only reported by path in `audit`.
3. **Critical Evidence Preservation**: `optimize` retains errors, warnings, `FAIL`, Python `Traceback`, C# `at ...(...)` / `--- End of stack trace`, SQL exceptions (`SqlException`, `ORA-*`, `Msg ..., Level ...`, `deadlock`), and `Expected:`/`Actual:` assertions. If validation fails, it returns the unmodified input.

---

## 5. Optional Open-Source Companions

`ctxscribe token doctor` also detects complementary local CLI tools if installed on `PATH`:
- **`rtk`** (`rtk-ai/rtk`): Windows-native Rust CLI wrapper for compressing noisy git/test/build terminal output.
- **`repomix`** (`yamadashy/repomix`): Scope-filtered repository bundler with token estimation.
- **`TokenEconomizer`** (`microsoft/TokenEconomizer`): Micro-skills & loop-guard research companion.

---

## 6. Universal Agent Adapter (UTO v1.2 / v1.3)

Automatically detects **Antigravity**, **Claude Code**, and **Codex**, generates isolated MCP config artifacts, simulates or merges configs without overwriting existing servers, and rolls back only UTO-managed entries (`ctxscribe adapter` / `uto-adapter` / `scripts/uto-adapter.ps1`):

| Action | Behavior | Safety Rules |
| --- | --- | --- |
| `detect` | Inspects PATH executables (`agy`, `antigravity`, `claude`, `codex`) and Windows/POSIX config directories | Read-only heuristic detection |
| `generate` | Writes `antigravity.mcp_config.json`, `claude.project.mcp.json`, `codex.config.toml` under `%LOCALAPPDATA%\UTO\generated-configs\` on Windows or `$XDG_DATA_HOME/UTO/generated-configs/` on macOS/Linux (`UTO_GENERATED_DIR` override) | Never modifies IDE files; preserves existing generated artifacts; validates TOML via stdlib `tomllib` |
| `apply` | Merges Antigravity `~/.gemini/config/mcp_config.json`, writes Claude `<workspace>/.mcp.json`, or runs `claude mcp get`→`add` / `codex mcp get`→`add` | Supports `--dry-run` (`-DryRun`) simulation; requires `--confirm` (`-Confirm`) to write; pre-checks `mcp get` and fails closed on `unknown`; creates `.uto-backup`; logs to `adapter-history.jsonl`; never hand-edits `~/.claude.json` |
| `rollback` | Reverts only UTO-managed MCP registrations recorded in `adapter-history.jsonl` | Supports `--dry-run`; requires `--confirm`; skips unmanaged configs; restores backup if unchanged, or removes only the UTO key if newer user servers were added later |
| `status` | Reports detected agents, resolved MCP server command, generated config dir, `adapter-history.jsonl` path, and `UTO_WORKSPACES` | Read-only |

