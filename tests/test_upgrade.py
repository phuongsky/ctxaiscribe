from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from ctxscribe import cli, core, upgrade


class UpgradeTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name).resolve()
        self.home_dir = self.tmp_path / "arr-home"
        self.project_dir = self.tmp_path / "demo-project"
        self.project_dir.mkdir(parents=True)
        self._orig_cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", self.home_dir),
            mock.patch.object(core, "REGISTRY_PATH", self.home_dir / "projects.json"),
        ]
        for p in self._patches:
            p.start()
        core.register_project("demo-project", "Demo Project", str(self.project_dir))
        core.init_governance("demo-project")

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def _run_cli(self, argv: list[str]) -> tuple[int, dict]:
        os.chdir(self.project_dir)
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            rc = cli.main(argv)
        return rc, json.loads(out.getvalue().strip())

    def test_dry_run_makes_no_writes_or_installer_calls(self) -> None:
        rc, payload = self._run_cli(["upgrade", "--dry-run"])
        self.assertEqual(rc, 0, payload)
        data = payload["data"]
        self.assertTrue(data["dry_run"])
        self.assertEqual(data["steps"]["skills"]["status"], "dry_run")
        self.assertEqual(data["steps"]["cli"]["status"], "dry_run")
        self.assertIn("-y", data["steps"]["skills"]["command"])
        self.assertIn(".agent/AGENTS.md", data["steps"]["context"]["targets_created"])
        self.assertFalse((self.project_dir / ".agent" / "AGENTS.md").exists())
        self.assertFalse((self.project_dir / ".claude" / "CLAUDE.md").exists())
        self.assertFalse((self.project_dir / ".gemini" / "GEMINI.md").exists())

    def test_skip_installers_syncs_governance_and_hidden_context_dirs(self) -> None:
        rc, payload = self._run_cli(["upgrade", "--skip-skills", "--skip-cli"])
        self.assertEqual(rc, 0, payload)
        steps = payload["data"]["steps"]
        self.assertEqual(steps["skills"]["status"], "skipped")
        self.assertEqual(steps["cli"]["status"], "skipped")
        self.assertEqual(steps["governance"]["status"], "synced")
        self.assertEqual(steps["context"]["status"], "synced")

        agents = self.project_dir / ".agent" / "AGENTS.md"
        claude = self.project_dir / ".claude" / "CLAUDE.md"
        gemini = self.project_dir / ".gemini" / "GEMINI.md"
        self.assertTrue(agents.is_file())
        self.assertTrue(claude.is_file())
        self.assertTrue(gemini.is_file())
        self.assertIn("@../.agent/AGENTS.md", claude.read_text(encoding="utf-8"))
        self.assertIn("@../.agent/AGENTS.md", gemini.read_text(encoding="utf-8"))

    def test_full_upgrade_invokes_expected_tools_in_order(self) -> None:
        calls: list[list[str]] = []

        def fake_which(name: str) -> str | None:
            return {"npx": "/usr/bin/npx", "uv": "/usr/bin/uv", "arr": "/usr/bin/arr"}.get(name)

        def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            if Path(cmd[0]).name == "arr":
                return subprocess.CompletedProcess(
                    cmd, 0, stdout=json.dumps({"success": True, "data": {"ok": True}, "error": None}),
                    stderr="",
                )
            return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

        with (
            mock.patch.object(upgrade.shutil, "which", side_effect=fake_which),
            mock.patch.object(upgrade.subprocess, "run", side_effect=fake_run),
        ):
            rc, payload = self._run_cli(["upgrade", "--global-skills"])

        self.assertEqual(rc, 0, payload)
        self.assertEqual(len(calls), 4)
        self.assertEqual(calls[0][:4], ["/usr/bin/npx", "skills", "add", upgrade.DEFAULT_REPO_SPEC])
        self.assertIn("-g", calls[0])
        for skill in ("ctxscribe-require", "ctxscribe-idea", "ctxscribe-rule", "ctxscribe-investigation", "ctxscribe-token"):
            self.assertIn(skill, calls[0])
        self.assertEqual(calls[1], ["/usr/bin/uv", "tool", "install", "--force", upgrade.DEFAULT_GIT_SOURCE])
        self.assertEqual(calls[2][:3], ["/usr/bin/arr", "governance", "sync"])
        self.assertEqual(calls[3][:3], ["/usr/bin/arr", "sync", "context"])
        self.assertIn("AGENTS.md,CLAUDE.md,GEMINI.md", calls[3])

    def test_local_source_adds_editable_flag(self) -> None:
        calls: list[list[str]] = []
        local_repo = self.tmp_path / "repo-src"
        local_repo.mkdir()

        def fake_which(name: str) -> str | None:
            return "/usr/bin/uv" if name == "uv" else None

        def fake_run(cmd: list[str], **_kwargs: object) -> subprocess.CompletedProcess[str]:
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, stdout="ok", stderr="")

        with (
            mock.patch.object(upgrade.shutil, "which", side_effect=fake_which),
            mock.patch.object(upgrade.subprocess, "run", side_effect=fake_run),
        ):
            rc, payload = self._run_cli(["upgrade", "--skip-skills", "--source", str(local_repo)])

        self.assertEqual(rc, 0, payload)
        self.assertEqual(
            calls[0],
            ["/usr/bin/uv", "tool", "install", "--force", "--editable", str(local_repo)],
        )

    def test_missing_npx_reports_actionable_error(self) -> None:
        with mock.patch.object(upgrade.shutil, "which", return_value=None):
            rc, payload = self._run_cli(["upgrade"])
        self.assertEqual(rc, 1)
        self.assertEqual(payload["error"]["code"], "ROUTER_ERROR")
        self.assertIn("--skip-skills", payload["error"]["message"])


if __name__ == "__main__":
    unittest.main()
