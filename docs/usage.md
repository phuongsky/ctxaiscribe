# Quick Usage Guide — AI Requirement Router (`ctxscribe`)

> **For every project member (BA, PO, PM, QA/Tester & Developer)**  
> Turn everyday chat prompts into structured requirements, implementation checklists, protected business rules, cached code-flow analyses, and root-cause investigation reports directly in your project repository — no Docker, no external database, and zero unauthorized edits to application code.

---

## 1. What Can This Tool Do?

- **Capture requirements from natural chat:** Describe a feature, UI change, rule, or bug in any language; the AI classifies it to the right business module (`students`, `teachers`, `finance`, ...), checks duplicates, and saves clean Markdown.
- **Auto-maintain checklists & master indexes:** Keeps companion `<module>-requirement-analysis-plan.md`, `_index.md`, and `_routing-rules.md` updated automatically.
- **Business Rule Governance & Investigations (`ctxscribe governance`, `ctxscribe-investigation/`):** Protects critical invariants (`business-rules/`) and runs evidence-based, read-only root-cause investigations under `.investigation/cases/`.
- **Reuse code-flow explanations (`ctxscribe analysis`):** Stores **one canonical document per subject** under `.ctxscribe/analysis/`, verified against Git blob hashes, repo document hashes, and URL TTLs so every AI chat reuses prior work instead of creating duplicate `report.md` files.
- **Save tokens & redact secrets (`ctxscribe token` / UTO):** Compresses noisy logs while preserving errors/SQL exceptions/stack traces, searches allowed workspaces with automatic secret redaction, and audits sensitive files.
- **Zero-risk multi-IDE MCP setup (`ctxscribe adapter`):** Auto-detects **Antigravity**, **Claude Code**, and **Codex**, exposing all 13 MCP tools (`8 arr_*` + `5 uto_*`) cleanly with backup and rollback.

---

## 2. One-Time Setup & Updating Other Projects

