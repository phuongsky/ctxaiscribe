"""Idea incubator: ``.ctxscribe/ideas/<module>/IDEA-<MODULE>-NNN-<slug>.md``.

Ideas are drafts, not requirements. They live outside ``requirements/`` (which automation follows),
may be long (solutions, wireframes, code sketches), and grow over time. Only ``promote`` turns an
idea into a short requirement, and records the link both ways.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import datetime
from pathlib import Path
from typing import Any

from ._fsutil import atomic_write_text
from .registry import CONFIG_NAME, RouterError, get_modules
from .requirements import save_requirement
from .rules import domain_code, yaml_scalar, yaml_unquote

IDEA_STATUSES = ("new", "exploring", "ready", "promoted", "parked", "dropped")
IDEAS_DIR = "ideas"

_MODULE_SLUG = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
_FRONT = re.compile(r"\A---\n(.*?)\n---\n?", re.DOTALL)
_SUMMARY_LIMIT = 500

IDEAS_README = """# Ideas

Drafts that are **not requirements**. Nothing here is implemented automatically.

- `ctxscribe idea add --module <module> --title "..."` starts an idea (the module may not exist yet).
- `ctxscribe idea append <id> --section Solution --file notes.md` grows it; long designs belong here.
- `ctxscribe idea promote <id>` writes a short requirement into `requirements/` and links back.

Statuses: `new`, `exploring`, `ready`, `promoted`, `parked`, `dropped`. See `_index.md` for the list.
"""

_SOLUTION_HINT = "_Proposals, wireframes, code sketches. Long content is welcome here._"

_TEMPLATE = """---
id: {id}
title: {title}
module: {module}
status: {status}
created: {today}
updated: {today}
promoted_to: none
---
# {id}: {raw_title}

## Idea
{idea}

## Solution
{solution_hint}

## Open questions
-

## Log
- {today} created (status: {status})
"""


def _today() -> str:
    return datetime.now().astimezone().strftime("%Y-%m-%d")


def _slug(text: str, limit: int = 40) -> str:
    text = text.replace("đ", "d").replace("Đ", "D")
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > limit:
        cut = slug[:limit]
        slug = cut.rsplit("-", 1)[0] if "-" in cut and slug[limit] != "-" else cut
    return slug.strip("-") or "idea"


def _ideas_root(project: dict[str, Any]) -> Path:
    return Path(project["root"]).resolve() / CONFIG_NAME / IDEAS_DIR


def _parse(path: Path) -> tuple[dict[str, str], str]:
    text = path.read_text(encoding="utf-8")
    match = _FRONT.match(text)
    meta: dict[str, str] = {}
    body = text
    if match:
        body = text[match.end():]
        for line in match.group(1).splitlines():
            key, sep, value = line.partition(":")
            if sep:
                meta[key.strip()] = yaml_unquote(value)
    return meta, body


def _set_meta(text: str, **changes: str) -> str:
    for key, value in changes.items():
        text, count = re.subn(rf"(?m)^{key}:.*$", f"{key}: {value}".replace("\\", "\\\\"), text, count=1)
        if not count:
            raise RouterError(f"Idea file has no '{key}' field; fix its front matter by hand")
    return text


def _section_bounds(text: str, name: str) -> tuple[int, int] | None:
    """Return (start_of_body, end_of_body) of ``## name`` or None."""
    heading = re.search(rf"(?im)^##[ \t]+{re.escape(name)}[ \t]*$", text)
    if not heading:
        return None
    start = heading.end() + 1
    nxt = re.search(r"(?m)^##[ \t]+\S", text[start:])
    return start, (start + nxt.start()) if nxt else len(text)


def _add_log(text: str, line: str) -> str:
    bounds = _section_bounds(text, "Log")
    entry = f"- {_today()} {line}"
    if bounds is None:
        return text.rstrip("\n") + f"\n\n## Log\n{entry}\n"
    _, end = bounds
    head = text[:end].rstrip("\n")
    return head + "\n" + entry + "\n" + (("\n" + text[end:]) if text[end:].strip() else "")


def _find(project: dict[str, Any], idea_id: str) -> Path:
    wanted = idea_id.strip().upper()
    if not wanted.startswith("IDEA-"):
        wanted = f"IDEA-{wanted}"
    root = _ideas_root(project)
    matches = [p for p in root.rglob("IDEA-*.md") if p.stem == wanted or p.stem.startswith(wanted + "-")]
    if not matches:
        raise RouterError(f"Idea {wanted} not found. Run `ctxscribe idea list`.")
    if len(matches) > 1:
        raise RouterError(f"Idea id {wanted} is ambiguous: {', '.join(p.name for p in matches)}")
    return matches[0]


def _entry(project: dict[str, Any], path: Path, registered: set[str]) -> dict[str, Any]:
    meta, _ = _parse(path)
    root = Path(project["root"]).resolve()
    module = meta.get("module", path.parent.name)
    return {
        "id": meta.get("id", path.stem),
        "title": meta.get("title", ""),
        "module": module,
        "module_registered": module.casefold() in registered,
        "status": meta.get("status", "new"),
        "updated": meta.get("updated", ""),
        "promoted_to": None if meta.get("promoted_to", "none") in ("none", "") else meta["promoted_to"],
        "file": path.relative_to(root).as_posix(),
    }


