"""희망일 늦음 글에 '내일' 되살리기(사장님 2026-12-02 답 219, 글자 그대로 "희망일 늦음 글에 '내일' 되살리기").

답 200 에서 늦음 글의 날을 날짜 줄과 같은 "희망 12/3"으로 맞추면서 남은 날 말이 빠졌다
(옛: "늦음 — 내일 희망일, …" · "희망일 D-3" · "희망일 3일 지남" → 답 200: "늦음 — 희망 12/3, …").
시공일 주문 늦음 글과 같은 남은 날 말(오늘 · 내일 · D-n · n일 지남, 달력 날)을 '희망'과 날 사이에 다시 넣는다 —
"늦음 — 희망 내일 12/3, 아직 재단 단계" · "늦음 — 희망 3일 지남 11/29, …". 태블릿 날짜 줄 · PC 상태 칸이 같은 값이다.

대조군: 시공일 · 상차일 주문 늦음 글과 마우스 글("희망일까지 일하는 날 1일")은 그대로, 늦음 글 밖 "희망 12/3"(PC 시공일 칸 ·
작업 시트 · 인쇄지 · '남은 공정' — ``wish_text`` 를 남은 날 말 없이 부른 곳)도 그대로. 이름은 지어낸 값이다.

지난 날은 날을 앞으로(사장님 2026-12-02 답 235 (가), 글자 그대로 "(가) 날을 앞으로" — 질문 창 설명 "늦음 — 희망 3일 지남 11/29" →
"늦음 — 희망 11/29, 3일 지남"): "늦음 — 희망 11/29, 3일 지남, 아직 재단 단계". 오늘 · 내일 · D-n 은 그대로("희망 내일 12/3").
"""
from __future__ import annotations

import datetime
import re

from foms.services.production.late_rule import production_late_view
from foms.services.production.part_constants import PRODUCTION_PART_DEFS
from foms.services.production.ship_dates import wish_text
from tests.domains.test_production_home_ship_dates import PC, _cell
from tests.domains.test_production_polish_days_1201 import _iso, _login, _md, _order, _pane, _partner
from tests.domains.test_production_polish_days_1201 import _row as _day_row
from tests.support import production_words_home as home_words
from tests.support.production_roles import FIRST_WORK, label

D = datetime.date
WED = D(2026, 12, 2)  # 수요일 — 목 12/3 · 금 12/4 는 일하는 날
STEPS = [{"key": k, "label": l, "done": False} for k, l in PRODUCTION_PART_DEFS]


def _wish_row(day: D, stage: str = home_words.STAGE_WAITING, kind: str = "희망일") -> dict:
    row = {"home_stage": stage, "home_view": "prod", "home_steps": STEPS, "home_has_run": stage != home_words.STAGE_WAITING,
           "hold_active": False, "ship_days": [day], "ship_due": day, "ship_kind": kind}
    if kind == "희망일":
        row["ship_mark"] = {"k": "희망일", "md": f"{day.month}/{day.day}"}
    return row


def test_wish_late_line_has_day_word_again():
    """늦음 글 = "희망 <남은 날 말> <날>" — 옛 "희망 12/3"(남은 날 말 없음)."""
    assert production_late_view(_wish_row(D(2026, 12, 3)), WED)["line"] == "늦음 — 희망 내일 12/3, 아직 시작 전"
    assert production_late_view(_wish_row(WED), WED)["line"] == "늦음 — 희망 오늘 12/2, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 4)), WED)["line"] == "늦음 — 희망 D-2 12/4, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 3), f"{label(FIRST_WORK)} 중"), WED)["line"] == f"늦음 — 희망 내일 12/3, 아직 {label(FIRST_WORK)} 단계"
    past = production_late_view(_wish_row(D(2026, 11, 29), f"{label(FIRST_WORK)} 중"), WED)
    assert past["line"] == f"늦음 — 희망 11/29, 3일 지남, 아직 {label(FIRST_WORK)} 단계"  # 답 235 (가) — 옛: "늦음 — 희망 3일 지남 11/29, 아직 재단 단계"
    assert past["tip"] == "희망일 3일 지남"  # 마우스 글 그대로
    assert production_late_view(_wish_row(D(2026, 12, 3)), WED)["tip"] == "희망일까지 일하는 날 1일"
    assert wish_text({"k": "희망일", "md": "12/3"}, "내일") == "희망 내일 12/3"  # 남은 날 말은 늦음 글만 넘긴다
    assert wish_text({"k": "상차", "md": "12/3"}, "내일") == "" and wish_text(None, "내일") == ""