Prerequisites: [`uv`](https://docs.astral.sh/uv/getting-started/installation/) (and Node.js if installing Agent Skills via `npx`).

### Option A: Use directly from GitHub (no clone needed)
```powershell
# Install both Skills globally for Antigravity / Claude Code / Codex (~/.agents/skills/)
npx skills add phuongsky/ctxaiscribe --skill ctxscribe-require ctxscribe-idea ctxscribe-rule ctxscribe-investigation ctxscribe-token -g -y

# (Optional) Install the `ctxscribe` and `ctxscribe-mcp` commands globally
uv tool install --force git+https://github.com/phuongsky/ctxaiscribe
```

### Option B: Install from your local checkout (before pushing to GitHub)
```powershell
uv tool install --force --editable "e:\Project\ai-requirement-router-ce"
Copy-Item -Path "e:\Project\ai-requirement-router-ce\skills\ctxscribe-require\*" -Destination "$env:USERPROFILE\.agents\skills\ctxscribe-require\" -Recurse -Force
Copy-Item -Path "e:\Project\ai-requirement-router-ce\skills\ctxscribe-investigation\*" -Destination "$env:USERPROFILE\.agents\skills\ctxscribe-investigation\" -Recurse -Force
```

### Option C: Update another existing project in ONE command
*(After pushing updates to `phuongsky/ctxaiscribe`)* open PowerShell in the target project root and run:

```powershell
# Runs: npx skills add ... -y -> uv tool install --force ... -> ctxscribe governance sync -> ctxscribe sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md
uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe upgrade
```
- If `ctxscribe` is already on `PATH`: `ctxscribe upgrade` (preview first with `--dry-run`, add `-g` to install skills globally `~/.agents/skills/` instead of `.agents/skills/`).
- If updating from your local clone before pushing: `ctxscribe upgrade --source "e:\Project\ai-requirement-router-ce"` (or pass `--skip-skills --skip-cli` to sync only Governance & context files).
- **If the other project has not initialized Governance yet:** also run Section 3 (`ctxscribe governance init`, `ctxscribe governance pack add investigation`) or let `ctxscribe upgrade` auto-register an unregistered workspace.
- **If using MCP in your IDE:** reload/restart the MCP server (or reopen the IDE window) afterwards to pick up all 13 tools (`8 arr_*` + `5 uto_*`).

*(Without a global `ctxscribe` install, replace `ctxscribe` below with `uvx --from git+https://github.com/phuongsky/ctxaiscribe ctxscribe`.)*

---

## 3. Bootstrap Any Project in 2 Minutes

Run from your project root (for example `cd "D:\Hero CRM Update\CRM-english"`):

```powershell
# 1. Register project, auto-scan codebase, and discover business modules (modules.json)
ctxscribe register .

# 2. Initialize Business Rule Governance and base standards
ctxscribe governance init

# 3. Add the Investigation Pack (.investigation/) for every registered module
ctxscribe governance pack add investigation
```

**Done!** Open your AI chat inside the project and speak naturally — the AI orchestrates the CLI automatically.

---

## 4. Feature & Command Quick Reference

### A. Capture, Search & Plan Requirements
Stored under `.ctxscribe/requirements/` (shared via Git; only temp/lock files are git-ignored by default).

| Goal | Command | Outcome |
|---|---|---|
| List registered modules | `ctxscribe list-modules` | Displays module IDs, names, files, and aliases |
| Re-scan codebase for new modules | `ctxscribe scan` then `ctxscribe add-modules` | Suggests new modules and appends safely to `modules.json` |
| Save a requirement manually | `ctxscribe save --module students --title "Add DOB column" --criteria "Format dd/MM/yyyy"` | Assigns `REQ-STU-0001` (lengthened automatically on module prefix clash) and updates plans |
| Search existing requirements | `ctxscribe search --query "birth date"` | Diacritic- and case-insensitive search |
| Refresh analysis plans | `ctxscribe plan --module students` (or `--all`) | Ensures companion `...-analysis-plan.md` files exist |
| Rebuild index & routing dict | `ctxscribe index` | Updates `_index.md` and `_routing-rules.md` |

### B. Share Across Team & Sync IDE Context
| Goal | Command | Outcome |
|---|---|---|
| Check Git tracking & duplicate IDs | `ctxscribe sync status` | Inspects Git status of modules/requirements and resolved `AGENTS.md` |
| Sync context across AI IDEs | `ctxscribe sync context --targets AGENTS.md,CLAUDE.md,GEMINI.md` | Finds matching files anywhere in the codebase (skipping `.git`/`node_modules`/`.ctxscribe`), or creates `.agent/AGENTS.md`, `.claude/CLAUDE.md`, `.gemini/GEMINI.md` with relative imports (`@../.agent/AGENTS.md`) |
| Bundle requirements into one doc | `ctxscribe export --bundle` | Outputs `.ctxscribe/export/requirements-bundle.md` for stakeholders or web AI |

### C. Business Rule Governance & Investigation Packs
Documents live under `.ctxscribe/governance/` (`business-rules/`, `.ai/common/`,  and `.investigation/` when the pack is installed).

| Goal | Command | Outcome |
|---|---|---|
| Preview governance setup | `ctxscribe governance init --dry-run` | Shows files to be created without writing |
| List available/installed packs | `ctxscribe governance pack list` | Shows `_base`, `investigation`, and installation state |
| Install Investigation Pack | `ctxscribe governance pack add investigation` | Scaffolds workflows, capabilities, and domains for `general` and modules that have content (`--all-modules` for every module) |
| Sync after adding new modules | `ctxscribe governance sync` | Creates domains for modules that gained a requirement or analysis, preserving user-edited files (`skipped_modified`) |
| Create a business rule | `ctxscribe governance add-rule -m orders -t "Title" [-d "..."] [-c "constraint"]` | Writes `rules/orders/BR-ORDERS-NNN/{rule.yaml,rule.md}` (status `DRAFT`) and adds it to `RULE-INDEX.md` |
| Validate packs & links | `ctxscribe governance validate` | Verifies domain references, links, and conciseness |
| View governance overview | `ctxscribe governance status` | Reports rule count, installed packs, and modified seed files |

> **Non-destructive guard:** Hand-edited seed files (such as `domains/students/context.md`) are protected via `.arr-lock.json` SHA-256 checksums and are never overwritten unless you explicitly pass `--force`.

### D. Shared Code-Flow Analysis Cache (`ctxscribe analysis`)
Stores **one canonical, freshness-checked file** per subject under `.ctxscribe/analysis/<module>/<subject>.md`.

| Goal | Command | Outcome |
|---|---|---|
| Check cache before reading code | `ctxscribe analysis find --query "attendance rate flow"` | Returns `use_cached` (answer from TL;DR), `update_incremental` (read only changed sources), or `analyze_new` |
| Check freshness of a subject | `ctxscribe analysis check --subject menu-x-display-flow` | Reports `fresh` or `stale` with changed files and `git diff` delta commands |
| Save/update canonical analysis | `ctxscribe analysis save --module classes --subject attendance-rate --source src/... --body-file note.md` | Requires a `## TL;DR` (≤ 40 lines); updates `_index.md` atomically with lock & `--base-version` guard |
| List or rebuild index | `ctxscribe analysis list --check` / `ctxscribe analysis index` | Lists subjects with freshness status and regenerates `_index.md` |

### D2. Idea Incubator (`ctxscribe idea`)
Drafts live in `.ctxscribe/ideas/<module>/` — **outside `requirements/`**, so nothing there is implemented automatically. Ideas can be long (solutions, wireframes, code) and grow over time; the module may not exist yet.

| Goal | Command | Outcome |
|---|---|---|
| Start an idea | `ctxscribe idea add -m students -t "Bulk add grid" --text "..."` | Creates `IDEA-STUDENTS-001-<slug>.md` (any module slug, new or existing) |
| Add a long solution | `ctxscribe idea append STUDENTS-001 --section Solution --file notes.md` | Appends under `## Solution` (or any section name) without touching the rest |
| Track progress | `ctxscribe idea update STUDENTS-001 --status exploring --note "chose grid"` | Statuses: `new`, `exploring`, `ready`, `promoted`, `parked`, `dropped` |
| Browse | `ctxscribe idea list [--module M] [--status S] [--query TEXT]` / `ctxscribe idea show STUDENTS-001 [--full]` | Compact list; `show` returns an outline unless `--full` |
| Make it official | `ctxscribe idea promote STUDENTS-001 --criteria "..."` | Writes a **short** requirement (needs a registered module) and links both ways |

### E. Token Optimizer & Secret Redaction (`ctxscribe token`)
| Goal | Command | Outcome |
|---|---|---|
| Check environment & tools | `ctxscribe token doctor --workspace .` | Verifies Python, SQLite stats, `git`, optional `rtk`/`repomix` |
| Audit protected & secret files | `ctxscribe token audit --workspace .` | Lists protected instruction/rule files and sensitive secret files |
| Find largest token files | `ctxscribe token inventory --workspace . --top 20` | Ranks heavy files to avoid wasteful reads |
| Estimate token count | `ctxscribe token estimate README.md` | Fast heuristic (`ceil(chars / 4)`) |
| Compress noisy logs safely | `ctxscribe token optimize --file build.log` | Deduplicates progress spam while keeping 100% of errors, SQL exceptions, and stack traces |
| Redacted keyword code search | `ctxscribe token search --query "StudentService" --workspace .` | Returns ±3-line snippets inside CWD / registered projects (`UTO_WORKSPACES` to expand) and masks any leaked secret patterns |
| Inspect memory & savings stats | `ctxscribe token memory` / `ctxscribe token stats` | Queries local JSONL memory and SQLite token savings |

### F. Automatic Multi-IDE MCP Setup (`ctxscribe adapter`)
Configures Antigravity, Claude Code, and Codex with all **13 direct MCP tools** (`8 arr_*` + `5 uto_*`).

```powershell
ctxscribe adapter detect                                  # 1. Detect installed AI IDEs/CLIs
ctxscribe adapter generate                                # 2. Write isolated snippets (%LOCALAPPDATA%\UTO\generated-configs\ on Windows, $XDG_DATA_HOME/UTO/generated-configs/ on macOS/Linux)
ctxscribe adapter apply --dry-run                         # 3. Simulate changes
ctxscribe adapter apply --agent antigravity --confirm     # 4. Apply with .uto-backup & conflict checks
ctxscribe adapter apply --agent claude-code --workspace . --confirm
ctxscribe adapter apply --agent codex --confirm
ctxscribe adapter rollback --confirm                      # Optional: revert only UTO-managed changes
```
*(Windows wrapper: `.\scripts\uto-adapter.ps1 detect | generate | apply -Confirm | rollback -Confirm`, or launch MCP stdio directly via `ctxscribe-mcp`.)*

---

## 5. Natural-Language Chat Prompts (No CLI Memorization Needed)

- **Capture a new requirement:**  
  *"On the student list, add a birth date column and allow filtering by branch."*  
  → Auto-classifies under `students`, assigns `REQ-STU-...`, updates requirement & plan Markdown files.
- **Check existing requirements:**  
  *"Check if this project already has requirements for student birth dates."*
- **Analyze a code flow (reuses shared cache):**  
  *"Analyze the code flow and data display logic of the attendance menu."*  
  → Calls `ctxscribe analysis find` first: answers directly from `## TL;DR` if fresh, or reads only changed diff lines if stale.
- **Run a quick read-only investigation (no need to mention `.investigation/` or `cases/`):**  
  `ctxscribe-investigation/ why is the class attendance rate wrong in module classes`  
  → Loads `.ctxscribe/governance/.investigation/` progressively and auto-saves `report.md` to `.ctxscribe/governance/.investigation/cases/<YYYY-MM-DD>-<slug>/report.md`.
- **Export everything for stakeholders:**  
  *"Export all project requirements into a single bundle file."*

---

## 6. Built-In Safety Guarantees

1. **Read-only by default:** Requirement capture, code analysis, and root-cause investigations never modify application code or schemas unless you explicitly instruct an edit.
2. **No automatic Git mutations:** `ctxscribe` never commits, pushes, or deletes Git history; `.gitignore` only excludes local temp/lock files so shareable docs stay under Git control.
3. **Crash-safe concurrency & backups:** Multi-process file locks and atomic `fsync` + replace protect writes; adapter changes create `.uto-backup` and support targeted `rollback`; user-edited governance files are protected by `.arr-lock.json`.
4. **Defense-in-depth secrecy:** `.env*`, keys, `.npmrc`, credential/secret files are skipped automatically; `ctxscribe token search` restricts default workspace access and redacts leaked secret tokens in snippets.
