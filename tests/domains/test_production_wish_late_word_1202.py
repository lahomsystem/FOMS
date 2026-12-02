"""희망일 늦음 글에 '내일' 되살리기(사장님 2026-12-02 답 219, 글자 그대로 "희망일 늦음 글에 '내일' 되살리기").

답 200 에서 늦음 글의 날을 날짜 줄과 같은 "희망 12/3"으로 맞추면서 남은 날 말이 빠졌다
(옛: "늦음 — 내일 희망일, …" · "희망일 D-3" · "희망일 3일 지남" → 답 200: "늦음 — 희망 12/3, …").
시공일 주문 늦음 글과 같은 남은 날 말(오늘 · 내일 · D-n · n일 지남, 달력 날)을 '희망'과 날 사이에 다시 넣는다 —
"늦음 — 희망 내일 12/3, 아직 재단 단계" · "늦음 — 희망 3일 지남 11/29, …". 태블릿 날짜 줄 · PC 상태 칸이 같은 값이다.

대조군: 시공일 · 상차일 주문 늦음 글과 마우스 글("희망일까지 일하는 날 1일")은 그대로, 늦음 글 밖 "희망 12/3"(PC 시공일 칸 ·
작업 시트 · 인쇄지 · '남은 공정' — ``wish_text`` 를 남은 날 말 없이 부른 곳)도 그대로. 이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re

from foms.services.production.late_rule import production_late_view
from foms.services.production.ship_dates import wish_text
from tests.domains.test_production_home_ship_dates import PC, _cell
from tests.domains.test_production_polish_days_1201 import _iso, _login, _md, _order, _pane, _partner
from tests.domains.test_production_polish_days_1201 import _row as _day_row

D = datetime.date
WED = D(2026, 12, 2)  # 수요일 — 목 12/3 · 금 12/4 는 일하는 날
STEPS = [{"key": k, "label": l, "done": False} for k, l in (("cut", "재단"), ("edge", "엣지"), ("assemble", "조립"), ("inspect", "검수"))]


def _wish_row(day: D, stage: str = "제작 대기", kind: str = "희망일") -> dict:
    row = {"home_stage": stage, "home_view": "prod", "home_steps": STEPS, "home_has_run": stage != "제작 대기",
           "hold_active": False, "ship_days": [day], "ship_due": day, "ship_kind": kind}
    if kind == "희망일":
        row["ship_mark"] = {"k": "희망일", "md": f"{day.month}/{day.day}"}
    return row


def test_wish_late_line_has_day_word_again():
    """늦음 글 = "희망 <남은 날 말> <날>" — 옛 "희망 12/3"(남은 날 말 없음)."""
    assert production_late_view(_wish_row(D(2026, 12, 3)), WED)["line"] == "늦음 — 희망 내일 12/3, 아직 시작 전"
    assert production_late_view(_wish_row(WED), WED)["line"] == "늦음 — 희망 오늘 12/2, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 4)), WED)["line"] == "늦음 — 희망 D-2 12/4, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 3), "재단 중"), WED)["line"] == "늦음 — 희망 내일 12/3, 아직 재단 단계"
    past = production_late_view(_wish_row(D(2026, 11, 29), "재단 중"), WED)
    assert past["line"] == "늦음 — 희망 3일 지남 11/29, 아직 재단 단계"
    assert past["tip"] == "희망일 3일 지남"  # 마우스 글 그대로
    assert production_late_view(_wish_row(D(2026, 12, 3)), WED)["tip"] == "희망일까지 일하는 날 1일"
    assert wish_text({"k": "희망일", "md": "12/3"}, "내일") == "희망 내일 12/3"  # 남은 날 말은 늦음 글만 넘긴다
    assert wish_text({"k": "상차", "md": "12/3"}, "내일") == "" and wish_text(None, "내일") == ""


def test_control_build_and_load_lines_and_plain_wish_text_keep_words():
    """대조군: 시공일 · 상차일 주문 늦음 글은 지금 꼴 그대로, 남은 날 말 없이 부른 희망 글(날짜 줄 · 작업 시트 · 인쇄지)도 그대로."""
    assert production_late_view(_wish_row(D(2026, 12, 3), kind="시공"), WED)["line"] == "늦음 — 내일 시공, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 12, 4), kind="시공"), WED)["line"] == "늦음 — 시공 D-2, 아직 시작 전"
    assert production_late_view(_wish_row(D(2026, 11, 29), "재단 중", kind="상차"), WED)["line"] == "늦음 — 상차 3일 지남, 아직 재단 단계"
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
