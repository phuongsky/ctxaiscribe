from __future__ import annotations

import argparse
import json
import os
import sys
from dataclasses import asdict
from pathlib import Path
from typing import Any, NoReturn

from . import __version__, agent_adapters, analysis, core, ideas, migrate, token_optimizer, upgrade
from . import rules as gov_rules
from .governance import engine as gov_engine


class _ProjectUnresolvedError(core.RouterError):
    """Raised when --project is omitted and CWD is not inside any registered project."""


_ERROR_CODES: tuple[tuple[type[BaseException], str], ...] = (
    (_ProjectUnresolvedError, "PROJECT_UNRESOLVED"),
    (core.ProjectNotFound, "PROJECT_NOT_FOUND"),
    (core.UnsafePath, "UNSAFE_PATH"),
    (core.InvalidConfiguration, "INVALID_CONFIGURATION"),
    (core.GovernancePackNotFound, "GOVERNANCE_PACK_NOT_FOUND"),
    (core.MigrationRequired, "MIGRATION_REQUIRED"),
    (analysis.VersionConflict, "VERSION_CONFLICT"),
    (core.RouterError, "ROUTER_ERROR"),
    (PermissionError, "PERMISSION_DENIED"),
    (ValueError, "INVALID_ARGUMENT"),
)


def cli_envelope(
    success: bool,
    data: Any = None,
    code: str | None = None,
    message: str | None = None,
) -> dict[str, Any]:
    """Build the uniform JSON response envelope."""
    return {
        "success": success,
        "data": data if success else None,
        "error": None if success else {"code": code or "ROUTER_ERROR", "message": message or "Unknown error"},
    }


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, ensure_ascii=False))


class JsonArgumentParser(argparse.ArgumentParser):
    """ArgumentParser that emits JSON error envelopes to stdout on parse failures."""

    def error(self, message: str) -> NoReturn:
        _emit(cli_envelope(False, code="INVALID_ARGUMENT", message=message))
        self.exit(1)


def parse_list_arg(val: Any, allow_comma: bool = False) -> list[str]:
    """Normalize CLI list arguments from lists, JSON arrays, or delimited strings."""
    if val is None:
        return []
    if isinstance(val, (list, tuple)):
        items: list[str] = []
        for entry in val:
            items.extend(parse_list_arg(entry, allow_comma=allow_comma))
        return items

    text = str(val).strip()
    if not text:
        return []

    if text.startswith("["):
        try:
            parsed = json.loads(text)
        except json.JSONDecodeError:
            parsed = None
        if isinstance(parsed, list):
            return [item for entry in parsed for item in parse_list_arg(entry, allow_comma=False)]

    if ";" in text:
        parts = text.split(";")
    elif allow_comma and "," in text:
        parts = text.split(",")
    else:
        parts = [text]
    return [part.strip() for part in parts if part.strip()]


def _add_json_flag(parser: argparse.ArgumentParser) -> None:
    parser.add_argument(
        "--json",
        action="store_true",
        default=argparse.SUPPRESS,
        help="Output JSON envelope (always enabled)",
    )


