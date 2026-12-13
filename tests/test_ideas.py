"""``ctxscribe idea``: drafts live outside requirements/ until promoted."""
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

from ctxscribe import cli, core


class IdeaTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        tmp = Path(self._tmp.name)
        self.project = tmp / "crm"
        self.project.mkdir()
        self._cwd = Path.cwd()
        self._patches = [
            mock.patch.object(core, "APP_HOME", tmp / "home"),
            mock.patch.object(core, "REGISTRY_PATH", tmp / "home" / "projects.json"),
            mock.patch.dict(os.environ, {"UTO_WORKSPACES": str(tmp)}, clear=False),
        ]
        for p in self._patches:
            p.start()
        self.run_cli(["register", "."])
        self.ideas = self.project / ".ctxscribe" / "ideas"

    def tearDown(self) -> None:
        os.chdir(self._cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str], stdin: str | None = None) -> tuple[int, dict]:
        os.chdir(self.project)
        out = io.StringIO()
        with contextlib.ExitStack() as stack:
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
            if stdin is not None:
                stack.enter_context(mock.patch("sys.stdin", io.StringIO(stdin)))
            rc = cli.main(argv)
        return rc, json.loads(out.getvalue().strip())

    def add_module(self, module_id: str) -> None:
        batch = self.project / "mods.json"
        batch.write_text(
            json.dumps([{"id": module_id, "name": module_id.title(),
                         "file": f".ctxscribe/requirements/{module_id}/{module_id}-requirement.md",
                         "aliases": [module_id]}]),
            encoding="utf-8",
        )
        self.run_cli(["add-modules", "--modules-file", str(batch)])

    def test_idea_for_a_module_that_does_not_exist_yet(self) -> None:
        rc, res = self.run_cli(["idea", "add", "-m", "loyalty", "-t", "Tích điểm cho khách quay lại",
                                "--text", "Mỗi 10k VND được 1 điểm"])
        self.assertEqual(rc, 0, res)
        data = res["data"]
        self.assertEqual(data["idea_id"], "IDEA-LOYALTY-001")
        self.assertFalse(data["module_registered"])
        path = self.project / data["file"]
        self.assertEqual(path.parent, self.ideas / "loyalty")
        self.assertIn("tich-diem-cho-khach-quay-lai", path.name)
        text = path.read_text(encoding="utf-8")
        self.assertIn("Mỗi 10k VND được 1 điểm", text)
        self.assertTrue((self.ideas / "README.md").is_file())
        self.assertIn("IDEA-LOYALTY-001", (self.ideas / "_index.md").read_text(encoding="utf-8"))
        self.assertFalse((self.project / ".ctxscribe" / "requirements" / "loyalty").exists())

    def test_long_solution_grows_in_the_idea_not_in_requirements(self) -> None:
        self.run_cli(["idea", "add", "-m", "students", "-t", "Grid thêm nhiều học viên", "--text", "Cần grid"])
        long_solution = "### 1. Phương án\n" + "\n".join(f"- dòng {i}" for i in range(300))
        rc, res = self.run_cli(
            ["idea", "append", "IDEA-STUDENTS-001", "--section", "Solution", "--file", "-"], stdin=long_solution
        )
        self.assertEqual(rc, 0, res)
        self.assertIn("Solution", res["data"]["sections"])
        self.assertGreater(res["data"]["lines"], 300)
        content = next(self.ideas.rglob("IDEA-STUDENTS-001-*.md")).read_text(encoding="utf-8")
        self.assertIn("dòng 299", content)
        self.assertNotIn("Proposals, wireframes", content)  # the placeholder hint is replaced
        # a new section lands before the Log
        self.run_cli(["idea", "append", "STUDENTS-001", "--section", "Wireframe", "--text", "+--+"])
        content = next(self.ideas.rglob("IDEA-STUDENTS-001-*.md")).read_text(encoding="utf-8")
        self.assertLess(content.index("## Wireframe"), content.index("## Log"))
        self.assertFalse((self.project / ".ctxscribe" / "requirements" / "students").exists())

    def test_full_draft_with_own_sections_is_kept(self) -> None:
        draft = "## Idea\nBulk add.\n\n## Solution\nGrid.\n\n## Risks\nNone.\n"
        _, res = self.run_cli(["idea", "add", "-m", "students", "-t", "Bulk add", "--file", "-"], stdin=draft)
        text = (self.project / res["data"]["file"]).read_text(encoding="utf-8")
        self.assertIn("## Risks", text)
        self.assertIn("## Log", text)
        self.assertEqual(text.count("## Idea"), 1)

    def test_ids_increment_list_filters_and_update(self) -> None:
        self.run_cli(["idea", "add", "-m", "students", "-t", "First idea"])
        _, second = self.run_cli(["idea", "add", "-m", "students", "-t", "Second idea"])
        self.assertEqual(second["data"]["idea_id"], "IDEA-STUDENTS-002")
        self.run_cli(["idea", "add", "-m", "orders", "-t", "Other module idea"])
        rc, upd = self.run_cli(["idea", "update", "STUDENTS-002", "--status", "exploring", "--note", "try grid"])
        self.assertEqual(rc, 0, upd)
        _, listed = self.run_cli(["idea", "list", "--module", "students"])
        self.assertEqual(listed["data"]["count"], 2)
        _, exploring = self.run_cli(["idea", "list", "--status", "exploring"])
        self.assertEqual([i["id"] for i in exploring["data"]["ideas"]], ["IDEA-STUDENTS-002"])
        _, found = self.run_cli(["idea", "list", "--query", "try grid"])
        self.assertEqual(found["data"]["count"], 1)
        rc, _ = self.run_cli(["idea", "update", "STUDENTS-002"])
        self.assertEqual(rc, 1)
        rc, _ = self.run_cli(["idea", "show", "NOPE-001"])
        self.assertEqual(rc, 1)
        _, shown = self.run_cli(["idea", "show", "STUDENTS-002", "--full"])
        self.assertIn("status: exploring", shown["data"]["content"])
        self.assertIn("status: new -> exploring", shown["data"]["content"])

    def test_invalid_module_and_status_are_rejected(self) -> None:
        rc, _ = self.run_cli(["idea", "add", "-m", "Bad Module!", "-t", "Some idea"])
        self.assertEqual(rc, 1)
        rc, _ = self.run_cli(["idea", "add", "-m", "ok", "-t", "Some idea", "--status", "weird"])
        self.assertEqual(rc, 1)

    def test_promote_writes_a_short_requirement_and_links_back(self) -> None:
        # `loyalty` is not one of the default modules, so it must be added before promoting.
        self.run_cli(["idea", "add", "-m", "loyalty", "-t", "Tích điểm khách quay lại", "--text", "Cần tích điểm"])
        self.run_cli(["idea", "append", "LOYALTY-001", "--text", "\n".join(f"line {i}" for i in range(200))])
        rc, blocked = self.run_cli(["idea", "promote", "LOYALTY-001"])
        self.assertEqual(rc, 1)
        self.assertIn("not registered", blocked["error"]["message"])

        self.add_module("loyalty")
        rc, done = self.run_cli(["idea", "promote", "LOYALTY-001", "--criteria", "Điểm hiện ở màn thanh toán"])
        self.assertEqual(rc, 0, done)
        self.assertTrue(done["data"]["promoted"], done)
        req_id = done["data"]["requirement_id"]
        req_text = (self.project / ".ctxscribe/requirements/loyalty/loyalty-requirement.md").read_text(
            encoding="utf-8"
        )
        self.assertIn(req_id, req_text)
        self.assertIn("Source idea:", req_text)
        self.assertNotIn("line 199", req_text)  # the long solution stays in the idea
        _, shown = self.run_cli(["idea", "show", "LOYALTY-001"])
        self.assertEqual(shown["data"]["status"], "promoted")
        self.assertEqual(shown["data"]["promoted_to"], req_id)
        rc, again = self.run_cli(["idea", "promote", "LOYALTY-001"])
        self.assertEqual(rc, 1)
        self.assertIn("already promoted", again["error"]["message"])


if __name__ == "__main__":
    unittest.main()
