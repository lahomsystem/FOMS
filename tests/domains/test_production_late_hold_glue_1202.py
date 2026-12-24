"""늦음 글 끝 낱말 "보류"도 붙여 꺾기(사장님 2026-12-02 답 247 (나), 글자 그대로 "(나) \"보류\"도 재 보고 붙이기").

질문 창 설명: ""…아직 재단에서 보류"처럼 끝 낱말이 "보류"인 늦음 글도 끝 줄에 한 낱말만 남을 수 있습니다(아직 재 보지 않음)." →
"화면에서 재서 홀로 남으면 같은 식으로 붙입니다."

잰 값(1280 태블릿 · 반장 · 고치기 전): 글자 100% 에서 "늦음 — 희망 내일 / 12/3, 아직 재단에서 / 보류" · "늦음 — 시공 3일 / 지남, 아직
재단에서 / 보류" · "… 아직 시작 전 / 보류", 130% 에서 "… / 아직 재단에서 / 보류" — "보류"만 홀로 남았다. 그래서 '단계'(답 242 (다))와
같은 붙임 빈칸으로 끝 낱말 "보류"를 앞 낱말과 붙인다 — "재단에서&nbsp;보류". 글자는 그대로(빈칸 하나만 붙임 빈칸).
끝이 "시작 전 보류"면 세 낱말을 통째로 붙인다 — "시작&nbsp;전&nbsp;보류"(답 251, test_production_late_hold_start_glue_1202).
날짜 줄 상태 칸(``home_date_macros.fph_row`` — 태블릿 · 폰 같은 조각)만 — 시공일 · 상차 · 희망일 꼴 모두 같은 조각이다.

대조군: "재단&nbsp;단계"(답 242 (다) 그대로) · "시작&nbsp;전"(D7 그대로) · PC 상태 칸 글(붙임 없음 — 1920 에서 한 줄) · 늦음 글 값 자체
(``production_late_view`` — 글자 그대로). 이름은 모두 지어낸 값이다.

되돌리면 실패: 끝 "에서 보류" · "전 보류" 사이가 보통 빈칸으로 돌아가거나, 대조군 글이 바뀜.
"""
from __future__ import annotations

import re

import pytest

from db import db_session
from foms.services.production.part_constants import PRODUCTION_PART_KEYS
from models import ProductionRun
from tests.domains.test_production_late_step_glue_1202 import _no_grade, _running
from tests.domains.test_production_polish_days_1201 import _iso, _late, _login, _md, _order, _pane, _partner, _row
from tests.support.production_open_home import HOME
from tests.support.production_roles import label

HOLD = {"active": True, "reason": "자재", "by_name": "반장가짜"}


@pytest.mark.parametrize("done, tail", [
    ((), f"늦음 — 내일 시공, 아직 {label('cut')}에서&nbsp;보류"),  # 옛: "… 아직 재단에서 보류"
    (("cut",), f"늦음 — 내일 시공, 아직 {label('assemble')}에서&nbsp;보류"),  # 엣지는 보기만이라 재단 다음은 곧바로 조립(2026-12-10)
    (("cut", "edge"), f"빠듯 — 내일 시공, 아직 {label('assemble')}에서&nbsp;보류"),
    (PRODUCTION_PART_KEYS[:-1], f"빠듯 — 내일 시공, 아직 {label('inspect')}에서&nbsp;보류"),
])
def test_hold_last_word_is_glued_to_the_step(client, done, tail):
    _login(client, lead=True)
    oid = _running("보류가짜", done, hold=HOLD)
    assert _no_grade(_late(_row(_pane(client, _iso(1)), oid))) == _no_grade(tail)  # 등급 낱말은 요일마다 다르다(_no_grade)


def test_hold_before_start_is_glued_too(client):
    """제작 회차 없는 보류 = "아직 시작 전 보류" — 세 낱말 통째로 붙임(답 251 — 답 247 (나) 때는 "시작 전&nbsp;보류")."""
    _login(client, lead=True)
    oid = _order("시작전보류가짜", _iso(1), production={"hold": HOLD})
    assert _late(_row(_pane(client, _iso(1)), oid)) == "늦음 — 내일 시공, 아직 시작&nbsp;전&nbsp;보류"


def _with_run(oid: int) -> int:
    """제작 회차를 붙인다(보류 글이 "시작 전 보류"가 아니라 "재단에서 보류"가 되게)."""
    db_session.add(ProductionRun(order_id=oid, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    return oid


def test_hold_glue_in_wish_loading_and_past_forms(client):
    """잰 꼴 셋 — 희망일(협력사, 시공일 미확정) · 상차(지방) · 지난 시공일. 날짜 줄 같은 조각이라 모두 같은 붙임."""
    _login(client, lead=True)
    wish = _with_run(_order("희망보류가짜", None, production={"hold": HOLD}, partner_org_id=_partner(), wish=_iso(1)))
    load = _with_run(_order("상차보류가짜", _iso(5), production={"hold": HOLD}, regional=True, loading=_iso(1)))
    past = _with_run(_order("지난보류가짜", _iso(-3), production={"hold": HOLD}))
    past_start = _order("지난시작전가짜", _iso(-3), production={"hold": HOLD})
    tomorrow = _pane(client, _iso(1))
    assert _late(_row(tomorrow, wish)) == f"늦음 — 희망 내일 {_md(1)}, 아직 {label('cut')}에서&nbsp;보류"
    assert _late(_row(tomorrow, load)) == f"늦음 — 내일 상차, 아직 {label('cut')}에서&nbsp;보류"
    recent = _pane(client, "recent")
    assert _late(_row(recent, past)) == f"늦음 — 시공 3일 지남, 아직 {label('cut')}에서&nbsp;보류"
    assert _late(_row(recent, past_start)) == "늦음 — 시공 3일 지남, 아직 시작&nbsp;전&nbsp;보류"  # 답 251


def test_controls_stage_and_single_char_and_pc_unchanged(client):
    """대조군: '단계'(답 242 (다)) · 한 글자 끝말(D7)은 그대로, PC 상태 칸은 붙임 없이 보통 빈칸(같은 값 · 다른 매크로)."""
    _login(client, lead=True)
    step = _running("단계가짜")
    wait = _order("대기가짜", _iso(1))
    held = _running("보류가짜", hold=HOLD)
    pane = _pane(client, _iso(1))
    assert _late(_row(pane, step)) == f"늦음 — 내일 시공, 아직 {label('cut')}&nbsp;단계"
    assert _late(_row(pane, wait)) == "늦음 — 내일 시공, 아직 시작&nbsp;전"
    client.set_cookie("foms_ptr", "fine")
    pc = client.get(f"{HOME}?day={_iso(1)}&view=day").get_data(as_text=True)
    row = pc.split(f'data-foms-home-dayrow="{held}"', 1)[1].split('data-foms-home-dayrow="', 1)[0]
    assert re.search(rf"늦음 — 내일 시공, 아직 {label('cut')}에서 보류</small>", row)
    assert "&nbsp;보류" not in pc