def build_parser() -> argparse.ArgumentParser:
    """Build the CLI argument parser with all subcommands."""
    parser = JsonArgumentParser(prog="ctxscribe", description="ctxaiscribe: AI Requirement Router")
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--json", action="store_true", help="Output JSON envelope (always enabled)")
    sub = parser.add_subparsers(dest="command", required=True, parser_class=JsonArgumentParser)

    reg = sub.add_parser("register", help="Register a local project")
    reg.add_argument("path_pos", metavar="path", nargs="?", default=None, help="Project directory (default: .)")
    reg.add_argument("--path", dest="path_opt", default=None, help="Project directory path")
    reg.add_argument("--id", default="", help="Optional project ID")
    reg.add_argument("--name", default="", help="Optional project display name")
    reg.add_argument("--no-scan", action="store_true", help="Skip automatic codebase scanning and module discovery")
    _add_json_flag(reg)

    list_proj = sub.add_parser("list-projects", aliases=["list"], help="List registered projects")
    _add_json_flag(list_proj)

    list_mod = sub.add_parser("list-modules", aliases=["modules"], help="List modules in a project")
    list_mod.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(list_mod)

    classify_p = sub.add_parser("classify", help="Classify a software requirement")
    classify_p.add_argument("--request", "--text", dest="request", required=True, help="Requirement request text")
    classify_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    classify_p.add_argument("--module", default="", help="Semantic module hint")
    classify_p.add_argument("--type", default="feature", help="Requirement type")
    _add_json_flag(classify_p)

    save_p = sub.add_parser("save", help="Save a requirement into its module Markdown file")
    save_p.add_argument("--module", required=True, help="Target module ID")
    save_p.add_argument("--title", required=True, help="Requirement title")
    save_p.add_argument("--request", default="", help="Original request text (defaults to title)")
    save_p.add_argument("--description", default="", help="Detailed requirement description")
    save_p.add_argument("--type", default="feature", help="Requirement type")
    save_p.add_argument("--criteria", action="append", default=None, help="Acceptance criterion (repeatable)")
    save_p.add_argument("--related", action="append", default=None, help="Related module IDs (repeatable)")
    save_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(save_p)

    search_p = sub.add_parser("search", help="Search saved requirements")
    search_p.add_argument("--query", required=True, help="Search query")
    search_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    search_p.add_argument("--limit", type=int, default=20, help="Maximum number of results")
    _add_json_flag(search_p)

    scan_p = sub.add_parser("scan", help="Read-only summary of the workspace structure")
    scan_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    scan_p.add_argument("--max-depth", type=int, default=3, help="Directory depth to report (default: 3)")
    scan_p.add_argument("--max-entries", type=int, default=500, help="Cap on reported paths (default: 500)")
    _add_json_flag(scan_p)

    add_mod_p = sub.add_parser("add-modules", help="Register new modules in .ctxscribe/modules.json")
    add_mod_p.add_argument(
        "--modules-file",
        nargs="?",
        default="new_modules.json",
        help="Path to JSON file with module definitions (default: .ctxscribe/new_modules.json, or '-' for stdin)",
    )
    add_mod_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    add_mod_p.add_argument("--dry-run", action="store_true", help="Validate and report, write nothing")
    _add_json_flag(add_mod_p)

    sync_p = sub.add_parser("sync", help="Synchronize requirements Git status and agent context")
    sync_sub = sync_p.add_subparsers(dest="sync_command", required=True, parser_class=JsonArgumentParser)

    sync_status_p = sync_sub.add_parser("status", help="Inspect Git status and duplicate requirement IDs")
    sync_status_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(sync_status_p)

    sync_ctx_p = sync_sub.add_parser(
        "context",
        help="Inject or update managed context blocks (discovers existing or creates in .agent/.claude/.gemini)",
    )
    sync_ctx_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    sync_ctx_p.add_argument(
        "--targets",
        default="AGENTS.md",
        help="Comma-separated target context files (default: AGENTS.md -> .agent/AGENTS.md if missing)",
    )
    sync_ctx_p.add_argument(
        "--inline",
        action="store_true",
        help="Inline full index into secondary targets instead of relative @... import",
    )
    sync_ctx_p.add_argument("--dry-run", action="store_true", help="Validate and report without writing to disk")
    _add_json_flag(sync_ctx_p)

    export_p = sub.add_parser("export", help="Export requirements to consolidated markdown bundle")
    export_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    export_p.add_argument("--bundle", action="store_true", default=True, help="Export as single bundled markdown file (default: true)")
    export_p.add_argument("--output", default=None, help="Output markdown bundle path")
    export_p.add_argument("--dry-run", action="store_true", help="Preview export without writing to disk")
    _add_json_flag(export_p)

    plan_p = sub.add_parser("plan", help="Generate or update module requirement analysis & implementation plan")
    plan_p.add_argument("--module", "-m", default=None, help="Target module ID")
    plan_p.add_argument("--all", action="store_true", help="Generate or update plans for all registered modules")
    plan_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(plan_p)

    gov_p = sub.add_parser("governance", help="Manage Business Rule Governance (BRG) structure and rules")
    gov_sub = gov_p.add_subparsers(dest="gov_command", required=True, parser_class=JsonArgumentParser)

    gov_init_p = gov_sub.add_parser(
        "init",
        help="Scaffold Business Rule Governance and base pack in .ctxscribe/governance",
    )
    gov_init_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    gov_init_p.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    gov_init_p.add_argument(
        "--force", action="store_true", help="Force overwrite of existing/modified files",
    )
    gov_init_p.add_argument(
        "--all-modules", action="store_true",
        help="Scaffold every registered module (default: only general and modules with content)",
    )
    _add_json_flag(gov_init_p)

    gov_status_p = gov_sub.add_parser(
        "status", help="Inspect Business Rule Governance status, rules, and installed packs",
    )
    gov_status_p.add_argument("--project", default=None, help="Project ID (defaults to CWD)")
    _add_json_flag(gov_status_p)

    gov_rule_p = gov_sub.add_parser(
        "add-rule",
        help="Create a new business rule (rule.yaml + rule.md) from the BRG templates",
    )
    gov_rule_p.add_argument("--module", "-m", required=True, help="Module ID, or `core` for platform rules")
    gov_rule_p.add_argument("--title", "-t", required=True, help="Imperative rule title (min 5 chars)")
    gov_rule_p.add_argument("--description", "-d", default="", help="Rule statement / intent")
    gov_rule_p.add_argument(
        "--constraint", "-c", action="append", default=[], dest="constraints",
        help="Mandatory constraint (repeatable)",
    )
    gov_rule_p.add_argument("--priority", choices=gov_rules.PRIORITIES, default="HIGH")
    gov_rule_p.add_argument("--category", choices=gov_rules.CATEGORIES, default="PROCESS")
    gov_rule_p.add_argument("--status", choices=gov_rules.STATUSES, default="DRAFT")
    gov_rule_p.add_argument("--protection", choices=gov_rules.PROTECTIONS, default="CONTROLLED")
    gov_rule_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    gov_rule_p.add_argument("--dry-run", action="store_true", help="Preview without writing files")
    _add_json_flag(gov_rule_p)

    gov_pack_p = gov_sub.add_parser("pack", help="Manage governance packs")
    gov_pack_sub = gov_pack_p.add_subparsers(
        dest="pack_command", required=True, parser_class=JsonArgumentParser,
    )

    gov_pack_list_p = gov_pack_sub.add_parser(
        "list", help="List available and installed governance packs",
    )
    gov_pack_list_p.add_argument("--project", default=None, help="Project ID (defaults to CWD)")
    _add_json_flag(gov_pack_list_p)

    gov_pack_add_p = gov_pack_sub.add_parser(
        "add", help="Install a governance pack for all registered modules",
    )
    gov_pack_add_p.add_argument("pack_id", help="Pack ID (e.g. investigation)")
    gov_pack_add_p.add_argument("--project", default=None, help="Project ID (defaults to CWD)")
    gov_pack_add_p.add_argument("--dry-run", action="store_true", help="Preview without writing")
    gov_pack_add_p.add_argument(
        "--force",
        action="store_true",
        help="Overwrite user-modified seed files (requires user approval)",
    )
    gov_pack_add_p.add_argument(
        "--all-modules", action="store_true",
        help="Scaffold every registered module (default: only general and modules with content)",
    )
    _add_json_flag(gov_pack_add_p)

    gov_sync_p = gov_sub.add_parser(
        "sync", help="Create missing module domains and regenerate managed governance files",
    )
    gov_sync_p.add_argument("--pack", default=None, help="Optional specific pack ID")
    gov_sync_p.add_argument("--project", default=None, help="Project ID (defaults to CWD)")
    gov_sync_p.add_argument("--dry-run", action="store_true", help="Preview without writing")
    gov_sync_p.add_argument(
        "--all-modules", action="store_true",
        help="Scaffold every registered module (default: only general and modules with content)",
    )
    _add_json_flag(gov_sync_p)

    gov_val_p = gov_sub.add_parser(
        "validate", help="Validate governance packs, workflows, domains, and links",
    )
    gov_val_p.add_argument("--pack", default=None, help="Optional specific pack ID")
    gov_val_p.add_argument("--project", default=None, help="Project ID (defaults to CWD)")
    gov_val_p.add_argument(
        "--all-modules", action="store_true",
        help="Check every registered module, not only active ones",
    )
    _add_json_flag(gov_val_p)
    idea_p = sub.add_parser(
        "idea",
        help="Idea incubator: drafts kept OUTSIDE requirements/ (never implemented automatically)",
    )
    idea_sub = idea_p.add_subparsers(
        dest="idea_command", required=True, parser_class=JsonArgumentParser
    )

    def _idea_common(parser: argparse.ArgumentParser) -> None:
        parser.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
        _add_json_flag(parser)

    idea_add_p = idea_sub.add_parser("add", help="Start an idea (the module may not exist yet)")
    idea_add_p.add_argument("--module", "-m", required=True, help="Module ID (new or existing)")
    idea_add_p.add_argument("--title", "-t", required=True, help="Short idea title")
    idea_add_p.add_argument("--text", default=None, help="The idea in a few sentences")
    idea_add_p.add_argument("--file", default=None, help="Read the idea (or a full draft with ## sections) from a file or '-'")
    idea_add_p.add_argument("--status", choices=ideas.IDEA_STATUSES, default="new")
    _idea_common(idea_add_p)

    idea_list_p = idea_sub.add_parser("list", help="List ideas (compact; no bodies)")
    idea_list_p.add_argument("--module", "-m", default=None)
    idea_list_p.add_argument("--status", choices=ideas.IDEA_STATUSES, default=None)
    idea_list_p.add_argument("--query", "-q", default=None, help="Only ideas containing this text")
    _idea_common(idea_list_p)

    idea_show_p = idea_sub.add_parser("show", help="Show an idea's metadata and outline")
    idea_show_p.add_argument("idea_id", help="e.g. IDEA-STUDENTS-001 or STUDENTS-001")
    idea_show_p.add_argument("--full", action="store_true", help="Include the whole file content")
    _idea_common(idea_show_p)

    idea_upd_p = idea_sub.add_parser("update", help="Change status/title and/or add a log note")
    idea_upd_p.add_argument("idea_id")
    idea_upd_p.add_argument("--status", choices=ideas.IDEA_STATUSES, default=None)
    idea_upd_p.add_argument("--title", default=None)
    idea_upd_p.add_argument("--note", default=None, help="One-line note for the idea's Log")
    _idea_common(idea_upd_p)

    idea_app_p = idea_sub.add_parser("append", help="Add text to a section (Solution, Open questions, ...)")
    idea_app_p.add_argument("idea_id")
    idea_app_p.add_argument("--section", "-s", default="Solution", help="Section name (default: Solution)")
    idea_app_p.add_argument("--text", default=None)
    idea_app_p.add_argument("--file", default=None, help="Read the text from a file or '-' (stdin)")
    _idea_common(idea_app_p)

    idea_pro_p = idea_sub.add_parser(
        "promote", help="Write a SHORT requirement from the idea (module must be registered)"
    )
    idea_pro_p.add_argument("idea_id")
    idea_pro_p.add_argument("--title", default=None, help="Requirement title (default: idea title)")
    idea_pro_p.add_argument("--type", default="feature", help="Requirement type (default: feature)")
    idea_pro_p.add_argument("--criteria", action="append", default=[], help="Acceptance criterion (repeatable)")
    _idea_common(idea_pro_p)

    ana_p = sub.add_parser(
        "analysis",
        help="Analysis cache — find, check and save ONE canonical analysis per subject "
        "(avoids a separate report.md per agent chat)",
    )
    ana_sub = ana_p.add_subparsers(
        dest="analysis_command", required=True, parser_class=JsonArgumentParser
    )

    ana_find_p = ana_sub.add_parser("find", help="Look up existing analyses; run BEFORE analyzing")
    ana_find_p.add_argument("--query", "-q", required=True, help="Question or keywords")
    ana_find_p.add_argument("--module", "-m", default=None, help="Limit to one module ID")
    ana_find_p.add_argument("--limit", type=int, default=5, help="Max hits (default 5)")
    ana_find_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(ana_find_p)

    ana_check_p = ana_sub.add_parser("check", help="Check whether a saved analysis is still fresh")
    ana_check_p.add_argument("--subject", "-s", required=True, help="Subject slug")
    ana_check_p.add_argument("--module", "-m", default=None, help="Module ID (if slug is ambiguous)")
    ana_check_p.add_argument(
        "--online", action="store_true",
        help="Also verify web links over the network (opt-in; sends GET requests to those URLs)",
    )
    ana_check_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(ana_check_p)

    ana_save_p = ana_sub.add_parser(
        "save", help="Create or update the canonical analysis and re-baseline its sources"
    )
    ana_save_p.add_argument("--subject", "-s", required=True, help="Subject slug, e.g. menu-x-display-flow")
    ana_save_p.add_argument("--module", "-m", required=True, help="Registered module ID")
    ana_save_p.add_argument("--title", default="", help="Human-readable title")
    ana_save_p.add_argument("--alias", action="append", default=[], help="Other phrasing (repeatable)")
    ana_save_p.add_argument(
        "--source", action="append", default=[],
        help="File inside the project (code, docx, pdf...) or http(s) URL the analysis relies on "
        "(repeatable; merged with existing sources)",
    )
    ana_save_p.add_argument("--drop-source", action="append", default=[], help="Remove a source")
    ana_save_p.add_argument("--body", default=None, help="Markdown body (needs a '## TL;DR' section)")
    ana_save_p.add_argument("--body-file", default=None, help="Read Markdown body from file or '-' (stdin)")
    ana_save_p.add_argument("--agent", default="", help="Agent name recorded as analyzed_by")
    ana_save_p.add_argument("--base-version", type=int, default=None, help="Fail if version changed")
    ana_save_p.add_argument("--ttl-days", type=int, default=analysis.DEFAULT_TTL_DAYS, help="URL TTL")
    ana_save_p.add_argument(
        "--fetch-urls", action="store_true",
        help="Fetch URL sources now to record ETag/hash (opt-in network access)",
    )
    ana_save_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(ana_save_p)

    ana_list_p = ana_sub.add_parser("list", help="List saved analyses")
    ana_list_p.add_argument("--module", "-m", default=None)
    ana_list_p.add_argument("--check", action="store_true", help="Include freshness status")
    ana_list_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(ana_list_p)

    ana_index_p = ana_sub.add_parser("index", help="Rebuild the analysis _index.md")
    ana_index_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(ana_index_p)

    index_p = sub.add_parser(
        "index",
        help="Generate or update requirements Master Index (_index.md) and Routing Rules (_routing-rules.md)",
    )
    index_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    _add_json_flag(index_p)

    mig_p = sub.add_parser(
        "migrate",
        help="Move a project to the current layout (.ctxscribe/, analysis/) and refresh generated files",
    )
    mig_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    mig_p.add_argument("--path", default=None, help="Project directory (default: CWD or project root)")
    mig_p.add_argument("--dry-run", action="store_true", help="Show what would change")
    _add_json_flag(mig_p)

    upg_p = sub.add_parser(
        "upgrade",
        help="Update skills, arr CLI, Governance Packs, and IDE context files in one command",
    )
    upg_p.add_argument("--project", default=None, help="Project ID (defaults to CWD project)")
    upg_p.add_argument(
        "--targets",
        default=",".join(upgrade.DEFAULT_TARGETS),
        help="Comma-separated context files to sync (default: AGENTS.md,CLAUDE.md,GEMINI.md)",
    )
    upg_p.add_argument(
        "-g", "--global-skills", action="store_true",
        help="Install skills globally (~/.agents/skills/) instead of project-local (.agents/skills/)",
    )
    upg_p.add_argument(
        "--inline", action="store_true",
        help="Inline full index into secondary targets instead of relative @... import",
    )
    upg_p.add_argument(
        "--source", default=upgrade.DEFAULT_GIT_SOURCE,
        help="Package spec or local path passed to uv tool install --force",
    )
    upg_p.add_argument("--skip-skills", action="store_true", help="Skip npx skills add")
    upg_p.add_argument("--skip-cli", action="store_true", help="Skip uv tool install --force")
    upg_p.add_argument(
        "--skip-governance", action="store_true", help="Skip ctxscribe governance sync",
    )
    upg_p.add_argument("--skip-context", action="store_true", help="Skip ctxscribe sync context")
    upg_p.add_argument(
        "--dry-run", action="store_true",
        help="Preview planned commands without installing or modifying files",
    )
    _add_json_flag(upg_p)

    token_p = sub.add_parser(
        "token",
        aliases=["uto"],
        help="Universal Token Optimizer (UTO) — estimate, optimize, search, memory, stats, "
        "inventory, audit, doctor",
    )
    token_sub = token_p.add_subparsers(
        dest="token_command",
        required=True,
        parser_class=JsonArgumentParser,
    )

    tok_est_p = token_sub.add_parser("estimate", help="Estimate tokens for text or a file")
    tok_est_p.add_argument("file_pos", metavar="file", nargs="?", default="", help="File path or -")
    tok_est_p.add_argument("--file", dest="file_opt", default="", help="File path or - for stdin")
    tok_est_p.add_argument("--text", default="", help="Inline text to estimate")
    _add_json_flag(tok_est_p)

    tok_opt_p = token_sub.add_parser("optimize", help="Safely optimize terminal/log output")
    tok_opt_p.add_argument("file_pos", metavar="file", nargs="?", default="", help="File path or -")
    tok_opt_p.add_argument("--file", dest="file_opt", default="", help="File path or - for stdin")
    tok_opt_p.add_argument("--text", default="", help="Inline terminal/log text to optimize")
    tok_opt_p.add_argument("--project", default=None, help="Optional project label for stats")
    _add_json_flag(tok_opt_p)

    tok_search_p = token_sub.add_parser("search", help="Read-only lexical search over workspace")
    tok_search_p.add_argument("--query", required=True, help="Search query terms")
    tok_search_p.add_argument("--workspace", default=None, help="Workspace path (defaults to CWD)")
    tok_search_p.add_argument("--project", default=None, help="Registered project ID")
    tok_search_p.add_argument(
        "--max-results", "--top", dest="max_results", type=int, default=8,
        help="Max results (1..30, default 8)",
    )
    tok_search_p.add_argument(
        "--max-chars", type=int, default=1800,
        help="Max characters per snippet (default 1800)",
    )
    tok_search_p.add_argument(
        "--glob", action="append", default=None,
        help="Include glob pattern (repeatable)",
    )
    _add_json_flag(tok_search_p)

    tok_mem_p = token_sub.add_parser("memory", help="Read local UTO project/session JSONL memory")
    tok_mem_p.add_argument("--project", default=None, help="Project name/ID (defaults to CWD)")
    tok_mem_p.add_argument(
        "--scope", choices=["project", "session", "all"], default="project",
        help="Memory scope (default: project)",
    )
    tok_mem_p.add_argument("--query", default="", help="Optional filter query")
    tok_mem_p.add_argument("--limit", type=int, default=10, help="Max items (1..50, default 10)")
    _add_json_flag(tok_mem_p)

    tok_stats_p = token_sub.add_parser("stats", help="Show local SQLite UTO token savings stats")
    tok_stats_p.add_argument("--days", type=int, default=30, help="Period in days (default: 30)")
    tok_stats_p.add_argument("--project", default="", help="Optional project filter")
    _add_json_flag(tok_stats_p)

    tok_inv_p = token_sub.add_parser("inventory", help="Rank token-heavy files in workspace")
    tok_inv_p.add_argument("--workspace", default=None, help="Workspace path (defaults to CWD)")
    tok_inv_p.add_argument("--project", default=None, help="Registered project ID")
    tok_inv_p.add_argument("--top", type=int, default=30, help="Top N files (1..200, default 30)")
    tok_inv_p.add_argument(
        "--glob", action="append", default=None,
        help="Include glob pattern (repeatable)",
    )
    _add_json_flag(tok_inv_p)

    tok_audit_p = token_sub.add_parser(
        "audit", help="Audit protected files, likely secrets, and oversized files",
    )
    tok_audit_p.add_argument("--workspace", default=None, help="Workspace path (defaults to CWD)")
    tok_audit_p.add_argument("--project", default=None, help="Registered project ID")
    _add_json_flag(tok_audit_p)

    tok_doc_p = token_sub.add_parser("doctor", help="Check UTO environment and companion tools")
    tok_doc_p.add_argument("--workspace", default=None, help="Optional workspace path to validate")
    _add_json_flag(tok_doc_p)

    adapter_p = sub.add_parser(
        "adapter",
        help="Universal Agent Adapter (UTO v1.3) — detect, generate, apply, rollback, status",
    )
    adapter_sub = adapter_p.add_subparsers(
        dest="adapter_command",
        required=True,
        parser_class=JsonArgumentParser,
    )

    ad_det_p = adapter_sub.add_parser(
        "detect", help="Detect Antigravity, Claude Code, and Codex",
    )
    _add_json_flag(ad_det_p)

    ad_gen_p = adapter_sub.add_parser(
        "generate", help="Generate separate MCP config fragments without editing IDE files",
    )
    ad_gen_p.add_argument("--output", default=None, help="Output directory for artifacts")
    ad_gen_p.add_argument("--workspace", default=None, help="Optional workspace root")
    ad_gen_p.add_argument("--uvx", action="store_true", help="Emit uvx --from ... arr-mcp entry")
    ad_gen_p.add_argument(
        "--server-name", default=agent_adapters.SERVER_NAME, help="MCP server key name",
    )
    _add_json_flag(ad_gen_p)

    ad_app_p = adapter_sub.add_parser(
        "apply",
        help="Safely merge MCP config into selected IDEs (requires --confirm or --dry-run)",
    )
    ad_app_p.add_argument("--workspace", default=None, help="Claude Code .mcp.json root")
    ad_app_p.add_argument(
        "--agent",
        choices=list(agent_adapters.SUPPORTED_AGENTS),
        action="append",
        default=None,
        help="Target agent(s) (repeatable)",
    )
    ad_app_p.add_argument("--confirm", action="store_true", help="Required to write config")
    ad_app_p.add_argument(
        "--dry-run", action="store_true", help="Preview apply without changing configs",
    )
    ad_app_p.add_argument("--uvx", action="store_true", help="Use uvx --from ... arr-mcp entry")
    ad_app_p.add_argument(
        "--server-name", default=agent_adapters.SERVER_NAME, help="MCP server key name",
    )
    _add_json_flag(ad_app_p)

    ad_rb_p = adapter_sub.add_parser(
        "rollback",
        help="Safely roll back UTO-managed MCP registrations (requires --confirm or --dry-run)",
    )
    ad_rb_p.add_argument("--workspace", default=None, help="Claude Code .mcp.json root")
    ad_rb_p.add_argument(
        "--agent",
        choices=list(agent_adapters.SUPPORTED_AGENTS),
        action="append",
        default=None,
        help="Target agent(s) (repeatable)",
    )
    ad_rb_p.add_argument("--confirm", action="store_true", help="Required to roll back configs")
    ad_rb_p.add_argument(
        "--dry-run", action="store_true", help="Preview rollback without changing configs",
    )
    ad_rb_p.add_argument(
        "--server-name", default=agent_adapters.SERVER_NAME, help="MCP server key name",
    )
    _add_json_flag(ad_rb_p)

    ad_st_p = adapter_sub.add_parser("status", help="Show detected agents and MCP runtime")
    ad_st_p.add_argument("--uvx", action="store_true", help="Inspect uvx command mode")
    _add_json_flag(ad_st_p)

    return parser