def test_past_wish_late_line_puts_day_first_235():
    """답 235 (가) "날을 앞으로" — 지난 날만 "희망 11/29, 3일 지남". 어느 자리 글이 뒤에 붙어도 같은 꼴, 오늘 · 내일 · D-n 은 그대로."""
    assert wish_text({"k": "희망일", "md": "11/29"}, "3일 지남") == "희망 11/29, 3일 지남"  # 옛: "희망 3일 지남 11/29"
    assert production_late_view(_wish_row(D(2026, 11, 29)), WED)["line"] == "늦음 — 희망 11/29, 3일 지남, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 1), "보류"), WED)["line"] == f"늦음 — 희망 12/1, 1일 지남, 아직 {label(FIRST_WORK)}에서 보류"
    # 대조군 — 지나지 않은 날은 남은 날 말이 날 앞(답 219 그대로) · 지난 상차일 글도 그대로
    assert wish_text({"k": "희망일", "md": "12/2"}, "오늘") == "희망 오늘 12/2"
    assert wish_text({"k": "희망일", "md": "12/4"}, "D-2") == "희망 D-2 12/4"
    assert production_late_view(_wish_row(D(2026, 11, 29), f"{label(FIRST_WORK)} 중", kind="상차"), WED)["line"] == f"늦음 — 상차 3일 지남, 아직 {label(FIRST_WORK)} 단계"


def test_control_build_and_load_lines_and_plain_wish_text_keep_words():
    """대조군: 시공일 · 상차일 주문 늦음 글은 지금 꼴 그대로, 남은 날 말 없이 부른 희망 글(날짜 줄 · 작업 시트 · 인쇄지)도 그대로."""
    assert production_late_view(_wish_row(D(2026, 12, 3), kind="시공"), WED)["line"] == home_words.LATE_TOMORROW_NOT_STARTED
    assert production_late_view(_wish_row(D(2026, 12, 4), kind="시공"), WED)["line"] == "늦음 — 시공 D-2, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 11, 29), f"{label(FIRST_WORK)} 중", kind="상차"), WED)["line"] == f"늦음 — 상차 3일 지남, 아직 {label(FIRST_WORK)} 단계"
    assert wish_text({"k": "희망일", "md": "12/3"}) == "희망 12/3"
    assert wish_text({"k": "상차", "md": "12/3"}) == "" and wish_text(None) == ""


def test_wish_late_line_on_tablet_row_and_pc_status_cell(client):
    """태블릿 · 폰 날짜 줄과 PC 상태 칸이 같은 새 글 — PC ① 시공일 칸 "희망 12/3"은 그대로(남은 날 말은 늦음 글에만)."""
    _login(client, lead=True)
    oid = _order("협력내일가짜", None, partner_org_id=_partner(), wish=_iso(1))
    row = _day_row(_pane(client, _iso(1)), oid)
    late = re.search(r'<small class="is-(?:late|tight)">(.*?)</small>', row, re.S).group(1)
    assert late == f"늦음 — 희망 내일 {_md(1)}, 아직 시작&nbsp;전"  # 옛: "늦음 — 희망 12/3, 아직 시작&nbsp;전"
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    cell = _cell(_pane(client, _iso(1)), oid)
    assert f"<small>늦음 — 희망 내일 {_md(1)}, 아직 시작 전</small>" in cell
    assert cell.count("희망 내일") == 1 and f"희망 {_md(1)}" in cell  # ① 칸 날 글은 "희망 12/3" 그대로


def test_past_wish_late_line_on_tablet_row_and_pc_status_cell_235(client):
    """답 235 (가) — 희망일이 지난 협력사 주문('지난 7일' 장): 태블릿 날짜 줄 · PC 상태 칸이 같은 새 글 "희망 11/29, 3일 지남"."""
    _login(client, lead=True)
    oid = _order("협력지남가짜", None, partner_org_id=_partner(), wish=_iso(-3))
    row = _day_row(_pane(client, "recent"), oid)
    late = re.search(r'<small class="is-late">(.*?)</small>', row, re.S).group(1)
    assert late == f"늦음 — 희망 {_md(-3)}, 3일 지남, 아직 시작&nbsp;전"  # 옛: "늦음 — 희망 3일 지남 11/29, 아직 시작&nbsp;전"
    for k, v in PC.items():
        client.set_cookie(k, v, domain="localhost")
    cell = _cell(_pane(client, "recent"), oid)
    assert f"<small>늦음 — 희망 {_md(-3)}, 3일 지남, 아직 시작 전</small>" in cell
