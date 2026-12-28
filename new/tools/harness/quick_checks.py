"""규칙 시험과 ruff 만 빨리 돌린다 — 앱을 켜지 않고 큰 시험 줄에도 서지 않는다(30초쯤).

pre_push_smoke.ps1 을 거치지 않는 올리기 길(push_own_session_commits.py)이 쓴다. 설계서
docs/specs/2026-12-23-push-faster-2_SPEC.md §3.3. 문서만 바뀌었으면 문서도 보는 규칙 시험만 돌고 ruff 는 건너뛴다.
"""
from __future__ import annotations

import os
import subprocess
import sys

SELECT = os.path.join("tools", "harness", "smoke_select.py")


def quick_checks(root: str) -> int:
    """root 의 커밋된 변경(origin/deploy 이후)을 본다. 0 = 통과, 1 = 걸림."""
    if not os.path.isfile(os.path.join(root, SELECT)):
        return 0  # 이 저장소 모양이 아니다(시험용 임시 저장소)
    env = {**os.environ, "FOMS_SMOKE_COMMITTED": "1", "PYTHONUTF8": "1"}
    listed = subprocess.run([sys.executable, SELECT, "--rule-first"], cwd=root, env=env, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if listed.returncode != 0:
        print(f"규칙 시험 목록을 못 얻어 올리지 않습니다.\n{listed.stderr}", file=sys.stderr)
        return 1
    lines = [line.strip() for line in listed.stdout.splitlines()]
    tests = [line for line in lines if line.startswith("tests/")]
    commands = []
    if tests:
        commands.append(["pytest", "-q", "-p", "no:playwright", "--noconftest", "-n", "2", "--dist", "loadfile", *tests])
    if not any(line.startswith("# docs-only") for line in lines):
        commands.append(["ruff", "check", "."])
    for command in commands:
        if subprocess.run([sys.executable, "-m", *command], cwd=root, env=env).returncode != 0:
            print(f"{command[0]} 에서 걸려 올리지 않습니다. 위에 나온 곳을 고친 뒤 다시 올리세요.", file=sys.stderr)
            return 1
    return 0
