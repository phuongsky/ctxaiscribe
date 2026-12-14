"""One-command upgrade pipeline: skills + CLI binary + governance sync + IDE context sync."""
from __future__ import annotations

import json
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

from . import core, migrate
from .governance import engine as gov_engine

DEFAULT_REPO_SPEC = "phuongsky/ctxaiscribe"
DEFAULT_GIT_SOURCE = f"git+https://github.com/{DEFAULT_REPO_SPEC}"
DEFAULT_SKILLS = (
    "ctxscribe-require",
    "ctxscribe-idea",
    "ctxscribe-rule",
    "ctxscribe-investigation",
    "ctxscribe-token",
)
DEFAULT_TARGETS = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")


def _format_cmd(cmd: list[str]) -> str:
    return " ".join(shlex.quote(part) for part in cmd)


def _run_subprocess(cmd: list[str], cwd: Path, timeout: int, label: str) -> str:
    proc = subprocess.run(
        cmd,
        cwd=cwd,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or f"exit code {proc.returncode}").strip()
        raise core.RouterError(f"{label} failed (exit {proc.returncode}): {detail}")
    return (proc.stdout or "").strip()


def _run_arr_subcommand(arr_bin: str, args: list[str], cwd: Path, label: str) -> dict[str, Any]:
    out = _run_subprocess([arr_bin, *args, "--json"], cwd=cwd, timeout=120, label=label)
    try:
        payload = json.loads(out.splitlines()[-1]) if out else {}
    except json.JSONDecodeError as exc:
        raise core.RouterError(f"{label} returned invalid JSON: {exc}") from exc
    if not isinstance(payload, dict) or not payload.get("success"):
        err = payload.get("error") if isinstance(payload, dict) else None
        msg = err.get("message") if isinstance(err, dict) else out
        raise core.RouterError(f"{label} failed: {msg}")
    data = payload.get("data")
    return data if isinstance(data, dict) else {}


