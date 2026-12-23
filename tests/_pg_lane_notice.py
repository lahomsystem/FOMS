"""이 PC 에서 데이터베이스 시험을 건너뛰었으면 pytest 끝에 몇 개인지 한 줄로 알린다.

설계서: docs/specs/2026-12-23-pc-github-tests_SPEC.md §2.1. ``tests/conftest.py`` 가 부른다. 하위 폴더 conftest 의
``pytest_terminal_summary`` 는 xdist 로 나눠 돌릴 때 총괄 프로세스에서 불리지 않는다. 건너뛴 까닭의 앞머리 글로
세므로 일꾼이 나눠 돌아도 총괄이 받은 결과만으로 셀 수 있다.
"""
from __future__ import annotations

import os
from collections.abc import Iterable
from typing import Any

UNUSABLE_SKIP = "시험용 PostgreSQL 서버를 쓸 수 없어 건너뜁니다"
OFF_SKIP = "FOMS_PG_LANE=off 라서 데이터베이스 시험을 건너뜁니다"
CI_SKIP = "FOMS_TEST_DATABASE_URL 이 없어 데이터베이스 시험을 건너뜁니다"


def skip_text(state: str, reason: str) -> str:
    """건너뛸 때 시험마다 적는 까닭."""
    if state == "off":
        return OFF_SKIP
    return CI_SKIP if state == "ci" else f"{UNUSABLE_SKIP}: {reason}"


def notice_lines(reasons: Iterable[str]) -> list[str]:
    """건너뛴 까닭들에서 데이터베이스 시험만 세어 알림 글을 만든다. 없으면 빈 목록."""
    reasons = list(reasons)
    unusable = sum(UNUSABLE_SKIP in reason for reason in reasons)
    turned_off = sum(OFF_SKIP in reason for reason in reasons)
    lines = []
    if unusable:
        lines.append(f"데이터베이스 시험 {unusable}개는 이 PC에서 돌리지 못했습니다. 올린 뒤 GitHub에서 확인합니다")
    if turned_off:
        lines.append(f"FOMS_PG_LANE=off로 꺼 두어 데이터베이스 시험 {turned_off}개를 건너뛰었습니다. 올린 뒤 GitHub에서 확인합니다")
    return lines


def terminal_summary(reporter: Any) -> None:
    """pytest 끝에 알림을 적는다. GitHub 에서는 적지 않는다."""
    if os.environ.get("CI", "").strip():
        return
    for line in notice_lines(str(report.longrepr) for report in reporter.stats.get("skipped", [])):
        reporter.write_line(line, yellow=True)