def _resolve_project(project_id: str | None) -> dict[str, Any]:
    if project_id is not None:
        clean_id = project_id.strip()
        if not clean_id:
            raise _ProjectUnresolvedError("Project ID cannot be empty.")
        return core.get_project(clean_id)
    found = core.find_project_by_path()
    if found is None:
        raise _ProjectUnresolvedError(
            "No registered project found for current working directory. "
            "Run 'ctxscribe register .' or pass --project <id>."
        )
    root = Path(found["root"]).expanduser().resolve()
    if not root.is_dir():
        raise core.ProjectNotFound(f"Registered project folder is missing: {root}")
    return found


def _handle_register(args: argparse.Namespace) -> dict[str, Any]:
    target = args.path_opt if args.path_opt is not None else (args.path_pos if args.path_pos is not None else ".")
    resolved_target = os.path.abspath(os.path.expanduser(target))
    no_scan = getattr(args, "no_scan", False)
    return core.auto_register_project(
        path=resolved_target,
        project_id=args.id,
        name=args.name,
        auto_scan=not no_scan,
    )


def _handle_list_projects(_args: argparse.Namespace) -> dict[str, Any]:
    items = []
    for project in core.get_projects():
        root = Path(project["root"]).expanduser()
        items.append({
            "id": project["id"],
            "name": project.get("name", project["id"]),
            "root": str(root),
            "enabled": project.get("enabled", True),
            "exists": root.is_dir(),
        })
    return {"registry": str(core.REGISTRY_PATH), "projects": items}


