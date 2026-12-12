"""tests/harness 공용 픽스처 — 훅 로그를 실 파일에서 격리한다(ablation v2 §5, 2026-09-10).

2026-09-09 감사: 실 `SHELL_GUARD_LOG.md` 300행 중 164행(55%)이 이 디렉토리의 테스트가
훅을 subprocess 로 돌리며 남긴 오염이었다. 모든 하네스 테스트는 `FOMS_HARNESS_LOG_DIR` 를
tmp 로 받는다 — 훅·공용 유틸이 이 env 를 존중하는지는 `test_harness_drift_guard.py` 가 본다.
"""
from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture(autouse=True)
def _isolate_harness_logs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """실 `docs/harness/logs` 대신 tmp 로그 디렉토리를 모든 테스트에 주입한다."""
    log_dir = tmp_path / "_harness_logs"
    log_dir.mkdir(exist_ok=True)
    monkeypatch.setenv("FOMS_HARNESS_LOG_DIR", str(log_dir))
    # 일 지키기 장부도 실제 docs/harness/runtime/tasks 대신 tmp 로(U20 에서 기존 훅에 장치가 붙었다).
    # 시험이 따로 값을 넣으면 그 값이 이긴다(monkeypatch.setenv 는 나중 것이 남는다).
    monkeypatch.setenv("FOMS_ORDER_TASKS_ROOT", str(tmp_path / "_order_tasks"))
    monkeypatch.setenv("FOMS_CLAUDE_PROJECTS_DIR", str(tmp_path / "_claude_projects"))
    # 창마다 장부 뿌리를 고정하는 핀도 tmp 로 — 시험을 돌리는 창의 창 번호로 실제 핀을 읽고 쓰지 않게(2026-12-12).
    monkeypatch.setenv("FOMS_ORDER_PIN_DIR", str(tmp_path / "_order_pins"))
    # 판정 호출 때의 작업 폴더 지문(`git add -A` · `write-tree`)이 시험을 돌리는 진짜 저장소를 재지 않게 끈다.
    # 지문 시험(`test_orderkeep_tree_print.py`)만 임시 저장소를 만들고 다시 켠다.
    monkeypatch.setenv("FOMS_ORDER_TREE_PRINT", "off")
    return log_dir
