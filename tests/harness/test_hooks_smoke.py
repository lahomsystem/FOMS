# smoke-select: repo-guard
"""Smoke tests for Claude hook wiring and the APP_OK import contract."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[2]
SETTINGS_JSON = REPO_ROOT / ".claude" / "settings.json"
HOOK_SCRIPT = re.compile(r"\$\{CLAUDE_PROJECT_DIR\}/(\.claude/hooks/[A-Za-z0-9_]+\.py)")


def _load_hook_scripts() -> list[str]:
    """Return repo-relative hook script paths wired in `.claude/settings.json`."""
    payload = json.loads(SETTINGS_JSON.read_text(encoding="utf-8"))
    scripts: list[str] = []
    for entries in payload["hooks"].values():
        for entry in entries:
            for hook in entry["hooks"]:
                match = HOOK_SCRIPT.search(hook["command"])
                assert match, f"hook command does not point at .claude/hooks: {hook['command']}"
                scripts.append(match.group(1))
    return scripts


def test_settings_hook_commands_reference_existing_scripts() -> None:
    """All wired hook commands should point to repo-local Python entrypoints.

    2026-11-30 걷어내기 3차에서 훅 파일을 지우며 배선도 같이 뺐다. 파일만 지우고 배선을
    남기면 세션마다 훅 오류가 뜬다 — 그 어긋남을 여기서 잡는다.
    """
    scripts = _load_hook_scripts()
    assert scripts

    for script_rel in scripts:
        assert (REPO_ROOT / script_rel).is_file(), f"Missing hook script: {script_rel}"


def test_app_import_emits_app_ok() -> None:
    """앱 import 확인 명령은 APP_OK 를 찍는다(smoke · CI 가 쓰는 표준 문자열)."""
    completed = subprocess.run(
        [sys.executable, "-c", 'import app; print("APP_OK")'],
        cwd=REPO_ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert completed.returncode == 0, completed.stderr
    assert "APP_OK" in completed.stdout