def _registered(project: dict[str, Any]) -> set[str]:
    return {str(m["id"]).casefold() for m in get_modules(project)}


def _all(project: dict[str, Any]) -> list[dict[str, Any]]:
    root = _ideas_root(project)
    if not root.is_dir():
        return []
    registered = _registered(project)
    return [_entry(project, p, registered) for p in sorted(root.rglob("IDEA-*.md"))]


def _write_index(project: dict[str, Any]) -> None:
    rows = _all(project)
    lines = [
        "# Ideas index",
        "",
        "_Generated by `ctxscribe idea`. Drafts, not requirements._",
        "",
        "| ID | Module | Status | Title | Updated |",
        "|---|---|---|---|---|",
    ]
    for r in rows:
        mod = r["module"] + ("" if r["module_registered"] else " (new)")
        link = f"[{r['id']}]({r['file'].split('/', 2)[2]})"
        lines.append(f"| {link} | {mod} | `{r['status']}` | {r['title'].replace('|', '/')} | {r['updated']} |")
    atomic_write_text(_ideas_root(project) / "_index.md", "\n".join(lines) + "\n")


def _check_status(status: str) -> str:
    if status not in IDEA_STATUSES:
        raise RouterError(f"Invalid status {status!r}. Use one of: {', '.join(IDEA_STATUSES)}")
    return status


def add_idea(
    project: dict[str, Any],
    *,
    module: str,
    title: str,
    body: str | None = None,
    status: str = "new",
) -> dict[str, Any]:
    """Create ``IDEA-<MODULE>-NNN-<slug>.md``. The module need not be registered yet."""
    title = " ".join(title.split())
    if len(title) < 3:
        raise RouterError("--title must be at least 3 characters")
    module_id = module.strip().casefold()
    if not _MODULE_SLUG.fullmatch(module_id):
        raise RouterError(f"Invalid module id {module!r}: use lowercase letters, digits and '-'")
    _check_status(status)

    root = _ideas_root(project)
    code = domain_code(module_id)
    pattern = re.compile(rf"IDEA-{re.escape(code)}-(\d{{3,}})(?:-|$)")
    highest = 0
    if root.is_dir():
        for path in root.rglob("IDEA-*.md"):
            m = pattern.match(path.stem)
            if m:
                highest = max(highest, int(m.group(1)))
    idea_id = f"IDEA-{code}-{highest + 1:03d}"
    today = _today()
    target = root / module_id / f"{idea_id}-{_slug(title)}.md"

    text = _TEMPLATE.format(
        id=idea_id, title=yaml_scalar(title), raw_title=title, module=module_id, status=status,
        today=today, idea="TODO: describe the idea in a few sentences.", solution_hint=_SOLUTION_HINT,
    )
    if body and body.strip():
        if re.search(r"(?m)^##[ \t]+\S", body):  # a full structured draft: keep its own sections
            head = text.split("\n## Idea", 1)[0]
            text = head + "\n" + body.strip() + "\n"
            if _section_bounds(text, "Log") is None:
                text += f"\n## Log\n- {today} created (status: {status})\n"
        else:
            text = text.replace("TODO: describe the idea in a few sentences.", body.strip(), 1)

    first = not (root / "README.md").exists()
    if first:
        atomic_write_text(root / "README.md", IDEAS_README)
    atomic_write_text(target, text)
    _write_index(project)
    registered = module_id in _registered(project)
    return {
        "idea_id": idea_id,
        "module": module_id,
        "module_registered": registered,
        "status": status,
        "file": target.relative_to(Path(project["root"]).resolve()).as_posix(),
        "next_steps": [
            f"Grow it: ctxscribe idea append {idea_id} --section Solution --file notes.md",
            f"Decide:  ctxscribe idea update {idea_id} --status ready",
            *(
                []
                if registered
                else [f"Module '{module_id}' is not registered yet: add it (ctxscribe add-modules) before promoting"]
            ),
            f"Promote: ctxscribe idea promote {idea_id}  (creates a short requirement)",
        ],
    }


def list_ideas(
    project: dict[str, Any],
    *,
    module: str | None = None,
    status: str | None = None,
    query: str | None = None,
) -> dict[str, Any]:
    rows = _all(project)
    if module:
        rows = [r for r in rows if r["module"] == module.strip().casefold()]
    if status:
        rows = [r for r in rows if r["status"] == _check_status(status)]
    if query:
        needle = query.casefold()
        root = Path(project["root"]).resolve()
        rows = [r for r in rows if needle in (root / r["file"]).read_text(encoding="utf-8").casefold()]
    return {"project_id": project["id"], "count": len(rows), "ideas": rows}


