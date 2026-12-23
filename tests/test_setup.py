from __future__ import annotations

import contextlib
import importlib.util
import io
import shutil
import sys
import unittest
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SCRIPT_PATH = REPO_ROOT / "scripts" / "setup.py"


def load_setup_module():
    spec = importlib.util.spec_from_file_location("setup_runner", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


class SetupTests(unittest.TestCase):
    def setUp(self) -> None:
        self.setup = load_setup_module()
        temp_root = REPO_ROOT / "tmp" / "test-setup"
        temp_root.mkdir(parents=True, exist_ok=True)
        self.case_root = temp_root / f"case-{uuid.uuid4().hex}"
        self.case_root.mkdir()
        self.claude_dir = self.case_root / ".claude"
        self.agy_dir = self.case_root / ".gemini" / "antigravity-cli"

    def tearDown(self) -> None:
        shutil.rmtree(self.case_root, ignore_errors=True)

    def run_setup(self, *flags: str) -> int:
        with contextlib.redirect_stdout(io.StringIO()):
            return self.setup.main([*flags, "--claude-dir", str(self.claude_dir), "--agy-dir", str(self.agy_dir)])

    def settings(self, directory: Path) -> dict:
        return self.setup.read_json_file(directory / "settings.json")

    def test_installs_both_statuslines_by_default(self) -> None:
        self.assertEqual(self.run_setup(), 0)

        claude_script = self.claude_dir / "statusline.py"
        agy_script = self.agy_dir / "statusline.mjs"
        self.assertEqual(claude_script.read_bytes(), (REPO_ROOT / "claude-code" / "statusline.py").read_bytes())
        self.assertEqual(agy_script.read_bytes(), (REPO_ROOT / "agy" / "statusline.mjs").read_bytes())

        claude_line = self.settings(self.claude_dir)["statusLine"]
        self.assertEqual(claude_line["type"], "command")
        self.assertIn(str(claude_script).replace("\\", "/"), claude_line["command"])
        self.assertIn(sys.executable.replace("\\", "/"), claude_line["command"])
        self.assertNotIn("\\", claude_line["command"])
        self.assertEqual(claude_line["refreshInterval"], self.setup.CLAUDE_REFRESH_SECONDS)

        agy_line = self.settings(self.agy_dir)["statusLine"]
        self.assertEqual(agy_line["command"], "node " + str(agy_script).replace("\\", "/"))
        self.assertTrue(agy_line["enabled"])
        self.assertTrue(agy_line["stack_with_default"])

    def test_target_flags_install_only_that_tool(self) -> None:
        self.assertEqual(self.run_setup("--agy"), 0)
        self.assertTrue((self.agy_dir / "statusline.mjs").is_file())
        self.assertFalse(self.claude_dir.exists())

        self.assertEqual(self.run_setup("--claude"), 0)
        self.assertTrue((self.claude_dir / "statusline.py").is_file())

    def test_keeps_other_settings_and_extra_statusline_keys(self) -> None:
        self.setup.write_json_file(self.claude_dir / "settings.json", {
            "model": "opus",
            "statusLine": {"type": "command", "command": "old", "padding": 2},
        })
        self.setup.write_json_file(self.agy_dir / "settings.json", {
            "colorScheme": "dark",
            "trustedWorkspaces": ["C:\\work"],
            "statusLine": {"command": "old", "enabled": False},
        })

        self.assertEqual(self.run_setup(), 0)

        claude = self.settings(self.claude_dir)
        self.assertEqual(claude["model"], "opus")
        self.assertEqual(claude["statusLine"]["padding"], 2)
        self.assertNotEqual(claude["statusLine"]["command"], "old")

        agy = self.settings(self.agy_dir)
        self.assertEqual(agy["colorScheme"], "dark")
        self.assertEqual(agy["trustedWorkspaces"], ["C:\\work"])
        self.assertTrue(agy["statusLine"]["enabled"])
        self.assertNotEqual(agy["statusLine"]["command"], "old")

    def test_rerun_changes_nothing(self) -> None:
        self.assertEqual(self.run_setup(), 0)
        before = {p: p.read_bytes() for p in self.case_root.rglob("*") if p.is_file()}
        self.assertEqual(self.run_setup(), 0)
        after = {p: p.read_bytes() for p in self.case_root.rglob("*") if p.is_file()}
        self.assertEqual(before, after)

    def test_edited_script_is_kept_unless_forced(self) -> None:
        installed = self.agy_dir / "statusline.mjs"
        installed.parent.mkdir(parents=True)
        installed.write_text("// edited in place\n", encoding="utf-8")

        self.assertEqual(self.run_setup("--agy"), 1)
        self.assertEqual(installed.read_text(encoding="utf-8"), "// edited in place\n")

        self.assertEqual(self.run_setup("--agy", "-f"), 0)
        self.assertEqual(installed.read_bytes(), (REPO_ROOT / "agy" / "statusline.mjs").read_bytes())

    def test_line_ending_difference_is_not_an_edit(self) -> None:
        installed = self.agy_dir / "statusline.mjs"
        installed.parent.mkdir(parents=True)
        repo_text = (REPO_ROOT / "agy" / "statusline.mjs").read_bytes().replace(b"\r\n", b"\n")
        installed.write_bytes(repo_text.replace(b"\n", b"\r\n"))

        self.assertEqual(self.run_setup("--agy"), 0)

    def test_command_line_quotes_paths_with_spaces(self) -> None:
        self.assertEqual(self.setup.command_line("node", "C:\\Program Files\\x.mjs"), 'node "C:/Program Files/x.mjs"')
        self.assertEqual(self.setup.command_line("node", "C:\\x\\y.mjs"), "node C:/x/y.mjs")


if __name__ == "__main__":
    unittest.main()
