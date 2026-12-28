"""늦음 글 끝 "재단 단계"는 붙여 꺾기(사장님 2026-12-02 답 242 (다), 글자 그대로 "(다) \"재단 단계\"를 붙여 꺾기").

선택지 설명: "태블릿 날짜 줄 상태 칸에서 "…아직 재단 / 단계"처럼 끝 줄에 "단계"만 홀로 남습니다." → ""재단 단계"가 갈라지지
않게 한 덩어리로 줄을 바꿉니다."

날짜 줄 상태 칸 아래 늦음 · 빠듯 글(``home_date_macros.fph_row`` — 태블릿 · 폰 같은 조각)은 끝 낱말이 한 글자면 앞 낱말과 붙인다(D7,
"시작&nbsp;전"). 끝 낱말이 '단계'(공정 이름 뒤 — ``late_rule.late_spot`` 의 "재단 단계" · "조립 단계" · "검수 단계" — 엣지는 보기만 하는 공정이라 늦음 글에 안 나온다, 2026-12-10)여도
같은 붙임 빈칸으로 붙인다. 글자는 그대로(빈칸 하나가 붙임 빈칸으로). 대조군: "아직 시작&nbsp;전"(D7 그대로). 이름은 모두 지어낸 값이다.
끝 낱말 '보류'("아직 재단에서&nbsp;보류")도 사장님 2026-12-02 답 247 (나)로 같이 붙인다 — ``test_production_late_hold_glue_1202``.

되돌리면 실패: 끝 "재단 단계" · "조립 단계" 사이가 보통 빈칸으로 돌아가거나, 대조군 글이 바뀜.
"""
from __future__ import annotations

import pytest

from db import db_session
from foms.services.production.part_constants import WORK_PART_KEYS
from models import ProductionRun
from tests.domains.test_production_polish_days_1201 import _iso, _late, _login, _order, _pane, _row
from tests.support.production_roles import BEFORE_LAST, label

STEPS = tuple((part, label(part)) for part in WORK_PART_KEYS)


def _running(name: str, done: tuple[str, ...] = (), hold: dict | None = None) -> int:
    """내일 시공 · 제작 회차가 있는 생산 주문(``done`` = 끝난 공정 칸)."""
    production = {"steps": [{"key": k, "label": lb, "done": k in done} for k, lb in STEPS]}
    if "edge" in done:  # 옛 자료 — 엣지 칸이 남아 있는 주문
        production["steps"].insert(1, {"key": "edge", "label": label("edge"), "done": True})
    if hold:
        production["hold"] = hold
    oid = _order(name, _iso(1), production=production)
    db_session.add(ProductionRun(order_id=oid, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return oid


def _no_grade(text: str) -> str:
    """맨 앞 등급 낱말(늦음 · 빠듯)을 뗀다 — 이 시험은 끝 낱말 붙임만 본다. 등급은 '내일'까지 남은 일하는 날로 정해져
    요일마다 다르다(금요일엔 내일이 토요일이라 조립 · 검수 단계도 '늦음' — 2026-12-04 금 smoke 가 넷에서 떨어졌다)."""
    assert text.startswith(("늦음 — ", "빠듯 — ")), text
    return text[2:]


@pytest.mark.parametrize("done, tail", [
    ((), f"늦음 — 내일 시공, 아직 {label('cut')}&nbsp;단계"),  # 옛: "… 아직 재단 단계"(130% 에서 "단계"만 다음 줄)
    (("cut",), f"빠듯 — 내일 시공, 아직 {label('assemble')}&nbsp;단계"),
    (BEFORE_LAST, f"빠듯 — 내일 시공, 아직 {label('inspect')}&nbsp;단계"),
    (("cut", "edge"), f"빠듯 — 내일 시공, 아직 {label('assemble')}&nbsp;단계"),  # 옛 엣지 칸이 켜져 있어도 늦음 글은 조립부터
])
def test_step_name_and_word_stage_are_glued(client, done, tail):
    _login(client, lead=True)
    oid = _running("공정가짜", done)
    assert _no_grade(_late(_row(_pane(client, _iso(1)), oid))) == _no_grade(tail)


def test_controls_other_last_words_unchanged(client):
    _login(client, lead=True)
    wait = _order("대기가짜", _iso(1))  # 제작 대기 — 한 글자 끝말은 D7 그대로
    held = _running("보류가짜", hold={"active": True, "reason": "자재", "by_name": "반장가짜"})  # 재단에서 멈춤
    pane = _pane(client, _iso(1))
    assert _late(_row(pane, wait)) == "늦음 — 내일 시공, 아직 시작&nbsp;전"
    assert _late(_row(pane, held)) == f"늦음 — 내일 시공, 아직 {label('cut')}에서&nbsp;보류"  # 답 247 (나) — 옛 "… 재단에서 보류"
