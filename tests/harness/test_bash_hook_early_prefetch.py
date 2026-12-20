"""셸 명령 앞뒤 훅이 `git status` 미리 띄우기를 처리기 모듈을 불러오기 전에 한 번만 하는지 지킨다(12-16 훅 빠르게 셋째).

명령줄로 돌 때 훅은 입력을 읽자마자 `order_hook.prefetch` 를 부르고, 무거운 모듈(판정 · 커밋 장부 · CI 감시)은
그 뒤에 불러온다 — 불러오는 동안 git 이 돈다. `main` 은 같은 일을 다시 하지 않는다. 가짜 `order_hook` 으로
부른 차례와 그때 불러와 있던 모듈만 본다(장부 · git 은 건드리지 않는다).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
HOOKS = ROOT / ".claude" / "hooks"

_RUNNER = r'''
import json, runpy, sys, types
hooks, script, out = sys.argv[1], sys.argv[2], sys.argv[3]
sys.path.insert(0, hooks)
seen = []
fake = types.ModuleType("order_hook")
def prefetch(name, payload):
    seen.append({"call": "prefetch", "name": name,
                 "loaded": sorted(m for m in ("shared_utils", "record_commit_ledger", "post_push_watch",
                                              "guard_policy") if m in sys.modules)})
fake.prefetch = prefetch
fake.attach = lambda name, payload, existing: (seen.append({"call": "attach"}), existing)[1]
fake.run = lambda name, payload: seen.append({"call": "run"})
fake.merge = lambda outputs: {}
sys.modules["order_hook"] = fake
sys.argv = [script]
try:
    runpy.run_path(script, run_name="__main__")
except SystemExit:
    pass
open(out, "w", encoding="utf-8").write(json.dumps(seen))
'''


@pytest.mark.parametrize(("script", "event", "heavy"), [
    ("guard_shell.py", "PreToolUse", ("shared_utils", "guard_policy")),
    ("post_bash.py", "PostToolUse", ("shared_utils", "record_commit_ledger", "post_push_watch")),
])
def test_prefetch_runs_once_before_heavy_imports(tmp_path, script, event, heavy):
    payload = {"session_id": "sess-early", "cwd": str(tmp_path), "tool_name": "Bash", "hook_event_name": event,
               "tool_input": {"command": "echo a > f"}, "tool_use_id": "toolu_early",
               "tool_response": {"stdout": "", "stderr": ""}}
    out = tmp_path / "seen.json"
    env = dict(os.environ, FOMS_ORDER_TASKS_ROOT=str(tmp_path / "tasks"),
               FOMS_ORDER_GATE_FILE=str(tmp_path / "gate.json"), FOMS_HARNESS_LOG_DIR=str(tmp_path / "logs"),
               CLAUDE_PROJECT_DIR=str(ROOT), PYTHONIOENCODING="utf-8")
    done = subprocess.run([sys.executable, "-c", _RUNNER, str(HOOKS), str(HOOKS / script), str(out)],
                          input=json.dumps(payload), text=True, encoding="utf-8", capture_output=True, env=env,
                          cwd=str(tmp_path), timeout=60)
    assert done.returncode == 0, done.stderr
    seen = json.loads(out.read_text(encoding="utf-8"))
    calls = [s["call"] for s in seen]
    assert calls.count("prefetch") == 1, seen
    first = seen[0]
    assert first["call"] == "prefetch" and not set(heavy) & set(first["loaded"]), seen
    assert calls[-1] == ("attach" if script == "guard_shell.py" else "run")  # 일 지키기 처리는 그대로 불린다
