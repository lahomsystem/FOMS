"""늦음 글의 공정 이름 — "아직 재단 단계"(사장님 2026-12-02 답 199, 글자 그대로 "\"아직 재단 단계\" (Recommended)").

날짜 줄 아래 · PC 상태 칸 늦음 글이 "늦음 — 내일 시공, 아직 재단"처럼 공정 이름만 붙어 끊긴 말이었다 → 하는 중인 공정은 "아직 재단 단계"
(엣지 · 조립 · 검수도 같은 꼴). "아직 시작 전" · "…에서 보류" · "시작 전 보류" · "제작 완료 전"은 그대로.

되돌리면 실패: 공정 이름만("아직 재단") · 시작 전 · 보류 글에 '단계'가 붙음. 순수 함수 + 날짜 줄 한 번. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import pytest

from foms.services.production.late_rule import late_spot, production_late_view
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from foms.services.production.steps import PRODUCTION_FINISHED_STAGE
from tests.domains.test_production_late_rule import MON, _d, _row
from tests.domains.test_production_polish_days_1201 import _iso, _late, _login, _pane
from tests.domains.test_production_polish_days_1201 import _row as _day_row
from tests.support.production_orders import plain_order
from tests.support.production_roles import label


@pytest.mark.parametrize("part", PRODUCTION_PART_KEYS)
def test_working_step_reads_as_stage(part: str) -> None:
    stage, word = f"{label(part)} 중", f"{label(part)} 단계"
    assert late_spot(_row(stage, None, turn=part))[1] == word
    line = production_late_view(_row(stage, _d(23), turn=part), MON)["line"]
    assert line == f"늦음 — 오늘 시공, 아직 {word}"  # 옛: "… 아직 재단"


def test_control_not_started_held_and_finished_words_unchanged() -> None:
    """대조군: 시작 전 · 멈춘 공정 보류 · 회차 없는 보류 · 검수 완료는 지금 글 그대로('단계'를 안 붙인다)."""
    assert production_late_view(_row("제작 대기", _d(24), run=False), MON)["line"] == "늦음 — 내일 시공, 아직 시작 전"
    assert production_late_view(_row("보류", _d(24), turn="edge", hold=True), MON)["line"] == f"늦음 — 내일 시공, 아직 {label('edge')}에서 보류"
    assert late_spot(_row("보류", None, hold=True, run=False)) == ("ready", "시작 전 보류")
    assert production_late_view(_row(PRODUCTION_FINISHED_STAGE, _d(20), turn=None), MON)["line"] == "늦음 — 시공 3일 지남, 아직 제작 완료 전"


def test_date_row_shows_stage_word(client) -> None:
    """태블릿 날짜 줄 단계 칸 아래 작은 글(PC 줄과 같은 값)."""
    _login(client, lead=True)
    oid = plain_order(0, day=1, name="재단가짜").id  # 제작 시작 · 재단 전 = 재단 중
    assert _late(_day_row(_pane(client, _iso(1)), oid)) == f"늦음 — 내일 시공, 아직 {label('cut')}&nbsp;단계"  # 끝 '재단 단계'는 붙임 빈칸(답 242 (다))