def _handle_list_modules(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return {"project_id": project["id"], "modules": core.get_modules(project)}


def _handle_classify(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.classify(project["id"], args.request, args.module, args.type)


def _handle_save(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    request_text = args.request.strip() or args.title
    criteria = parse_list_arg(args.criteria, allow_comma=False) or None
    related = parse_list_arg(args.related, allow_comma=True) or None
    return core.save_requirement(
        project_id=project["id"],
        request_text=request_text,
        ai_module=args.module,
        title=args.title,
        description=args.description,
        ai_type=args.type,
        acceptance_criteria=criteria,
        related_modules=related,
    )


def _handle_search(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.search_requirements(project["id"], args.query, limit=args.limit)


def _handle_scan(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.scan_project(project["id"], max_depth=args.max_depth, max_entries=args.max_entries)


def _handle_add_modules(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    root = Path(project["root"]).resolve()
    config_dir = root / core.CONFIG_NAME

    modules_file_arg = getattr(args, "modules_file", None)
    if modules_file_arg == "-":
        raw = sys.stdin.read()
    else:
        target_name = modules_file_arg if modules_file_arg else "new_modules.json"
        target_path = Path(target_name)

        if target_path.is_absolute():
            mf_path = target_path
        else:
            candidate_config = (
                config_dir / target_path.name
                if target_path.parent == Path(".")
                else config_dir / target_path
            )
            candidate_cwd = (Path.cwd() / target_path).resolve()
            candidate_root = (root / target_path).resolve()

            if candidate_config.is_file():
                mf_path = candidate_config
            elif candidate_cwd.is_file():
                mf_path = candidate_cwd
            elif candidate_root.is_file():
                mf_path = candidate_root
            else:
                mf_path = config_dir / target_path.name

        if not mf_path.is_file():
            raise core.RouterError(f"Modules file does not exist: {mf_path}")
        raw = mf_path.read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise core.RouterError(f"Invalid JSON in modules file: {exc}") from exc

    if isinstance(data, dict):
        modules = data.get("modules")
        if not isinstance(modules, list):
            raise core.RouterError("JSON object must contain a 'modules' array.")
    elif isinstance(data, list):
        modules = data
    else:
        raise core.RouterError("Modules file must contain a JSON object with 'modules' or a JSON array.")

    return core.add_modules(project["id"], modules, dry_run=args.dry_run)


def _handle_sync_status(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.get_sync_status(project["id"])


def _handle_sync_context(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    raw_targets = getattr(args, "targets", "AGENTS.md")
    targets = parse_list_arg(raw_targets, allow_comma=True)
    return core.sync_context(
        project["id"],
        targets=targets,
        inline=getattr(args, "inline", False),
        dry_run=getattr(args, "dry_run", False),
    )


def _handle_sync(args: argparse.Namespace) -> dict[str, Any]:
    cmd = getattr(args, "sync_command", None)
    if cmd == "status":
        return _handle_sync_status(args)
    if cmd == "context":
        return _handle_sync_context(args)
    raise core.RouterError(f"Unknown sync subcommand: {cmd}")


def _handle_export(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.export_requirements(
        project["id"],
        bundle=getattr(args, "bundle", True),
        output_path=getattr(args, "output", None),
        dry_run=getattr(args, "dry_run", False),
    )


def _handle_plan(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    if getattr(args, "all", False):
        return core.generate_all_analysis_plans(project["id"])
    if getattr(args, "module", None):
        return core.generate_or_update_analysis_plan(project["id"], args.module)
    raise core.RouterError("Must specify either --module <module_id> or --all.")


def _handle_governance(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    root = Path(project["root"]).resolve()
    modules = core.get_modules(project)
    cmd = args.gov_command

    if cmd == "init":
        dry_run = getattr(args, "dry_run", False)
        res = core.init_governance(
            project["id"],
            force=getattr(args, "force", False),
            dry_run=dry_run,
            all_modules=getattr(args, "all_modules", False),
        )
        if not dry_run and core.find_context_files(root, "AGENTS.md"):
            core.sync_context(project["id"])
        return res

    if cmd == "status":
        return core.get_governance_status(project["id"])

    if cmd == "add-rule":
        return gov_rules.add_rule(
            project,
            modules,
            module=args.module,
            title=args.title,
            description=args.description,
            constraints=args.constraints,
            priority=args.priority,
            category=args.category,
            status=args.status,
            protection=args.protection,
            dry_run=getattr(args, "dry_run", False),
        )

    if cmd == "pack":
        pcmd = args.pack_command
        if pcmd == "list":
            return {"project_id": project["id"], **gov_engine.list_packs_for_project(root)}
        if pcmd == "add":
            dry_run = getattr(args, "dry_run", False)
            res = gov_engine.pack_add(
                root,
                project["id"],
                modules,
                args.pack_id,
                dry_run=dry_run,
                overwrite_modified=getattr(args, "force", False),
                all_modules=getattr(args, "all_modules", False),
            )
            if not dry_run and (root / "AGENTS.md").is_file():
                core.sync_context(project["id"])
            return {"project_id": project["id"], **res}
        raise core.RouterError(f"Unknown governance pack subcommand: {pcmd}")

    if cmd == "sync":
        dry_run = getattr(args, "dry_run", False)
        sync_res = gov_engine.sync_packs(
            root,
            project["id"],
            modules,
            pack_id=getattr(args, "pack", None),
            dry_run=dry_run,
            all_modules=getattr(args, "all_modules", False),
        )
        sync_res["context_sync"] = core.sync_context(project["id"], dry_run=dry_run)
        return sync_res

    if cmd == "validate":
        return {
            "project_id": project["id"],
            **gov_engine.validate_all(
                root, modules,
                pack_id=getattr(args, "pack", None),
                all_modules=getattr(args, "all_modules", False),
            ),
        }

    raise core.RouterError(f"Unknown governance subcommand: {cmd}")


def _read_analysis_body(args: argparse.Namespace) -> str | None:
    if args.body is not None and args.body_file:
        raise ValueError("Use either --body or --body-file, not both.")
    if args.body is not None:
        return str(args.body)
    if not args.body_file:
        return None
    if args.body_file == "-":
        return sys.stdin.read()
    path = Path(args.body_file).expanduser()
    if token_optimizer.is_secret_file(path):
        raise ValueError("Refusing to read a secret file as the analysis body.")
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Cannot read --body-file: {exc}") from exc


def _read_text_arg(text: str | None, file: str | None, what: str) -> str | None:
    if text is not None and file:
        raise ValueError(f"Use either --text or --file for the {what}, not both.")
    if text is not None:
        return str(text)
    if not file:
        return None
    if file == "-":
        return sys.stdin.read()
    path = Path(file).expanduser()
    if token_optimizer.is_secret_file(path):
        raise ValueError(f"Refusing to read a secret file as the {what}.")
    try:
        return path.read_text(encoding="utf-8")
    except OSError as exc:
        raise ValueError(f"Cannot read --file: {exc}") from exc


def _handle_idea(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    cmd = args.idea_command
    if cmd == "add":
        return ideas.add_idea(
            project, module=args.module, title=args.title,
            body=_read_text_arg(args.text, args.file, "idea"), status=args.status,
        )
    if cmd == "list":
        return ideas.list_ideas(project, module=args.module, status=args.status, query=args.query)
    if cmd == "show":
        return ideas.show_idea(project, args.idea_id, full=args.full)
    if cmd == "update":
        return ideas.update_idea(project, args.idea_id, status=args.status, title=args.title, note=args.note)
    if cmd == "append":
        text = _read_text_arg(args.text, args.file, "text")
        return ideas.append_to_idea(project, args.idea_id, section=args.section, text=text or "")
    if cmd == "promote":
        return ideas.promote_idea(
            project, args.idea_id, title=args.title, req_type=args.type, criteria=args.criteria,
        )
    raise core.RouterError(f"Unknown idea subcommand: {cmd}")


def _handle_analysis(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    pid = project["id"]
    cmd = args.analysis_command
    if cmd == "find":
        return analysis.find_analysis(pid, args.query, args.module, args.limit)
    if cmd == "check":
        return analysis.check_analysis(pid, args.subject, args.module, args.online)
    if cmd == "save":
        return analysis.save_analysis(
            pid, args.module, args.subject, title=args.title, aliases=args.alias,
            sources=args.source, drop_sources=args.drop_source, body=_read_analysis_body(args),
            agent=args.agent, base_version=args.base_version, ttl_days=args.ttl_days,
            fetch_urls=args.fetch_urls,
        )
    if cmd == "list":
        return analysis.list_analyses(pid, args.module, args.check)
    if cmd == "index":
        return analysis.rebuild_index(pid)
    raise core.RouterError(f"Unknown analysis subcommand: {cmd}")


def _handle_index(args: argparse.Namespace) -> dict[str, Any]:
    project = _resolve_project(args.project)
    return core.ensure_requirements_meta_files(project["id"], create_if_missing=True)


def _handle_migrate(args: argparse.Namespace) -> dict[str, Any]:
    if args.project:
        root = Path(core.get_project(args.project)["root"])
    elif args.path:
        root = Path(os.path.abspath(os.path.expanduser(args.path)))
    else:
        root = Path.cwd()
    return migrate.run_migrate(root, dry_run=args.dry_run)


def _handle_upgrade(args: argparse.Namespace) -> dict[str, Any]:
    targets = parse_list_arg(getattr(args, "targets", ""), allow_comma=True)
    return upgrade.run_upgrade(
        project_id=args.project,
        targets=targets or None,
        global_skills=args.global_skills,
        inline=args.inline,
        source=args.source,
        skip_skills=args.skip_skills,
        skip_cli=args.skip_cli,
        skip_governance=args.skip_governance,
        skip_context=args.skip_context,
        dry_run=args.dry_run,
    )


def _resolve_workspace_arg(workspace: str | None, project_id: str | None) -> str:
    if workspace:
        return workspace
    if project_id is not None:
        return _resolve_project(project_id)["root"]
    return "."


def _read_text_or_file(file_arg: str, text_arg: str) -> str:
    if text_arg and file_arg:
        raise ValueError("Provide either --text or a file path, not both.")
    if not text_arg and not file_arg:
        raise ValueError("Provide --text or a file path.")
    if file_arg == "-":
        return sys.stdin.read()
    if file_arg:
        p = Path(file_arg).expanduser().resolve()
        if os.environ.get("UTO_WORKSPACES", "").strip():
            token_optimizer.safe_workspace(str(p.parent))
        if not p.is_file():
            raise ValueError(f"File does not exist: {p}")
        if token_optimizer.is_secret_file(p):
            raise PermissionError(f"Refusing to read likely secret file: {p.name}")
        if p.stat().st_size > token_optimizer.DEFAULT_TOKEN_BUDGET["max_estimate_file_bytes"]:
            raise ValueError("File exceeds 2 MB safety limit.")
        return p.read_text(encoding="utf-8", errors="replace")
    return text_arg


def _handle_token(args: argparse.Namespace) -> dict[str, Any]:
    cmd = args.token_command
    if cmd == "estimate":
        file_arg = getattr(args, "file_opt", "") or getattr(args, "file_pos", "") or ""
        text_arg = getattr(args, "text", "") or ""
        if file_arg and text_arg:
            raise ValueError("Provide exactly one of text or file_path.")
        if file_arg == "-":
            text_arg = sys.stdin.read()
            file_arg = ""
        return token_optimizer.estimate_input(text=text_arg, file_path=file_arg)

    if cmd == "optimize":
        file_arg = getattr(args, "file_opt", "") or getattr(args, "file_pos", "") or ""
        text_arg = getattr(args, "text", "") or ""
        content = _read_text_or_file(file_arg, text_arg)
        proj_label = args.project
        if proj_label is None:
            found = core.find_project_by_path()
            proj_label = found["id"] if found else ""
        optimized, metrics = token_optimizer.optimize_output(content, proj_label)
        return {"optimized_output": optimized, "metrics": metrics}

    if cmd == "search":
        ws = _resolve_workspace_arg(args.workspace, args.project)
        globs = parse_list_arg(args.glob, allow_comma=True) or None
        return token_optimizer.search_context(
            ws, args.query, args.max_results, args.max_chars, globs,
        )

    if cmd == "memory":
        proj = args.project
        if not proj:
            found = core.find_project_by_path()
            proj = found["id"] if found else Path.cwd().name
        return token_optimizer.get_memory(proj, args.scope, args.query, args.limit)

    if cmd == "stats":
        return token_optimizer.get_stats(days=args.days, project=args.project)

    if cmd == "inventory":
        ws = _resolve_workspace_arg(args.workspace, args.project)
        globs = parse_list_arg(args.glob, allow_comma=True) or None
        return token_optimizer.inventory_workspace(ws, top=args.top, include_globs=globs)

    if cmd == "audit":
        ws = _resolve_workspace_arg(args.workspace, args.project)
        return token_optimizer.audit_workspace(ws)

    if cmd == "doctor":
        return token_optimizer.doctor_check(workspace=args.workspace or "")

    raise core.RouterError(f"Unknown token subcommand: {cmd}")


def _handle_adapter(args: argparse.Namespace) -> dict[str, Any]:
    cmd = args.adapter_command
    if cmd == "detect":
        return {"agents": [asdict(a) for a in agent_adapters.detect_agents()]}
    if cmd == "generate":
        out_path = Path(args.output) if args.output else None
        ws_path = Path(args.workspace) if args.workspace else None
        return agent_adapters.build_artifacts(
            output_dir=out_path,
            workspace=ws_path,
            use_uvx=args.uvx,
            server_name=args.server_name,
        )
    if cmd == "apply":
        ws_path = Path(args.workspace) if args.workspace else None
        agents_set = set(args.agent) if args.agent else None
        return agent_adapters.apply_configs(
            workspace=ws_path,
            agents=agents_set,
            confirm=args.confirm,
            dry_run=args.dry_run,
            use_uvx=args.uvx,
            server_name=args.server_name,
        )
    if cmd == "rollback":
        ws_path = Path(args.workspace) if args.workspace else None
        agents_set = set(args.agent) if args.agent else None
        return agent_adapters.rollback_configs(
            workspace=ws_path,
            agents=agents_set,
            confirm=args.confirm,
            dry_run=args.dry_run,
            server_name=args.server_name,
        )
    if cmd == "status":
        return agent_adapters.adapter_status(use_uvx=args.uvx)

    raise core.RouterError(f"Unknown adapter subcommand: {cmd}")


_HANDLERS = {
    "register": _handle_register,
    "list-projects": _handle_list_projects,
    "list": _handle_list_projects,
    "list-modules": _handle_list_modules,
    "modules": _handle_list_modules,
    "classify": _handle_classify,
    "save": _handle_save,
    "search": _handle_search,
    "scan": _handle_scan,
    "add-modules": _handle_add_modules,
    "sync": _handle_sync,
    "export": _handle_export,
    "plan": _handle_plan,
    "governance": _handle_governance,
    "analysis": _handle_analysis,
    "idea": _handle_idea,
    "index": _handle_index,
    "upgrade": _handle_upgrade,
    "migrate": _handle_migrate,
    "token": _handle_token,
    "uto": _handle_token,
    "adapter": _handle_adapter,
}


def _error_code_for(exc: BaseException) -> str:
    for exc_type, code in _ERROR_CODES:
        if isinstance(exc, exc_type):
            return code
    return "ROUTER_ERROR"


def main(args: list[str] | None = None) -> int:
    """CLI entrypoint returning exit code 0 on success or 1 on error."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")

    parser = build_parser()
    try:
        parsed = parser.parse_args(args)
    except SystemExit as exc:
        if exc.code == 0:
            return 0
        return exc.code if isinstance(exc.code, int) else 1

    try:
        handler = _HANDLERS[parsed.command]
        result = handler(parsed)
    except (core.RouterError, PermissionError, ValueError) as exc:
        _emit(cli_envelope(False, code=_error_code_for(exc), message=str(exc)))
        return 1
    except Exception as exc:  # noqa: BLE001
        _emit(cli_envelope(False, code="ROUTER_ERROR", message=f"Unexpected error: {exc}"))
        return 1

    _emit(cli_envelope(True, data=result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
