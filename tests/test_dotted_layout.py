"""Dotted static names, the generated .ctxscribe/README.md, and moving old trees to them."""
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ctxscribe import cli, core, layout


def _undot(project: Path) -> None:
    """Turn a generated tree back into what 2.3.0 produced (undotted static names)."""
    cfg = project / ".ctxscribe"
    gov = cfg / "governance"
    for base, renames in [(gov / "business-rules", layout.BR_RENAMES)] + [
        (gov / d, r) for d, r in layout.PACK_RENAMES.items()
    ]:
        if not base.is_dir():
            continue
        for old, new in renames.items():
            if (base / new).exists():
                os.replace(base / new, base / old)
        lock = base / ".arr-lock.json"
        if base.name == ".investigation" and lock.is_file():
            data = json.loads(lock.read_text(encoding="utf-8"))
            fixed = {}
            for key, value in data.items():
                rel = key.split(".investigation/", 1)[1]
                head = rel.split("/", 1)[0]
                for old, new in renames.items():
                    if head == new:
                        key = key.replace(f".investigation/{new}", f".investigation/{old}", 1)
                fixed[key] = value
            lock.write_text(json.dumps(fixed, indent=2, sort_keys=True), encoding="utf-8")
    for md in (gov / "business-rules").glob("*.md"):
        text = md.read_text(encoding="utf-8")
        for name in ("GOVERNANCE", "RULE-CHANGE-POLICY", "RULE-PRIORITY"):
            text = text.replace(f".{name}.md", f"{name}.md")
        md.write_text(text, encoding="utf-8")
    (cfg / "README.md").unlink(missing_ok=True)


class DottedLayoutTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.project = tmp / "shop"
        self.project.mkdir()
        self._cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", tmp / "home"),
            mock.patch.object(core, "REGISTRY_PATH", tmp / "home" / "projects.json"),
            mock.patch.dict(os.environ, {"UTO_WORKSPACES": str(tmp)}, clear=False),
        ]
        for p in self._patches:
            p.start()
        self.cfg = self.project / ".ctxscribe"

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str]) -> tuple[int, dict]:
        os.chdir(self.project)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(argv)
        return rc, json.loads(out.getvalue().strip())

    def test_register_writes_readme_once(self) -> None:
        self.run_cli(["register", "."])
        readme = self.cfg / "README.md"
        text = readme.read_text(encoding="utf-8")
        self.assertIn("ctxscribe governance add-rule", text)
        self.assertIn("agent skills", text)
        self.assertIn("uv tool install", text)
        self.assertIn("npx skills add", text)
        self.assertIn("## 5. Ideas", text)
        self.assertIn("## 8. Token savings (skill `ctxscribe-token`)", text)
        self.assertIn("python -m ctxscribe", text)
        self.assertIn("leading `.`", text)
        readme.write_text("# mine\n", encoding="utf-8")
        self.run_cli(["register", "."])
        self.assertEqual(readme.read_text(encoding="utf-8"), "# mine\n")

    def test_readme_refreshes_only_unedited_older_copies(self) -> None:
        self.run_cli(["register", "."])
        readme = self.cfg / "README.md"
        readme.write_text("# edited by me\n", encoding="utf-8")
        self.assertFalse(layout.ensure_readme(self.cfg))
        self.assertEqual(readme.read_text(encoding="utf-8"), "# edited by me\n")
        # An earlier release's text is a generated copy: replaced by the current one.
        old = "# .ctxscribe\nold generated text\n"
        with mock.patch.object(layout, "PREVIOUS_README_HASHES", frozenset({layout.hashlib.sha256(old.encode()).hexdigest()})):
            readme.write_text(old, encoding="utf-8")
            self.assertTrue(layout.ensure_readme(self.cfg))
        self.assertEqual(readme.read_text(encoding="utf-8"), layout.README_TEXT)

    def test_every_readme_command_exists(self) -> None:
        """Each `ctxscribe ...` line in the README must resolve to a real subcommand."""
        checked = 0
        in_code = False
        for line in layout.README_TEXT.splitlines():
            if line.startswith("```"):
                in_code = not in_code
                continue
            if not (in_code and line.startswith("ctxscribe ")):
                continue
            words: list[str] = []
            for token in line.split("#")[0].split()[1:]:
                if token.startswith(("-", "<", '"', ".")):
                    break
                words.append(token)
            out = io.StringIO()
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
                try:
                    rc = cli.main([*words, "--help"])
                except SystemExit as exc:
                    rc = int(exc.code or 0)
            self.assertEqual(rc, 0, f"README command does not exist: ctxscribe {' '.join(words)}")
            checked += 1
        self.assertGreaterEqual(checked, 30)

    def test_generated_tree_uses_dotted_static_names(self) -> None:
        self.run_cli(["register", "."])
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        br = self.cfg / "governance" / "business-rules"
        inv = self.cfg / "governance" / ".investigation"
        for name in (".schemas", ".templates", ".GOVERNANCE.md", ".RULE-CHANGE-POLICY.md", ".RULE-PRIORITY.md"):
            self.assertTrue((br / name).exists(), name)
        for name in (".capabilities", ".templates", ".evals", ".methodology.md", ".manifest.json"):
            self.assertTrue((inv / name).exists(), name)
        for name in ("schemas", "templates", "GOVERNANCE.md", "RULE-PRIORITY.md"):
            self.assertFalse((br / name).exists(), name)
        for name in ("capabilities", "evals", "templates", "methodology.md", "manifest.json"):
            self.assertFalse((inv / name).exists(), name)
        for name in ("AGENTS.md", "README.md", "SKILL.md"):  # standard agent files keep their names
            self.assertTrue((inv / name).is_file(), name)
        _, validated = self.run_cli(["governance", "validate"])
        self.assertTrue(validated["data"]["ok"], validated)

    def test_migrate_moves_old_tree_and_keeps_files_pristine(self) -> None:
        self.run_cli(["register", "."])
        self.run_cli(["governance", "init"])
        self.run_cli(["governance", "pack", "add", "investigation"])
        _undot(self.project)
        self.assertTrue((self.cfg / "governance" / "business-rules" / "schemas").is_dir())

        rc, dry = self.run_cli(["migrate", "--dry-run"])
        self.assertEqual(rc, 0, dry)
        self.assertTrue(dry["data"]["dotted_layout"]["moved"])
        self.assertTrue((self.cfg / "governance" / "business-rules" / "schemas").is_dir())

        rc, done = self.run_cli(["migrate"])
        self.assertEqual(rc, 0, done)
        self.assertTrue(done["data"]["dotted_layout"]["moved"])
        self.assertTrue((self.cfg / "README.md").is_file())
        self.assertFalse((self.cfg / "governance" / "business-rules" / "schemas").exists())
        self.assertTrue((self.cfg / "governance" / ".investigation" / ".manifest.json").is_file())

        pack_readme = (self.cfg / "governance" / ".investigation" / "README.md").read_text(encoding="utf-8")
        self.assertIn("](.capabilities/README.md)", pack_readme)  # pristine seed re-linked by the sync
        br_readme = (self.cfg / "governance" / "business-rules" / "README.md").read_text(encoding="utf-8")
        self.assertNotIn("(GOVERNANCE.md)", br_readme)
        _, validated = self.run_cli(["governance", "validate"])
        self.assertTrue(validated["data"]["ok"], validated)
        _, status = self.run_cli(["governance", "status"])
        self.assertEqual(status["data"]["modified_files"], [])

        rc, again = self.run_cli(["migrate"])
        self.assertEqual(again["data"]["status"], "already_migrated")

    def test_conflict_is_reported_not_overwritten(self) -> None:
        self.run_cli(["register", "."])
        self.run_cli(["governance", "init"])
        br = self.cfg / "governance" / "business-rules"
        (br / "schemas").mkdir()
        (br / "schemas" / "mine.json").write_text("{}", encoding="utf-8")
        result = layout.dot_static_layout(self.cfg)
        self.assertEqual(len(result["conflicts"]), 1)
        self.assertTrue((br / "schemas" / "mine.json").is_file())
        self.assertTrue((br / ".schemas" / "business-rule.schema.json").is_file())


if __name__ == "__main__":
    unittest.main()


class SkillFilesTests(unittest.TestCase):
    SKILLS = ("ctxscribe-require", "ctxscribe-idea", "ctxscribe-rule", "ctxscribe-investigation", "ctxscribe-token")

    def test_each_skill_has_matching_frontmatter_and_is_installed_by_default(self) -> None:
        from pathlib import Path

        from ctxscribe import upgrade

        root = Path(__file__).resolve().parents[1] / "skills"
        self.assertEqual(set(upgrade.DEFAULT_SKILLS), set(self.SKILLS))
        for name in self.SKILLS:
            text = (root / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn(f"name: {name}\n", text)
            self.assertIn("description:", text)
        self.assertFalse((root / "arr-investigation").exists())


class ContextBlockTests(unittest.TestCase):
    def test_managed_block_points_agents_to_token_skill(self) -> None:
        from ctxscribe.context_sync import _render_context_block

        block = _render_context_block([{"id": "orders", "file": "x.md"}])
        self.assertIn("**Token savings:**", block)
        self.assertIn("ctxscribe-token", block)
        self.assertIn("Never compress", block)
