# Universal Token Optimizer (UTO)

AI Requirement Router includes a local-first **Universal Token Optimizer (UTO)** that runs on Windows, macOS, and Linux (`ctxscribe token` / `ctxscribe uto`, `ctxscribe adapter`, and the MCP tools `uto_*`). It makes no network calls and needs only the Python standard library:

- **Safe Log & Terminal Compression**: Collapses repetitive info/progress output while strictly preserving all errors, warnings, SQL exceptions, stack traces, and failing test assertions (with automatic fail-safe fallback).
- **Protected-File & Secret Safeguards**: Audits and preserves `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `*.resx`, Business Rules, and requirements; automatically skips `.env*`, keys, credentials, build artifacts, and binary files.
- **Local Memory & Analytics**: Reads project/session JSONL memory and logs heuristic `chars/4` token savings to a local SQLite file (see [Storage locations](#storage-locations); override with `UTO_DATA_DIR`).
- **Companion-Friendly**: Works cleanly alongside optional local CLI companions such as `rtk` (`rtk-ai/rtk`), `repomix` (`yamadashy/repomix`), and `TokenEconomizer` (`microsoft/TokenEconomizer`), inspected via `ctxscribe token doctor`.

## End-to-end commands

Run the complete workflow from start to finish. Commands use the installed `ctxscribe`; without an install, prefix each with `uvx --from git+https://github.com/phuongsky/ctxaiscribe` (for example `ctxscribe token doctor`).

```bash
# ==============================================================================
# PHASE 1: Environment & Diagnostics (UTO v1.0)
# ==============================================================================
# 1. Check Python, SQLite, MCP SDK, UTO storage paths, and companion tools
ctxscribe token doctor --workspace . --json

# 2. Audit protected files (Business Rules, .resx, AGENTS.md, requirements) and likely secrets
ctxscribe token audit --workspace . --json

# 3. Rank the largest token-consuming files in the workspace against budget thresholds
ctxscribe token inventory --workspace . --top 30 --json

# 4. Estimate tokens for a specific file or inline text (ceil(characters / 4) heuristic)
ctxscribe token estimate README.md --json
ctxscribe token estimate --text "public class StudentService {}" --json

# ==============================================================================
# PHASE 2: Daily Token Optimization, Context Search, Memory & Stats (UTO v1.1)
# ==============================================================================
# 5. Compress noisy build/test/terminal logs while preserving errors and stack traces
ctxscribe token optimize --file build.log --project demo-crm --json

# 6. Read-only lexical search with +/-3 line snippets (redacts secrets; respects UTO_WORKSPACES)
ctxscribe token search --query "StudentService" --workspace . --max-results 8 --json

# 7. Query local JSONL project/session memory (<data dir>/memory/<project>.jsonl)
ctxscribe token memory --project demo-crm --scope all --query "architecture" --json

# 8. View local SQLite token usage and estimated savings over the last 30 days
ctxscribe token stats --days 30 --json

# 9. (Optional) Start the local MCP stdio server exposing all 5 uto_* and 8 arr_* tools
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe-mcp

# ==============================================================================
# PHASE 3: Universal Agent Adapter — Multi-IDE MCP Setup (UTO v1.2 / v1.3)
# ==============================================================================
# 10. Detect installed Agent IDEs/CLIs (Antigravity, Claude Code, Codex)
ctxscribe adapter detect --json

# 11. Generate isolated per-IDE config fragments in the generated-configs directory (does NOT edit IDE files)
ctxscribe adapter generate --uvx --json

# 12. Preview apply changes without writing any IDE config
ctxscribe adapter apply --uvx --dry-run --json

# 13. Apply MCP config ONLY after review (explicit --confirm required; verifies mcp get before mcp add)
#     - Antigravity (~/.gemini/config/mcp_config.json with .uto-backup):
ctxscribe adapter apply --agent antigravity --uvx --confirm --json
#     - Claude Code (project scope .mcp.json):
ctxscribe adapter apply --agent claude-code --workspace . --uvx --confirm --json
#     - Claude Code (user scope via `claude mcp get` + `claude mcp add`, never hand-edits ~/.claude.json):
ctxscribe adapter apply --agent claude-code --uvx --confirm --json
#     - Codex (via `codex mcp get` + `codex mcp add`):
ctxscribe adapter apply --agent codex --uvx --confirm --json

# 14. Verify final adapter status, history journal, and resolved MCP runtime
ctxscribe adapter status --json

# 15. (Optional) Preview or safely roll back ONLY UTO-managed changes (preserves newer user MCP servers)
ctxscribe adapter rollback --dry-run --json
ctxscribe adapter rollback --confirm --json
```