def show_idea(project: dict[str, Any], idea_id: str, *, full: bool = False) -> dict[str, Any]:
    path = _find(project, idea_id)
    _, body = _parse(path)
    outline = re.findall(r"(?m)^##[ \t]+(.+?)[ \t]*$", body)
    result = _entry(project, path, _registered(project))
    result.update({"lines": body.count("\n") + 1, "sections": outline})
    if full:
        result["content"] = path.read_text(encoding="utf-8")
    return result


def update_idea(
    project: dict[str, Any],
    idea_id: str,
    *,
    status: str | None = None,
    title: str | None = None,
    note: str | None = None,
) -> dict[str, Any]:
    if status is None and title is None and not note:
        raise RouterError("Nothing to update: pass --status, --title and/or --note")
    path = _find(project, idea_id)
    meta, _ = _parse(path)
    text = path.read_text(encoding="utf-8")
    changes: dict[str, str] = {"updated": _today()}
    logs: list[str] = []
    if status is not None:
        _check_status(status)
        if status != meta.get("status"):
            logs.append(f"status: {meta.get('status', '?')} -> {status}")
        changes["status"] = status
    if title is not None:
        title = " ".join(title.split())
        if len(title) < 3:
            raise RouterError("--title must be at least 3 characters")
        changes["title"] = yaml_scalar(title)
        heading = f"# {meta.get('id', '')}: {title}".replace("\\", "\\\\")
        text = re.sub(rf"(?m)^# {re.escape(meta.get('id', ''))}:.*$", heading, text, count=1)
        logs.append("title changed")
    text = _set_meta(text, **changes)
    if note:
        logs.append(" ".join(note.split()))
    for line in logs:
        text = _add_log(text, line)
    atomic_write_text(path, text)
    _write_index(project)
    return show_idea(project, idea_id)


def append_to_idea(project: dict[str, Any], idea_id: str, *, section: str, text: str) -> dict[str, Any]:
    """Add ``text`` at the end of ``## section`` (created before ``## Log`` when missing)."""
    section = " ".join(section.split())
    if not section or not text.strip():
        raise RouterError("Both --section and some text (--text/--file) are required")
    path = _find(project, idea_id)
    content = path.read_text(encoding="utf-8")
    block = text.strip("\n")
    bounds = _section_bounds(content, section)
    if bounds is None:
        log = re.search(r"(?im)^##[ \t]+Log[ \t]*$", content)
        new = f"## {section}\n{block}\n\n"
        if log is None:
            content = content.rstrip("\n") + "\n\n" + new.rstrip("\n") + "\n"
        else:
            content = content[: log.start()] + new + content[log.start():]
    else:
        start, end = bounds
        if content[start:end].strip() == _SOLUTION_HINT:  # first real content replaces the hint
            head = content[:start].rstrip("\n")
        else:
            head = content[:end].rstrip("\n")
        tail = content[end:]
        content = head + "\n\n" + block + "\n" + (("\n" + tail) if tail.strip() else "")
    content = _set_meta(content, updated=_today())
    content = _add_log(content, f"appended {len(block.splitlines())} line(s) to '{section}'")
    atomic_write_text(path, content)
    _write_index(project)
    return show_idea(project, idea_id)


def _summary(body: str) -> str:
    bounds = _section_bounds(body, "Idea")
    chunk = body[bounds[0]:bounds[1]] if bounds else body
    text = " ".join(chunk.split())
    if text.startswith("TODO"):
        return ""
    return text if len(text) <= _SUMMARY_LIMIT else text[: _SUMMARY_LIMIT - 1].rstrip() + "…"


def promote_idea(
    project: dict[str, Any],
    idea_id: str,
    *,
    title: str | None = None,
    req_type: str = "feature",
    criteria: list[str] | None = None,
) -> dict[str, Any]:
    """Write a short requirement for the idea (module must be registered) and link both ways."""
    path = _find(project, idea_id)
    meta, body = _parse(path)
    if meta.get("promoted_to", "none") not in ("none", ""):
        raise RouterError(f"{meta.get('id')} was already promoted to {meta['promoted_to']}")
    module = meta.get("module", path.parent.name)
    if module.casefold() not in _registered(project):
        raise RouterError(
            f"Module '{module}' is not registered. Add it first (ctxscribe add-modules), then promote."
        )
    req_title = " ".join((title or meta.get("title", "")).split())
    summary = _summary(body)
    rel = path.relative_to(Path(project["root"]).resolve()).as_posix()
    description = (summary + "\n\n" if summary else "") + f"Source idea: `{rel}` (design notes live there)."
    result = save_requirement(
        project["id"],
        request_text=req_title,
        ai_module=module,
        title=req_title,
        description=description,
        ai_type=req_type,
        acceptance_criteria=criteria or None,
    )
    if result.get("status") != "saved":
        return {"promoted": False, "idea_id": meta.get("id"), "requirement": result}
    req_id = str(result["requirement_id"])
    text = path.read_text(encoding="utf-8")
    text = _set_meta(text, status="promoted", promoted_to=req_id, updated=_today())
    text = _add_log(text, f"promoted to {req_id}")
    atomic_write_text(path, text)
    _write_index(project)
    return {"promoted": True, "idea_id": meta.get("id"), "requirement_id": req_id, "requirement": result}