def run_upgrade(
    *,
    project_id: str | None = None,
    targets: list[str] | None = None,
    global_skills: bool = False,
    inline: bool = False,
    source: str = DEFAULT_GIT_SOURCE,
    skip_skills: bool = False,
    skip_cli: bool = False,
    skip_governance: bool = False,
    skip_context: bool = False,
    dry_run: bool = False,
) -> dict[str, Any]:
    """Refresh skills, CLI binary, Governance Packs, and IDE context files in one command."""
    target_list = [t.strip() for t in (targets or list(DEFAULT_TARGETS)) if t.strip()]
    if not target_list:
        target_list = list(DEFAULT_TARGETS)

    project: dict[str, Any] | None
    auto_registered = False
    if project_id:
        project = core.get_project(project_id)
    else:
        project = core.find_project_by_path()
        if project is None and not dry_run and core.migration_needed(Path.cwd().resolve()):
            migrate.run_migrate(Path.cwd())
            project = core.find_project_by_path()
        if project is None and not dry_run and (not skip_governance or not skip_context):
            reg = core.auto_register_project(".", auto_scan=True)
            project = core.get_project(reg["project_id"])
            auto_registered = True

    root = Path(project["root"]).resolve() if project else Path.cwd().resolve()
    resolved_pid = project["id"] if project else core.slugify(root.name)
    steps: dict[str, Any] = {}

    # 1. Refresh Agent Skills via npx
    npx_args = [
        "skills", "add", DEFAULT_REPO_SPEC, "--skill", *DEFAULT_SKILLS,
        *(["-g"] if global_skills else []), "-y",
    ]
    if skip_skills:
        steps["skills"] = {"status": "skipped", "scope": "global" if global_skills else "local"}
    elif dry_run:
        steps["skills"] = {
            "status": "dry_run",
            "scope": "global" if global_skills else "local",
            "command": _format_cmd(["npx", *npx_args]),
        }
    else:
        npx_bin = shutil.which("npx")
        if not npx_bin:
            raise core.RouterError(
                "'npx' was not found on PATH. Install Node.js or re-run with --skip-skills."
            )
        _run_subprocess([npx_bin, *npx_args], cwd=root, timeout=180, label="Skill update")
        steps["skills"] = {
            "status": "updated",
            "scope": "global" if global_skills else "local",
            "skills": list(DEFAULT_SKILLS),
            "command": _format_cmd(["npx", *npx_args]),
        }

    # 2. Upgrade ctxscribe CLI & MCP binary via uv tool install --force
    source_path = Path(source).expanduser()
    is_local_dir = source_path.is_dir()
    resolved_source = str(source_path.resolve()) if is_local_dir else source
    uv_args = ["tool", "install", "--force", *(["--editable"] if is_local_dir else []), resolved_source]
    cli_upgraded = False
    if skip_cli:
        steps["cli"] = {"status": "skipped", "source": resolved_source}
    elif dry_run:
        steps["cli"] = {
            "status": "dry_run",
            "source": resolved_source,
            "command": _format_cmd(["uv", *uv_args]),
        }
    else:
        uv_bin = shutil.which("uv")
        if not uv_bin:
            raise core.RouterError(
                "'uv' was not found on PATH. Install uv or re-run with --skip-cli."
            )
        _run_subprocess([uv_bin, *uv_args], cwd=root, timeout=300, label="CLI upgrade")
        cli_upgraded = True
        steps["cli"] = {
            "status": "upgraded",
            "source": resolved_source,
            "command": _format_cmd(["uv", *uv_args]),
        }

    # Prefer invoking newly installed arr binary for steps 3 & 4 when CLI was upgraded.
    arr_bin = (
        (shutil.which("ctxscribe") or shutil.which("arr")) if (cli_upgraded and not dry_run) else None
    )

    # 2b. Move a pre-2.3 `.requirement-router/` directory to `.ctxscribe/` before touching it.
    migration_pending = False
    if project is not None and core.migration_needed(root):
        if dry_run:
            steps["migrate"] = migrate.run_migrate(root, dry_run=True)
            migration_pending = True
        elif arr_bin is not None:
            mig = _run_arr_subcommand(
                arr_bin, ["migrate", "--project", resolved_pid], cwd=root, label="Migration",
            )
            steps["migrate"] = {"via": arr_bin, **mig}
        else:
            steps["migrate"] = migrate.run_migrate(root)

    # 3. Sync installed Governance Packs (_base, .investigation)
    if skip_governance:
        steps["governance"] = {"status": "skipped"}
    elif arr_bin is not None:
        gov_res = _run_arr_subcommand(
            arr_bin, ["governance", "sync", "--project", resolved_pid], cwd=root,
            label="Governance sync",
        )
        steps["governance"] = {"status": "synced", "via": arr_bin, **gov_res}
    elif project is None or migration_pending:
        steps["governance"] = {
            "status": "dry_run" if dry_run else "skipped",
            "reason": "migration pending" if migration_pending else "workspace not yet registered",
        }
    else:
        modules = core.get_modules(project)
        gov_res = gov_engine.sync_packs(root, resolved_pid, modules, dry_run=dry_run)
        steps["governance"] = {
            "status": "dry_run" if dry_run else "synced",
            "synced_packs": gov_res["synced_packs"],
        }

    # 4. Sync IDE context files across codebase (.agent/.claude/.gemini)
    if skip_context:
        steps["context"] = {"status": "skipped"}
    elif arr_bin is not None:
        ctx_args = [
            "sync", "context", "--project", resolved_pid, "--targets", ",".join(target_list),
            *(["--inline"] if inline else []),
        ]
        ctx_res = _run_arr_subcommand(arr_bin, ctx_args, cwd=root, label="Context sync")
        steps["context"] = {"status": "synced", "via": arr_bin, **ctx_res}
    elif project is None or migration_pending:
        steps["context"] = {
            "status": "dry_run" if dry_run else "skipped",
            "targets": target_list,
            "reason": "migration pending" if migration_pending else "workspace not yet registered",
        }
    else:
        ctx_res = core.sync_context(
            resolved_pid, targets=target_list, inline=inline, dry_run=dry_run,
        )
        steps["context"] = {"status": "dry_run" if dry_run else "synced", **ctx_res}

    return {
        "project_id": resolved_pid,
        "root": str(root),
        "auto_registered": auto_registered,
        "dry_run": dry_run,
        "steps": steps,
    }
