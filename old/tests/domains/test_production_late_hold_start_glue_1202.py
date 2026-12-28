"""늦음 글 끝 "시작 전 보류"는 세 낱말을 통째로 붙여 꺾기(사장님 2026-12-02 답 251, 글자 그대로 "\"시작 전 보류\"를 통째로 붙이기 (Recommended)").

질문 창 설명: ""시작 전 보류"를 붙이고 나니 글자 100%에서 "아직 시작 / 전 보류"로 꺾입니다(고치기 전에는 "아직 시작 전 / 보류")." →
""아직 / 시작 전 보류"로 꺾입니다."

그래서 날짜 줄 상태 칸 늦음 글(``home_date_macros.fph_row`` — 태블릿 · 폰 같은 조각)의 끝 "시작 전 보류"는 세 낱말 사이를 모두 붙임
빈칸으로 — "아직 시작&nbsp;전&nbsp;보류"("아직"과 "시작" 사이만 보통 빈칸). 글자는 그대로. 시공 · 상차 · 희망일 꼴 모두 같은 조각이다.

대조군: "재단에서&nbsp;보류"(답 247 (나) 그대로) · "재단&nbsp;단계"(답 242 (다)) · "시작&nbsp;전"(D7 — 보류 아닌 제작 대기) ·
PC 상태 칸 글(붙임 없음) · 늦음 글 값 자체(``production_late_view`` — 글자 그대로). 이름은 모두 지어낸 값이다.

되돌리면 실패: "시작"과 "전" 사이가 보통 빈칸으로 돌아감("아직 시작 / 전 보류"로 꺾임) · 대조군 글이 바뀜.
"""
from __future__ import annotations

import re

from tests.domains.test_production_late_hold_glue_1202 import HOLD, _with_run
from tests.domains.test_production_late_step_glue_1202 import _running
from tests.domains.test_production_polish_days_1201 import _iso, _late, _login, _md, _order, _pane, _partner, _row
from tests.support import production_words_home as home_words
from tests.support.production_open_home import HOME
from tests.support.production_roles import FIRST_WORK, label

GLUED = "시작&nbsp;전&nbsp;보류"


def test_start_hold_is_glued_as_one_chunk(client):
    """시공일 꼴 — 내일 · D-3(빠듯) · 지난 시공일. 끝 세 낱말이 한 덩이, "아직" 뒤만 보통 빈칸."""
    _login(client, lead=True)
    tomorrow = _order("시작전보류가짜", _iso(1), production={"hold": HOLD})
    d3 = _order("시작전디삼가짜", _iso(3), production={"hold": HOLD})
    past = _order("지난시작전가짜", _iso(-3), production={"hold": HOLD})
    assert _late(_row(_pane(client, _iso(1)), tomorrow)) == f"늦음 — 내일 시공, 아직 {GLUED}"  # 옛: "… 아직 시작 전&nbsp;보류"
    d3_late = _late(_row(_pane(client, _iso(3)), d3))
    assert d3_late.endswith(f", 아직 {GLUED}") and d3_late.startswith(("늦음 — ", "빠듯 — "))
    assert _late(_row(_pane(client, "recent"), past)) == f"늦음 — 시공 3일 지남, 아직 {GLUED}"


def test_start_hold_glue_in_loading_and_wish_forms(client):
    """상차(지방) · 희망일(협력사, 시공일 미확정) 꼴 — 같은 조각이라 같은 붙임."""
    _login(client, lead=True)
    load = _order("상차시작전가짜", _iso(5), production={"hold": HOLD}, regional=True, loading=_iso(1))
    org = _partner()
    wish = _order("희망시작전가짜", None, production={"hold": HOLD}, partner_org_id=org, wish=_iso(1))
    wish_past = _order("희망지남시작전가짜", None, production={"hold": HOLD}, partner_org_id=org, wish=_iso(-3))
    tomorrow = _pane(client, _iso(1))
    assert _late(_row(tomorrow, load)) == f"늦음 — 내일 상차, 아직 {GLUED}"
    assert _late(_row(tomorrow, wish)) == f"늦음 — 희망 내일 {_md(1)}, 아직 {GLUED}"
    assert _late(_row(_pane(client, "recent"), wish_past)) == f"늦음 — 희망 {_md(-3)}, 3일 지남, 아직 {GLUED}"


def test_controls_other_tails_and_pc_unchanged(client):
    """대조군: 공정에서 보류 · 단계 · 제작 대기 '시작 전'은 지금 붙임 그대로, PC 상태 칸은 붙임 없이 보통 빈칸."""
    _login(client, lead=True)
    held = _with_run(_order("재단보류가짜", _iso(1), production={"hold": HOLD}))
    step = _running("단계가짜")
    wait = _order("대기가짜", _iso(1))
    start_hold = _order("피시시작전가짜", _iso(1), production={"hold": HOLD})
    pane = _pane(client, _iso(1))
    assert _late(_row(pane, held)) == f"늦음 — 내일 시공, 아직 {label(FIRST_WORK)}에서&nbsp;보류"
    assert _late(_row(pane, step)) == f"늦음 — 내일 시공, 아직 {label(FIRST_WORK)}&nbsp;단계"
    assert _late(_row(pane, wait)) == "늦음 — 내일 시공, 아직 시작&nbsp;전"
    client.set_cookie("foms_ptr", "fine")
    pc = client.get(f"{HOME}?day={_iso(1)}&view=day").get_data(as_text=True)
    row = pc.split(f'data-foms-home-dayrow="{start_hold}"', 1)[1].split('data-foms-home-dayrow="', 1)[0]
    assert re.search(rf"{home_words.LATE_TOMORROW_NOT_STARTED} 보류</small>", row)
    assert "&nbsp;보류" not in pc and "시작&nbsp;전" not in pc
