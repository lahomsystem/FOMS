"""'바뀐 기록' 줄을 화면이 그리는 그대로 받아 본다 — 작업 시트와 PC 도면 목록 창이 같은 ``renderLog`` 를 쓴다."""

from __future__ import annotations

from tests.support.node_check_runners import ROOT, run_node_check

CHECK = ROOT / "tests/support/production_record_log_node_checks.js"
SHEET_PARTS = ROOT / "static/js/production/foms-production-sheet-parts.js"


def log_lines(items: list[dict], *lists: list[str]) -> list[str]:
    """서버가 준 바뀐 기록 ``items`` 를 화면 글 줄로 바꾼다.

    ``lists`` 는 지금 확정 도면 목록과 품목 취소로 빠진 도면 목록이다. 둘째를 빼면 그 자료를 안 넘기는 화면과 같다.
    """
    return run_node_check(CHECK, SHEET_PARTS, [], items=items, args=list(lists))
