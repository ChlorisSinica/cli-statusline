"""Render the statusline scripts with fixed input, isolated from the real home."""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
import unittest
import uuid
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
FIXTURES = REPO_ROOT / "tests" / "fixtures"
CLAUDE_SCRIPT = REPO_ROOT / "claude-code" / "statusline.py"
AGY_SCRIPT = REPO_ROOT / "agy" / "statusline.mjs"
ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")
FIXTURE_DIR = "C:/work/demo"   # the short fake working dir in both fixtures


def plain(text: str) -> str:
    return ANSI_RE.sub("", text)


def width(text: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in ("W", "F") else 1 for c in plain(text))


class IsolatedCase(unittest.TestCase):
    """A fake home and temp dir, plus a working dir outside any git repo."""

    def setUp(self) -> None:
        temp_root = REPO_ROOT / "tmp" / "test-statuslines"
        temp_root.mkdir(parents=True, exist_ok=True)
        self.case_root = temp_root / uuid.uuid4().hex[:8]
        self.home = self.case_root / "home"
        self.temp = self.case_root / "temp"
        self.work = self.case_root / "work"
        for d in (self.home, self.temp, self.work):
            d.mkdir(parents=True)

    def tearDown(self) -> None:
        shutil.rmtree(self.case_root, ignore_errors=True)

    def env(self, **extra: str) -> dict:
        env = {k: v for k, v in os.environ.items() if not k.startswith("CLAUDE")}
        env.update(HOME=str(self.home), USERPROFILE=str(self.home), TEMP=str(self.temp), TMP=str(self.temp),
                   TMPDIR=str(self.temp), GIT_CEILING_DIRECTORIES=str(self.case_root))
        env.update(extra)
        return env

    def run_script(self, command: list[str], stdin: bytes, **env: str) -> list[str]:
        result = subprocess.run(command, input=stdin, capture_output=True, env=self.env(**env), timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr.decode("utf-8", "replace"))
        return result.stdout.decode("utf-8").splitlines()


class ClaudeStatuslineTests(IsolatedCase):
    def payload(self, *, in_work_dir: bool = False) -> dict:
        data = json.loads((FIXTURES / "claude-input.json").read_text(encoding="utf-8"))
        soon = time.time() + 2 * 3600
        for window in data["rate_limits"].values():
            window["resets_at"] = soon
        data["prompt_cache"]["expires_at"] = soon
        if in_work_dir:
            data["cwd"] = str(self.work)
            data["workspace"].update(current_dir=str(self.work), project_dir=str(self.work))
        return data

    def render(self, payload: dict, **env: str) -> list[str]:
        env.setdefault("COLUMNS", "120")
        stdin = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        return self.run_script([sys.executable, str(CLAUDE_SCRIPT)], stdin, **env)

    def test_two_lines_right_aligned_to_the_terminal(self) -> None:
        line1, line2 = self.render(self.payload())
        self.assertIn("Opus 5.5 [xhigh] │ statusline の確認", plain(line1))
        self.assertTrue(plain(line1).endswith(FIXTURE_DIR))
        self.assertEqual(width(line1), 120 - 4)
        self.assertIn("29% (115k/1.0M)", plain(line2))
        self.assertIn("5h", plain(line2))
        self.assertIn("(1h59m)", plain(line2))
        self.assertIn("7d", plain(line2))
        self.assertIn("cache", plain(line2))

    def test_narrow_terminal_drops_token_count(self) -> None:
        lines = self.render(self.payload(), COLUMNS="45")
        self.assertEqual(len(lines), 3)   # the path moved to its own line
        self.assertNotIn("(115k/1.0M)", plain(lines[-1]))
        self.assertTrue(plain(lines[1]).endswith(FIXTURE_DIR))
        self.assertTrue(all(width(line) <= 45 - 4 for line in lines[:2]), lines)

    def test_effort_falls_back_to_environment(self) -> None:
        payload = self.payload()
        del payload["effort"]
        self.assertIn("Opus 5.5 [high]", plain(self.render(payload, CLAUDE_EFFORT="high")[0]))
        self.assertTrue(plain(self.render(payload)[0]).startswith("Opus 5.5 │"))

    def test_remote_control_badge(self) -> None:
        payload = self.payload()
        sessions = self.home / ".claude" / "sessions"
        sessions.mkdir(parents=True)
        record = {"pid": 4242, "sessionId": payload["session_id"]}
        (sessions / "4242.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertNotIn("remote", plain(self.render(payload, CLAUDE_PID="4242")[0]))

        record["bridgeSessionId"] = "session_test"
        (sessions / "4242.json").write_text(json.dumps(record), encoding="utf-8")
        self.assertIn("⇄ remote", plain(self.render(payload, CLAUDE_PID="4242")[0]))

    @unittest.skipUnless(shutil.which("git"), "git not installed")
    def test_git_branch_and_dirty_marker(self) -> None:
        subprocess.run(["git", "init", "-q", "-b", "demo", str(self.work)], check=True, env=self.env())
        (self.work / "new.txt").write_text("x", encoding="utf-8")
        line1 = self.render(self.payload(in_work_dir=True), COLUMNS="250")[0]
        self.assertIn("⎇ demo*", plain(line1))

    def test_minimal_input_before_first_response(self) -> None:
        payload = {"model": {"display_name": "Opus 5.5"}, "workspace": {"current_dir": FIXTURE_DIR},
                   "context_window": {"used_percentage": None}, "session_id": "t"}
        lines = self.render(payload)
        self.assertEqual(len(lines), 1)
        self.assertTrue(plain(lines[0]).startswith("Opus 5.5"))

    def test_debug_dump_only_with_flag(self) -> None:
        payload = self.payload()
        dump = self.temp / "claude-statusline" / f"{payload['session_id']}.input.json"
        self.render(payload)
        self.assertFalse(dump.exists())
        (self.home / ".claude").mkdir(parents=True, exist_ok=True)
        (self.home / ".claude" / "statusline-debug").write_text("", encoding="utf-8")
        self.render(payload)
        self.assertTrue(dump.exists())


@unittest.skipUnless(shutil.which("node"), "node not installed")
class AgyStatuslineTests(IsolatedCase):
    def render(self, stdin: bytes, **env: str) -> list[str]:
        return self.run_script(["node", str(AGY_SCRIPT)], stdin, **env)

    def test_two_lines_with_title_meters_and_badges(self) -> None:
        line1, line2 = self.render((FIXTURES / "agy-input.json").read_bytes())[:2]
        self.assertIn("Status line check", plain(line1))
        self.assertIn("2 artifacts", plain(line1))
        self.assertTrue(plain(line1).endswith(FIXTURE_DIR))
        self.assertEqual(width(line1), 120)   # terminal_width in the fixture
        for label in ("ctx", "5h", "7d"):
            self.assertIn(label, plain(line2))

    def test_remote_control_badge_from_environment(self) -> None:
        stdin = (FIXTURES / "agy-input.json").read_bytes()
        self.assertNotIn("remote", plain(self.render(stdin)[0]))
        line1 = self.render(stdin, AGY_RC="1")[0]
        self.assertTrue(plain(line1).endswith(FIXTURE_DIR + " ⇄remote"))
        self.assertEqual(width(line1), 120)

    def test_garbage_input_still_renders(self) -> None:
        self.assertIn("ctx", plain("\n".join(self.render(b"not json"))))


if __name__ == "__main__":
    unittest.main()
