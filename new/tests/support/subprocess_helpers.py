"""node · python 자식 프로세스로 돌리는 시험 도우미 — 본문이 같던 복사본을 한 곳으로 모았다."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MULTI_HOLDER_CHECK = _REPO_ROOT / "tests/support/production_multi_holder_node_checks.js"


def run_multi_holder_node_check(page: Path, want: dict) -> dict:
    node = shutil.which("node")
    assert node, "node must be on PATH for JS checks"
    proc = subprocess.run([node, str(_MULTI_HOLDER_CHECK), str(page), json.dumps(want, ensure_ascii=False)], capture_output=True, text=True,
                          encoding="utf-8", timeout=60, cwd=str(_REPO_ROOT))
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def run_review_expr(review: Path, expr: str, data: object = None):
    """``node -e`` 로 ``review`` 모듈을 불러 ``expr`` 결과를 JSON 으로 받는다."""
    script = (f"const r = require({json.dumps(str(review))});"
              f"const data = {json.dumps(data, ensure_ascii=False)};"
              f"process.stdout.write(JSON.stringify({expr}));")
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, encoding="utf-8", timeout=60,
                         check=True).stdout
    return json.loads(out)


def import_app_returncode(env_overrides: dict) -> subprocess.CompletedProcess:
    env = dict(os.environ)
    env.update(env_overrides)
    env["DATABASE_URL"] = "sqlite:///:memory:"
    env.setdefault("SECRET_KEY", "test-secret-key")
    return subprocess.run(
        [sys.executable, "-c", "import app"],
        env=env, cwd=str(_REPO_ROOT), capture_output=True, text=True, timeout=120,
    )
