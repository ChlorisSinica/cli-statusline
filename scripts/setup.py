#!/usr/bin/env python3
"""Install the statusline scripts kept in this repo.

    python scripts/setup.py            # Claude Code and agy
    python scripts/setup.py --claude   # Claude Code only
    python scripts/setup.py --agy      # agy (Antigravity CLI) only
    python scripts/setup.py -f         # also overwrite scripts edited in place

Each script is copied next to the tool's settings, and only the tool's
statusLine entry in its settings.json is touched: every other setting, and any
statusLine key added by hand, is kept.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CLAUDE_REFRESH_SECONDS = 60   # keeps reset countdowns moving while a session idles


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Install the Claude Code and agy statusline scripts.")
    parser.add_argument("--claude", action="store_true", help="Install the Claude Code statusline.")
    parser.add_argument("--agy", action="store_true", help="Install the agy (Antigravity CLI) statusline.")
    parser.add_argument("-f", "--force", action="store_true",
                        help="Overwrite an installed script that differs from the repo.")
    # Test-only overrides, hidden from --help.
    parser.add_argument("--claude-dir", help=argparse.SUPPRESS)
    parser.add_argument("--agy-dir", help=argparse.SUPPRESS)
    return parser.parse_args(argv)


def resolve_home_dir() -> Path:
    home = os.environ.get("HOME") or os.environ.get("USERPROFILE")
    return Path(home).expanduser().resolve() if home else Path.home().resolve()


def write_status(label: str, message: str) -> None:
    print(f"  {label:<5} {message}")


def read_json_file(path: Path) -> dict:
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def write_json_file(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")


def command_line(*parts: str | Path) -> str:
    # Both tools may run the command through Git Bash, which mangles unquoted
    # backslashes, so use forward slashes. Double quotes work in Git Bash,
    # cmd and PowerShell alike.
    words = []
    for part in parts:
        word = str(part).replace("\\", "/")
        words.append(f'"{word}"' if " " in word else word)
    return " ".join(words)


def same_text(a: Path, b: Path) -> bool:
    # A checkout with core.autocrlf may turn LF into CRLF; that is no edit.
    return a.read_bytes().replace(b"\r\n", b"\n") == b.read_bytes().replace(b"\r\n", b"\n")


def copy_script(source: Path, destination: Path, *, force: bool) -> bool:
    """Copy unless the installed copy was edited in place; False when refused."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists():
        if same_text(source, destination):
            write_status("SKIP", f"{destination} (up to date)")
            return True
        if not force:
            write_status("DIFF", f"{destination} differs from the repo; rerun with -f to overwrite it")
            return False
    shutil.copy2(source, destination)
    write_status("COPY", str(destination))
    return True


def merge_status_line(settings_path: Path, wanted: dict) -> None:
    settings = read_json_file(settings_path)
    current = settings.get("statusLine")
    desired = {**(current if isinstance(current, dict) else {}), **wanted}
    if current == desired:
        write_status("SKIP", f"statusLine in {settings_path} (already configured)")
        return
    settings["statusLine"] = desired
    write_json_file(settings_path, settings)
    write_status("SET", f"statusLine in {settings_path} -> {wanted['command']}")


def install_claude(claude_dir: Path, *, force: bool) -> bool:
    print("[claude-code]")
    destination = claude_dir / "statusline.py"
    copied = copy_script(REPO_ROOT / "claude-code" / "statusline.py", destination, force=force)
    merge_status_line(claude_dir / "settings.json", {
        "type": "command",
        "command": command_line(sys.executable, destination),
        "refreshInterval": CLAUDE_REFRESH_SECONDS,
    })
    print()
    return copied


def install_agy(agy_dir: Path, *, force: bool) -> bool:
    print("[agy]")
    destination = agy_dir / "statusline.mjs"
    copied = copy_script(REPO_ROOT / "agy" / "statusline.mjs", destination, force=force)
    merge_status_line(agy_dir / "settings.json", {
        "type": "command",
        "command": command_line("node", destination),
        "enabled": True,
        "stack_with_default": True,   # keep agy's own bar; the script adds its lines to it
    })
    print()
    return copied


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    home = resolve_home_dir()
    claude_dir = Path(args.claude_dir).expanduser().resolve() if args.claude_dir else home / ".claude"
    agy_dir = Path(args.agy_dir).expanduser().resolve() if args.agy_dir else home / ".gemini" / "antigravity-cli"
    both = not (args.claude or args.agy)

    ok = True
    try:
        if both or args.claude:
            ok &= install_claude(claude_dir, force=args.force)
        if both or args.agy:
            ok &= install_agy(agy_dir, force=args.force)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
