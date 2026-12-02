"""희망일로 놓인 협력사 주문의 옛 글 네 곳 — 같은 날을 어디서나 "희망 12/3"(사장님 2026-12-02 답 200, 글자 그대로 "넷 다 맞추기 (Recommended)").

날짜 줄 · 작업 시트 머리는 이미 "희망 12/3"(답 113). 남은 넷이 다른 글이었다:
* 작업 시트 주소 칸 작은 글 "실측 … · 시공 미정" → "실측 … · 희망 12/3".
* 인쇄지(작업지시서) 머리 "· 시공 미정" · '시공(상차)' 칸 "미정" → "희망 12/3".
* 늦음 글 "늦음 — 희망일 D-3, 아직 …" → "늦음 — 희망 12/3, 아직 …"(태블릿 날짜 줄 · PC 상태 칸 같은 값 — 답 219 에서
  남은 날 말을 되살려 "늦음 — 희망 내일 12/3, 아직 …").
* '남은 공정' 탭 줄 "시공 시공일 없음" · 곧 올 것 "시공일 없음" → "희망 12/3".
글은 답 113 의 것을 다시 쓴다 — 파이썬은 ``ship_dates.wish_text``(PC 칸 ``pc_due`` 도 이것), 템플릿은 ``fph_wish_md`` 하나.

대조군: 시공일이 확정된 협력사 주문 · 협력사 아닌 시공일 없는 주문은 지금 글 그대로("시공 12/5" · "시공 미정" · "시공일 없음").
이름은 지어낸 값이다.
"""
from __future__ import annotations

import datetime
import re

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.production.late_rule import production_late_view
from foms.services.production.ship_dates import wish_text
from models import ProductionRun
from tests.domains.test_production_polish_days_1201 import _iso, _login, _md, _order, _pane, _partner
from tests.domains.test_production_polish_days_1201 import _row as _day_row

STEPS = "/erp/production/home?tab=steps"


def _addr(html: str) -> str:
    return re.search(r'foms-prod-page__v--addr">.*?<small>(.*?)</small>', html, re.S).group(1)


def _print_head(html: str) -> tuple[str, str]:
    meta = re.search(r'<p class="foms-print__meta">(.*?)</p>', html, re.S).group(1)
    cell = re.search(r'<dt>시공\(상차\)</dt><dd>(.*?)</dd>', html, re.S).group(1)
    return meta, cell


def _qrow(html: str, oid: int) -> str:
    return html.split(f'data-foms-home-qrow="{oid}"', 1)[1].split('data-foms-home-qrow=', 1)[0]


def _prod(production: dict | None = None) -> dict:
    return production or {"steps": [{"key": k, "label": l, "done": False} for k, l in
                                    (("cut", "재단"), ("edge", "엣지"), ("assemble", "조립"), ("inspect", "검수"))]}


def test_wish_order_sheet_address_and_print_say_wish(client):
    _login(client, lead=True)
    oid = _order("협력희망가짜", None, partner_org_id=_partner(), wish=_iso(3))
    sheet = client.get(f"/erp/production/sheet/{oid}").get_data(as_text=True)
    assert f"· 희망 {_md(3)}" in _addr(sheet) and "시공 미정" not in _addr(sheet)  # 옛: "실측 - · 시공 미정"
    meta, cell = _print_head(client.get(f"/erp/production/print/{oid}").get_data(as_text=True))
    assert meta.endswith(f"· 희망 {_md(3)}") and cell == f"희망 {_md(3)}"  # 옛: "· 시공 미정" · "미정"


def test_wish_order_late_line_says_wish_date():
    """늦음 글의 날 = 같은 "희망 12/3"(옛 "희망일 D-3" · "내일 희망일") — 마우스 글(일하는 날)은 그대로."""
    today = get_today_kst()
    day = today + datetime.timedelta(days=1)
    row = {"home_stage": "제작 대기", "home_view": "prod", "home_steps": [], "home_has_run": False, "hold_active": False,
           "ship_days": [day], "ship_due": day, "ship_kind": "희망일", "ship_mark": {"k": "희망일", "md": f"{day.month}/{day.day}"}}
    view = production_late_view(row, today)
    # 옛: "늦음 — 내일 희망일, 아직 시작 전" — 남은 날 말 '내일'은 답 219 에서 되살림(test_production_wish_late_word_1202)
    assert view["line"] == f"늦음 — 희망 내일 {day.month}/{day.day}, 아직 시작 전"
    assert view["tip"].startswith("희망일까지 일하는 날")


def test_wish_order_rows_on_date_and_steps_tabs(client):
    _login(client, lead=True)
    org = _partner()
    waiting = _order("협력대기가짜", None, partner_org_id=org, wish=_iso(1), production=_prod())  # 제작 대기 = 재단 '곧 올 것'
    cutting = _order("협력재단가짜", None, partner_org_id=org, wish=_iso(2), production=_prod())  # 제작 시작 = 재단 줄
    db_session.add(ProductionRun(order_id=cutting, status="IN_PROGRESS", steps=[], defects=[], is_current=True))
    db_session.commit()
    late = re.search(r'<small class="is-(?:late|tight)">(.*?)</small>', _day_row(_pane(client, _iso(1)), waiting), re.S).group(1)
    assert late == f"늦음 — 희망 내일 {_md(1)}, 아직 시작&nbsp;전"  # 남은 날 말 '내일'(답 219)
    html = client.get(STEPS).get_data(as_text=True)
    row = _qrow(html, cutting)
    assert f'<span class="fph-qr__due">희망<b>{_md(2)}</b>' in row and "시공일 없음" not in row  # 옛: "시공<b>시공일 없음</b>"
    nxt = html.split(f'/erp/production/sheet/{waiting}"', 1)[1].split("</a>", 1)[0]
    assert f"<em>희망 {_md(1)}</em>" in nxt  # 곧 올 것 — 옛: "<em>시공일 없음</em>"


def test_control_confirmed_and_plain_orders_keep_words(client):
    """대조군: 시공일 확정 협력사 주문 · 협력사 아닌 시공일 없는 주문은 지금 글 그대로 · 희망 글 함수는 희망일 표에만."""
    _login(client, lead=True)
    org = _partner()
    confirmed = _order("협력확정가짜", _iso(3), partner_org_id=org, wish=_iso(4))
    plain = _order("시공일없는가짜", None)
    sheet = client.get(f"/erp/production/sheet/{confirmed}").get_data(as_text=True)
    assert "· 시공 " in _addr(sheet) and "희망" not in _addr(sheet)
    meta, cell = _print_head(client.get(f"/erp/production/print/{plain}").get_data(as_text=True))
    assert meta.endswith("· 시공 미정") and cell == "미정"
    assert "· 시공 미정" in _addr(client.get(f"/erp/production/sheet/{plain}").get_data(as_text=True))
    assert wish_text({"k": "희망일", "md": "12/3"}) == "희망 12/3"
    assert wish_text({"k": "상차", "md": "12/3"}) == "" and wish_text(None) == ""
