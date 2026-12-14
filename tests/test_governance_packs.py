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
from ctxscribe.governance import engine


class GovernancePacksTestCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp_path = Path(self._tmp.name)
        self.app_home = self.tmp_path / "arr_home"
        self.registry_path = self.app_home / "projects.json"
        self.project_dir = self.tmp_path / "crm-pack-test"
        self.project_dir.mkdir(parents=True, exist_ok=True)
        self._orig_cwd = Path.cwd()

        self._patches = [
            mock.patch.object(core, "APP_HOME", self.app_home),
            mock.patch.object(core, "REGISTRY_PATH", self.registry_path),
        ]
        for p in self._patches:
            p.start()
        core.register_project("crm-pack-test", "CRM Pack Test", str(self.project_dir))

    def tearDown(self) -> None:
        os.chdir(self._orig_cwd)
        for p in reversed(self._patches):
            p.stop()
        self._tmp.cleanup()

    def run_cli(self, argv: list[str], cwd: Path | None = None) -> tuple[int, dict, str]:
        if cwd is not None:
            os.chdir(cwd)
        stdout = io.StringIO()
        stderr = io.StringIO()
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
            rc = cli.main(argv)
        payload = json.loads(stdout.getvalue().strip())
        return rc, payload, stderr.getvalue()

    def test_init_dry_run_and_idempotency(self) -> None:
        gov_dir = self.project_dir / ".ctxscribe" / "governance"

        rc_dry, dry_p, _ = self.run_cli(
            ["governance", "init", "--dry-run"], cwd=self.project_dir,
        )
        self.assertEqual(rc_dry, 0)
        self.assertTrue(dry_p["success"])
        self.assertEqual(dry_p["data"]["status"], "dry_run")
        self.assertTrue(dry_p["data"]["dry_run"])
        self.assertFalse(gov_dir.exists())
        self.assertGreater(len(dry_p["data"]["base"]["created"]), 0)

        rc1, p1, _ = self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.assertEqual(rc1, 0)
        self.assertEqual(p1["data"]["status"], "initialized")
        self.assertTrue((gov_dir / "AGENTS.md").is_file())
        self.assertTrue((gov_dir / "governance.json").is_file())
        self.assertTrue((gov_dir / ".ai" / "common" / "GUARDRAILS.md").is_file())
        self.assertFalse((gov_dir / ".investigation").exists())
        self.assertFalse((gov_dir / ".sleuth").exists())

        # Second init is completely idempotent
        rc2, p2, _ = self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.assertEqual(rc2, 0)
        self.assertEqual(p2["data"]["status"], "already_initialized")
        self.assertEqual(p2["data"]["base"]["created"], [])
        self.assertEqual(p2["data"]["base"]["updated"], [])

    def test_pack_list_and_pack_add_investigation_domains(self) -> None:
        self.run_cli(["governance", "init"], cwd=self.project_dir)

        rc_list1, list1, _ = self.run_cli(["governance", "pack", "list"], cwd=self.project_dir)
        self.assertEqual(rc_list1, 0)
        by_id1 = {p["id"]: p for p in list1["data"]["available_packs"]}
        self.assertTrue(by_id1["_base"]["installed"])
        self.assertFalse(by_id1["investigation"]["installed"])

        # Dry-run pack add writes nothing
        rc_dry, dry_p, _ = self.run_cli(
            ["governance", "pack", "add", "investigation", "--dry-run"], cwd=self.project_dir,
        )
        self.assertEqual(rc_dry, 0)
        self.assertTrue(dry_p["data"]["dry_run"])
        inv_dir = self.project_dir / ".ctxscribe" / "governance" / ".investigation"
        self.assertFalse(inv_dir.exists())

        # Real pack add creates .investigation and one domain per module (including general)
        rc_add, add_p, _ = self.run_cli(
            ["governance", "pack", "add", "investigation", "--all-modules"], cwd=self.project_dir,
        )
        self.assertEqual(rc_add, 0)
        self.assertTrue(add_p["success"])
        self.assertFalse(add_p["data"]["dry_run"])
        self.assertTrue(inv_dir.is_dir())
        self.assertTrue((inv_dir / ".manifest.json").is_file())
        self.assertTrue((inv_dir / ".arr-lock.json").is_file())

        modules = core.get_modules(core.get_project("crm-pack-test"))
        self.assertIn("general", [m["id"] for m in modules])
        for mod in modules:
            dom = inv_dir / "domains" / mod["id"]
            self.assertTrue(dom.is_dir(), f"Missing domain dir for {mod['id']}")
            for fname in (
                "context.md",
                "entities.md",
                "metrics.md",
                "business-rules.md",
                "data-sources.md",
                "red-flags.md",
            ):
                self.assertTrue((dom / fname).is_file())

        manifest = json.loads((inv_dir / ".manifest.json").read_text(encoding="utf-8"))
        self.assertEqual(manifest["pack"], "investigation")
        self.assertIn("general-root-cause", manifest["workflows"])
        self.assertEqual(
            sorted(manifest["capabilities"].keys()),
            ["explore", "inquiry", "probe", "research", "sleuth"],
        )

        # Freshly installed investigation pack passes validate cleanly
        rc_val, val_p, _ = self.run_cli(
            ["governance", "validate", "--pack", "investigation"], cwd=self.project_dir,
        )
        self.assertEqual(rc_val, 0)
        self.assertTrue(val_p["data"]["ok"], val_p["data"]["issues"])
        self.assertEqual(val_p["data"]["error_count"], 0)
        self.assertEqual(val_p["data"]["warning_count"], 0)

        # pack list & status show investigation as installed
        rc_list2, list2, _ = self.run_cli(["governance", "pack", "list"], cwd=self.project_dir)
        self.assertEqual(rc_list2, 0)
        by_id2 = {p["id"]: p for p in list2["data"]["available_packs"]}
        self.assertTrue(by_id2["investigation"]["installed"])

    def test_seed_modification_protection_and_force_overwrite(self) -> None:
        self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.run_cli(
            ["governance", "pack", "add", "investigation", "--all-modules"], cwd=self.project_dir,
        )

        ctx_file = (
            self.project_dir / ".ctxscribe" / "governance"
            / ".investigation" / "domains" / "students" / "context.md"
        )
        ctx_file.write_text("# Custom Student Context\nUser notes preserved.\n", encoding="utf-8")

        rc_readd, readd_p, _ = self.run_cli(
            ["governance", "pack", "add", "investigation", "--all-modules"],
            cwd=self.project_dir,
        )
        self.assertEqual(rc_readd, 0)
        self.assertIn(
            ".ctxscribe/governance/.investigation/domains/students/context.md",
            readd_p["data"]["skipped_modified"],
        )
        self.assertIn("User notes preserved.", ctx_file.read_text(encoding="utf-8"))

        rc_st, st_p, _ = self.run_cli(["governance", "status"], cwd=self.project_dir)
        self.assertEqual(rc_st, 0)
        self.assertEqual(st_p["data"]["skipped_modified_count"], 1)

        # Explicit --force overwrites the modified seed file
        rc_force, force_p, _ = self.run_cli(
            ["governance", "pack", "add", "investigation", "--force", "--all-modules"],
            cwd=self.project_dir,
        )
        self.assertEqual(rc_force, 0)
        self.assertIn(
            ".ctxscribe/governance/.investigation/domains/students/context.md",
            force_p["data"]["updated"],
        )
        self.assertNotIn("User notes preserved.", ctx_file.read_text(encoding="utf-8"))

    def test_sync_adds_new_module_domain_and_updates_root_agents(self) -> None:
        self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.run_cli(
            ["governance", "pack", "add", "investigation", "--all-modules"], cwd=self.project_dir,
        )

        ctx_file = (
            self.project_dir / ".ctxscribe" / "governance"
            / ".investigation" / "domains" / "students" / "context.md"
        )
        ctx_file.write_text("# Student Custom\nKeep me.\n", encoding="utf-8")

        core.add_modules(
            "crm-pack-test",
            [
                {
                    "id": "branches",
                    "name": "Branches",
                    "file": ".ctxscribe/requirements/branches/branches-requirement.md",
                    "aliases": ["branch", "branches", "campus"],
                }
            ],
        )

        # Dry-run sync leaves branches domain uncreated
        rc_dry, _, _ = self.run_cli(
            ["governance", "sync", "--dry-run", "--all-modules"], cwd=self.project_dir,
        )
        self.assertEqual(rc_dry, 0)
        inv_dir = self.project_dir / ".ctxscribe" / "governance" / ".investigation"
        self.assertFalse((inv_dir / "domains" / "branches").exists())

        # Real sync creates branches domain, preserves custom file, and updates root AGENTS.md
        rc_sync, sync_p, _ = self.run_cli(
            ["governance", "sync", "--all-modules"], cwd=self.project_dir,
        )
        self.assertEqual(rc_sync, 0)
        self.assertTrue((inv_dir / "domains" / "branches" / "context.md").is_file())
        self.assertIn("Keep me.", ctx_file.read_text(encoding="utf-8"))

        self.assertFalse((inv_dir / "domains" / "_modules.md").exists())
        manifest = json.loads((inv_dir / ".manifest.json").read_text(encoding="utf-8"))
        self.assertIn("branches", manifest["domains"])

        gov_readme = (
            self.project_dir / ".ctxscribe" / "governance" / "README.md"
        ).read_text(encoding="utf-8")
        self.assertIn("<!-- arr-gov:begin packs -->", gov_readme)
        self.assertNotIn("<!-- arr:begin", gov_readme)
        self.assertIn("`investigation`", gov_readme)

        agents_md = (self.project_dir / ".agent" / "AGENTS.md").read_text(encoding="utf-8")
        self.assertIn("<!-- arr:begin v1 -->", agents_md)
        self.assertIn(".ctxscribe/governance/AGENTS.md", agents_md)
        self.assertIn("`investigation`", agents_md)
        self.assertIn("ctxscribe-investigation/", agents_md)
        self.assertLessEqual(sync_p["data"]["context_sync"]["block_bytes"], 2048)

    def test_validate_catches_errors_and_warnings(self) -> None:
        self.run_cli(["governance", "init"], cwd=self.project_dir)
        self.run_cli(
            ["governance", "pack", "add", "investigation", "--all-modules"], cwd=self.project_dir,
        )
        inv_dir = self.project_dir / ".ctxscribe" / "governance" / ".investigation"

        # Break workflow references + add broken relative link + traversal link
        bad_wf = inv_dir / "workflows" / "broken.md"
        bad_wf.write_text(
            "---\n"
            "name: broken\n"
            "description: Broken workflow\n"
            "triggers: [broken]\n"
            "inputs: [id]\n"
            "domains: [nonexistent-domain]\n"
            "capabilities: [nonexistent-cap]\n"
            "output: templates/does-not-exist.md\n"
            "---\n\n"
            "See [missing](missing-doc.md) and [outside](../../../../../../etc/passwd).\n",
            encoding="utf-8",
        )

        # Oversized doc & oversized AGENTS.md warnings
        (inv_dir / "domains" / "students" / "red-flags.md").write_text(
            "\n".join(f"- line {i}" for i in range(320)),
            encoding="utf-8",
        )
        (inv_dir / "AGENTS.md").write_text(
            "\n".join(f"line {i}" for i in range(70)),
            encoding="utf-8",
        )

        # Add new module without running sync -> missing domain warning
        core.add_modules(
            "crm-pack-test",
            [
                {
                    "id": "audits",
                    "name": "Audits",
                    "file": ".ctxscribe/requirements/audits/audits-requirement.md",
                    "aliases": ["audit"],
                }
            ],
        )

        rc_val, val_p, _ = self.run_cli(
            ["governance", "validate", "--pack", "investigation", "--all-modules"],
            cwd=self.project_dir,
        )
        self.assertEqual(rc_val, 0)
        self.assertFalse(val_p["data"]["ok"])
        msgs = [i["message"] for i in val_p["data"]["issues"]]
        self.assertTrue(any("Domain does not exist: nonexistent-domain" in m for m in msgs))
        self.assertTrue(any("Capability does not exist: nonexistent-cap" in m for m in msgs))
        self.assertTrue(any("Output template does not exist" in m for m in msgs))
        self.assertTrue(any("Broken relative link: missing-doc.md" in m for m in msgs))
        self.assertTrue(any("Link escapes project root" in m for m in msgs))
        self.assertTrue(any("Module 'audits' is missing a domain directory" in m for m in msgs))
        self.assertTrue(any("exceeds 300 lines" in m for m in msgs))
        self.assertTrue(any("AGENTS.md exceeds 60 lines" in m for m in msgs))

    def test_unsafe_module_id_and_unknown_pack(self) -> None:
        with self.assertRaises(core.UnsafePath):
            engine.plan_pack("investigation", "crm-pack-test", [{"id": "../../evil", "name": "E"}])

        rc_err, err_p, _ = self.run_cli(
            ["governance", "pack", "add", "unknown-pack"], cwd=self.project_dir,
        )
        self.assertEqual(rc_err, 1)
        self.assertFalse(err_p["success"])
        self.assertEqual(err_p["error"]["code"], "GOVERNANCE_PACK_NOT_FOUND")

    def test_builtin_pack_templates_conform_to_contract(self) -> None:
        self.assertTrue(
            (engine.PACKS_DIR / "_base" / "templates" / ".ai" / "common" / "GUARDRAILS.md").is_file()
        )
        self.assertTrue(
            (engine.PACKS_DIR / "investigation" / "templates" / "SKILL.md").is_file()
        )
        for md in engine.PACKS_DIR.rglob("*.md"):
            lines = md.read_text(encoding="utf-8").splitlines()
            if md.name == "AGENTS.md":
                self.assertLessEqual(len(lines), 60, f"{md} exceeds 60 lines")
            else:
                self.assertLessEqual(len(lines), 300, f"{md} exceeds 300 lines")


if __name__ == "__main__":
    unittest.main()
