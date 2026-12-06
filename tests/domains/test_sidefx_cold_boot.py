"""SIDEFX 시작 스크립트는 앱을 먼저 불러오지 않은 빈 파이썬에서도 떠야 한다.

2026-12-06 스테이징: 처리기 모듈이 ``erp_permissions`` → ``foms.web.auth`` 를 맨 먼저 끌어와 순환 불러오기로
SIDEFX 가 시작하자마자 죽었다. 다른 시험은 conftest 가 앱을 먼저 불러온 뒤 돌아 이 순서를 못 본다.
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_sidefx_script_imports_in_fresh_interpreter() -> None:
    env = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    proc = subprocess.run(
        [sys.executable, "tools/ops/run_domain_side_effect_outbox.py", "--help"],
        cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf-8", timeout=120,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