- **Artifacts generated**: `antigravity.mcp_config.json`, `claude.project.mcp.json`, and validated `codex.config.toml`.
- **Non-destructive protection**: Pre-checks `claude mcp get` / `codex mcp get` (fails closed on unknown state, skips if `uto` already exists); never removes existing MCP servers; creates `.uto-backup` backups and uses atomic writes on JSON updates; fails closed on malformed JSON; records an audit journal (`adapter-history.jsonl`) so `rollback` only reverts UTO-managed entries and preserves any servers added later.

## Storage locations

| What | Windows | macOS / Linux | Override |
|---|---|---|---|
| Stats DB, memory, adapter journal | `%LOCALAPPDATA%\UTO\data\` | `$XDG_DATA_HOME/UTO/data/` (default `~/.local/share/UTO/data/`) | `UTO_DATA_DIR` |
| Generated MCP config fragments (`adapter generate`) | `%LOCALAPPDATA%\UTO\generated-configs\` | `$XDG_DATA_HOME/UTO/generated-configs/` | `UTO_GENERATED_DIR` |
| Project registry | `%LOCALAPPDATA%\AIRequirementRouter\projects.json` | `$XDG_DATA_HOME/AIRequirementRouter/projects.json` | `ARR_HOME` |

Versions prior to B7/XDG used `~/AppData/Local/...` on macOS/Linux for generated configs, adapter journal, and registry. If data already exists there, it keeps being used (nothing is moved or deleted); once the new `$XDG_DATA_HOME` directory exists, it takes precedence. To migrate manually, copy `~/AppData/Local/{UTO,AIRequirementRouter}` into `$XDG_DATA_HOME` (default `~/.local/share`) and remove the old folders.

`ctxscribe token doctor` prints the resolved data paths for your machine. Setting `UTO_DATA_DIR` also moves generated configs next to it (`<UTO_DATA_DIR>/../generated-configs`).

## Windows PowerShell wrapper

On Windows, `scripts/uto-adapter.ps1` wraps `ctxscribe adapter` (preferring `.venv\Scripts\python.exe`, then `py -3`, then `python`):

```powershell
.\scripts\uto-adapter.ps1 detect
.\scripts\uto-adapter.ps1 generate
.\scripts\uto-adapter.ps1 apply -DryRun
.\scripts\uto-adapter.ps1 apply -Agent claude-code -Workspace 'D:\Work\MyRepo' -Confirm   # antigravity | claude-code | codex
.\scripts\uto-adapter.ps1 rollback -Confirm
```

## MCP integration (optional)

If your IDE or agent prefers MCP stdio tools instead of shell CLI execution, the package
also ships an MCP stdio server (`ctxscribe-mcp` / `uto-mcp` / `ctxscribe.server`).

Run directly via `uvx`:

```bash
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe-mcp
```

Or configure an MCP host using a local virtual environment:
- command: absolute path to the project's virtual-environment Python executable
- args: `["-m", "ctxscribe.server"]`
- env (optional): `UTO_WORKSPACES` to allow extra workspace roots, e.g. `{"UTO_WORKSPACES": "/home/me/work:/home/me/projects"}` on macOS/Linux or `{"UTO_WORKSPACES": "D:\\Work;D:\\Projects"}` on Windows

The project pins the maintained MCP Python SDK v1 API line (`mcp>=1.28,<2`) to avoid
breaking v2 SDK API changes; the MCP wire protocol remains standard across compatible
clients.

The examples in `adapters/` are starting points (see [../adapters/README.md](../adapters/README.md) for a per-client table). Merge the entry into your IDE's existing
MCP configuration without overwriting unrelated servers, then restart/reload the MCP host.

Available MCP tools:
- Router tools: `arr_list_projects`, `arr_list_modules`, `arr_classify`, `arr_save`, `arr_search`
- Analysis cache tools: `arr_analysis_find`, `arr_analysis_check`, `arr_analysis_save`
- UTO v1.1 tools: `uto_estimate_tokens`, `uto_optimize_output`, `uto_search_context`, `uto_get_memory`, `uto_get_stats`

## Workspace access and secrets

- `ctxscribe token search`, `inventory`, `audit` and file-based `estimate`/`optimize` only work inside an allowed workspace. Without `UTO_WORKSPACES` that means the current directory tree and registered projects; set `UTO_WORKSPACES` (`;` on Windows, `:` on POSIX) to allow more roots.
- Secret-looking files are skipped, and `search` masks likely secrets (private keys, cloud keys, tokens, `password=...`, URL credentials) in snippets and reports the number of redactions.

See the agent-facing reference for tool schemas and storage details: [skills/ctxscribe-token/references/token-optimizer.md](../skills/ctxscribe-token/references/token-optimizer.md).
