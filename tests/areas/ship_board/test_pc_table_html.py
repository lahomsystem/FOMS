"""PC 출고표: 옛 템플릿의 표와 새 템플릿을 같은 값으로 그려 견준다.

값은 출고 일정판 주소를 진짜로 불러, 서버가 템플릿에 넘긴 것을 그대로 받아 쓴다. 옛 템플릿은 화면 하나를 통째로
그리므로 표가 있는 자리만 떼어 견준다. 싣는 CSS 줄과 줄에 바로 적던 모양 두 곳은 일부러 바꿨으니 따로 본다.
장면마다 그 장면에서만 나오는 글도 함께 본다. 둘 다 빈 표이면 견준 것이 아니기 때문이다.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace

import pytest
from flask import render_template, template_rendered
from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.datetime_kst import get_today_kst
from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY
from models import Order, OrderScheduleDate, SystemSetting, User
from tests.areas.ship_assign.conftest import modes  # noqa: F401 — 시험이 이름으로 받는다
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache  # noqa: F401 (저절로 도는 준비)

ROOT = Path(__file__).resolve().parents[3]
OLD = "shipment/partials/dashboard_main.html"
NEW = "ship_board/pc_table.html"
LINK = re.compile(r'<link rel="stylesheet" href="[^"]*?/static/([^"?]+)[^"]*">')
TABLE = re.compile(r'<div class="(?:shipment-load-summary"|table-responsive shipment-table-wrapper").*?</table>\s*</div>', re.S)
# 옛 표가 줄에 바로 적던 모양. 새 표는 같은 값을 CSS 파일에 둔다.
OLD_STYLES = {' style="min-width: 80px;"': "site-extra-input", ' style="width: 70px; flex-shrink: 0;"': "site-extra-color"}

SETTINGS = {
    "construction_workers": [{"name": "홍길동", "capacity": 30, "off_dates": []},
                             {"name": "김철수", "capacity": 30, "off_dates": []}],
    "as_technicians": ["이영희"],
    "separate_installers": [{"name": "가짜지사", "kind": "partner"}, {"name": "가짜외주", "kind": "outsource"}],
}
# 고칠 수 있는가 · 프리랜서인가 · 주문을 고치러 갈 수 있는가
WHO = {"고침": (True, False, True), "읽기만": (False, False, False), "프리랜서": (True, True, False)}

Values = dict[str, object]
Change = Callable[[Values], Values]


def _uid(number: int) -> str:
    return f"00000000-0000-4000-8000-{number:012d}"


def _item(number: int, width: str = "2700") -> dict:
    return {"product_name": f"가짜장{width}", "spec_width": width, "quantity": 1, "uid": _uid(number)}


def _order(customer: str, workers: list[str], items: list[dict], *, visit: bool = False, stage: str = "CONSTRUCTION",
           shipment: dict | None = None, **more) -> None:
    """오늘 줄 하나를 넣는다. visit 이면 AS 방문이다."""
    day = get_today_kst().isoformat()
    kind = "as_visit" if visit else "construction"
    stage = "COMPLETED" if visit else stage
    data = {
        "parties": {"manager": {"name": "가짜영업"}, "customer": {"name": customer}, "orderer": {"name": "가짜대리점"}},
        "workflow": {"stage": stage}, "items": items, "site": {"address_full": "가짜시 가짜로 1"},
        "schedule": {kind: {"date": day, "time": "오전 9시"}},
        "shipment": {"construction_workers": workers, **(shipment or {})}, **more,
    }
    order = Order(received_date=day, customer_name=customer, phone="02-0000-0000", address="가짜시 가짜로 1", product="가짜장",
                  status="AS_RECEIVED" if visit else stage, manager_name="가짜영업", is_erp_order=True,
                  structured_data=data, erp_stage_code=stage)
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind=kind, date=day, source="beta_schedule"))


def _fill_day() -> None:
    """하루치 줄. 한 사람이 여러 줄, 여러 사람의 묶음, 별도 시공, 시공자 없음, AS 가 모두 들어 있다."""
    _order("한품목", ["홍길동"], [_item(1)], notes={"construction_note": "사다리차 필요"},
           shipment={"site_extra": [{"text": "뒷문으로", "color": "red"}, "옆문", ""], "construction_time": "오후 2시",
                     "drawing_managers": ["도면하나", "도면둘"]})
    _order("두품목", ["홍길동"], [_item(2), _item(3, "900")], payment={"balance_confirmed": True},
           shipment={"item_load": {_uid(2): 12, _uid(3): 2}, "drawing_manager": "도면셋"})
    _order("나눔", ["홍길동", "가짜외주"], [_item(4), _item(5, "2100"), _item(6, "1500")],
           shipment={"item_workers": {_uid(4): ["홍길동"], _uid(5): ["홍길동"], _uid(6): ["가짜외주"]}})
    _order("빈품목", ["김철수"], [_item(7), _item(8)], shipment={"item_workers": {_uid(7): ["김철수"], _uid(8): []}})
    _order("세사람", ["김철수", "홍길동", "이영희"], [_item(9)])
    _order("아직", [], [_item(10)], stage="PRODUCTION")
    _order("지사주문", ["가짜지사"], [_item(11)])
    _order("외주주문", ["가짜외주"], [_item(12)])
    _order("모르는이", ["홍길동", "처음본이"], [_item(13), _item(14)])
    _order("손볼집", ["이영희"], [_item(15)], visit=True)
    _order("손볼집둘", ["이영희"], [_item(16)], visit=True)
    _order("손볼집셋", [], [_item(17)], visit=True)


@pytest.fixture
def seen(client, modes):  # noqa: F811 — 위에서 불러온 준비를 받는다
    """주소를 불러, 서버가 넘긴 값으로 옛 표와 새 표를 함께 그린다. change 로 값을 바꿔 볼 수 있다."""
    modes["ship_board"] = "old"
    db_session.add(SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, setting_value=SETTINGS, version=1))
    user = User(username="ship_pc_table", password=generate_password_hash("x"), role="ADMIN", team="CS", name="가짜직원",
                is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    for name, value in {"foms_ptr": "fine", "foms_vw": "wide", "foms_scr": "1920"}.items():
        client.set_cookie(name, value, domain="localhost")

    def open_page(change: Change = dict, query: str = "") -> tuple[str, str]:
        got: list[tuple[str, str]] = []

        def draw(_app, template, context, **_more) -> None:
            if template.name != "shipment/dashboard.html" or got:
                return
            # 표가 바깥에서 받는 값만 바꾼다. 주문은 읽어 온 그대로라 저장되지 않는다.
            with db_session.no_autoflush:
                values = change(dict(context))
                got.append(("", ""))
                got[0] = (render_template(OLD, **values), render_template(NEW, **values))

        with template_rendered.connected_to(draw, client.application):
            assert client.get(f"/erp/shipment{query}").status_code == 200
        db_session.rollback()
        return got[0]

    return open_page


def _text(html: str) -> str:
    """CSS 줄을 떼고 이어진 빈칸을 한 칸으로 줄인다."""
    return re.sub(r"\s+", " ", LINK.sub("", html)).strip()


def _old_table(html: str) -> str:
    """옛 화면에서 상차 요약 띠와 표만 뗀다."""
    found = TABLE.search(html)
    assert found, "옛 화면에 표가 없다"
    return found[0]


def _same(pair: tuple[str, str]) -> str:
    """옛 표와 새 표가 같은지 보고 새 표를 돌려준다."""
    before = _text(_old_table(pair[0]))
    for style in OLD_STYLES:
        before = before.replace(style, "")
    assert _text(pair[1]) == before
    return _text(pair[1])


def _as(who: str, **more) -> Change:
    edit, freelancer, order = WHO[who]
    return lambda values: {**values, "can_edit_shipment": edit, "shipment_freelancer_view": freelancer,
                           "can_edit_order_here": order, **more}


def _groups(table: str) -> list[str]:
    return re.findall(r'<tr class="shipment-grp-row[^>]*data-grp-key="([^"]*)"', table)


# ── 서버가 넘긴 값 그대로 ──────────────────────────────────────

@pytest.mark.parametrize("who", WHO)
@pytest.mark.parametrize("ready", [True, False], ids=["준비_칸", "준비_칸_없음"])
def test_하루치_표가_옛것과_같다(seen, who, ready) -> None:
    _fill_day()
    db_session.commit()
    table = _same(seen(_as(who, ship_ready_col=ready)))

    assert table.count('class="shipment-row') == 12
    assert ("shipment-ready-cell" in table) is ready
    assert ('colspan="12"' in table, 'colspan="11"' in table) == (ready, not ready)
    assert ("data-ship-worker-cell" in table) is (who == "고침")
    assert ("btn-add-site-extra" in table) is (who != "읽기만")
    assert ("data-load-pick" in table) is (who == "고침")
    assert 'data-load-place="2"' in table and 'data-load-places="1,2"' in table
    assert ("(권한없음)" in table) is (who != "고침")
    for word in ("사다리차 필요", "뒷문으로", "도면둘", "도면셋", "외주 시공", "data-item-lines=\"3\"", "ship-cust__n", "묶음에"):
        assert word in table, word


def test_묶음과_번호가_줄을_따라_이어진다(seen) -> None:
    """앞줄의 묶음을 적어 두는 값이 조각 밖으로 나오지 않으면 줄마다 묶음 머리가 하나씩 생긴다."""
    _fill_day()
    db_session.commit()
    table = _same(seen())

    groups = _groups(table)
    assert len(groups) == len(set(groups)) < 12
    assert {"0|홍길동", "0|김철수", "0|", "1|이영희", "1|", "sep"} == set(groups)
    assert len(re.findall(r'<tr class="shipment-card-gap[ "]', table)) == len(groups)
    numbers = re.findall(r'<span class="shipment-card-no">([^<]*)</span>', table)
    assert len(numbers) == 12
    assert len(set(re.findall(r'<tr id="shipment-row-\d+"[^>]*data-team-color-index="(-?\d+)"', table))) > 2


def test_카드_모양이_아니면_묶음_머리만_이어진다(seen) -> None:
    """기간으로 볼 때처럼 카드 줄이 없으면 rows 의 차례대로 그린다."""
    _fill_day()
    db_session.commit()
    table = _same(seen(lambda values: {**values, "pc_card_rows": []}))

    assert "data-ship-card" not in table and "shipment-card-no" not in table and "shipment-wk-btn" not in table
    assert 1 < len(_groups(table)) < 12


def test_기간으로_본_표가_옛것과_같다(seen) -> None:
    _fill_day()
    db_session.commit()
    day = get_today_kst().isoformat()
    assert "뒷문으로" in _same(seen(query=f"?date_from={day}&date_to={day}"))


def test_줄이_없으면_없다고_적는다(seen) -> None:
    for ready, width in ((True, 12), (False, 11)):
        table = _same(seen(lambda values, ready=ready: {**values, "ship_ready_col": ready}))
        assert f'<td colspan="{width}" class="text-center text-muted py-4">데이터가 없습니다.</td>' in table
        assert "shipment-load-summary" not in table


def test_상차_요약은_따로_받은_값을_먼저_쓴다(seen) -> None:
    _fill_day()
    db_session.commit()
    mine = _same(seen(lambda values: {**values, "load_summary": {"homes": 77, "items": 88, "one": 1, "two": 2, "both": 3}}))
    assert '<span data-ls="homes">77</span>' in mine
    assert 'data-ls="homes">77' not in _same(seen())
    assert "shipment-load-summary" in _same(seen())


# ── 드물게 붙는 표시 ───────────────────────────────────────────

RARE = {
    "협력사_희망": ({"partner_request_text": "내일 오후"}, "협력사 희망 내일 오후"),
    "협력사_입금": ({"partner_payment_pending": True}, "입금"),
    "재시공": ({"schedule_as_visit_text": "재시공 방문"}, "data-shipment-as-too>재시공 방문"),
    "AS_방문도": ({"schedule_as_visit_text": None, "schedule_as_visit_too": True}, "data-shipment-as-too>AS 방문도"),
    "추천_취소": ({"shipment_as_recommendation_link": SimpleNamespace(shipment_order_id=7, as_order_id=8, as_info_id=None)},
              'data-as-order-id="8"'),
    "시공일_바뀜": ({"shipment_change_alerts": [{"kind": "construction", "label": "시공일", "from": "", "to": "", "text": "바뀜"}]},
               "data-shipment-change"),
    "본_시공자": ({"ship_row_main": True}, "data-ship-main-row"),
    "준비_모름": ({"ship_ready": None}, 'data-label="준비"></td>'),
    "생산_확인": ({"is_production_approved": True}, "shipment-customer-done"),
    "AS_글": ({"as_note_text": "문짝 조정", "as_note_choices": ["문짝", "경첩"]}, "문짝 조정"),
}


@pytest.mark.parametrize("who", WHO)
@pytest.mark.parametrize("mark", RARE)
def test_드문_표시도_옛것과_같다(seen, who, mark) -> None:
    more, word = RARE[mark]
    _fill_day()
    db_session.commit()

    def change(values: Values) -> Values:
        for row in values["rows"]:
            for name, value in more.items():
                setattr(row, name, value)
        return _as(who)(values)

    table = _same(seen(change))
    # 추천 취소는 고칠 수 있는 사람에게만 나온다.
    assert (word in table) is not (mark == "추천_취소" and who == "읽기만")


def _plain(number: int, **more) -> SimpleNamespace:
    """서버가 아무 값도 붙이지 않은 줄."""
    base = {"id": number, "customer_name": "홍길동", "orderer_name": None, "address": None, "phone": None, "product": "가,나",
            "manager_name": None, "status": "RECEIVED", "is_erp_order": False, "structured_data": None,
            "mutation_version": None}
    return SimpleNamespace(**{**base, **more})


@pytest.mark.parametrize("who", WHO)
def test_값이_붙지_않은_줄도_옛것과_같다(seen, who) -> None:
    rows = [
        _plain(1), _plain(2, product=None), _plain(3, status="AS_RECEIVED"),
        _plain(4, structured_data={"shipment": {"construction_workers": [" ", "김철수"]}}),
        _plain(5, structured_data={"shipment": {"construction_workers": ["김철수"]}}, is_self_measurement=True),
        _plain(6, structured_data={"items": [{}, _item(1)], "schedule": {"construction": {"time": "오후"}}}, is_erp_order=True),
    ]
    table = _same(seen(_as(who, rows=rows, pc_card_rows=None)))
    assert _groups(table) == ["0|", "1|", "0|김철수", "0|"]
    assert "자가실측" in table and 'data-ship-time="오후"' in table


# ── 일부러 바꾼 것 ─────────────────────────────────────────────

def test_표의_CSS_를_새_묶음으로_싣는다(seen) -> None:
    before, after = seen()
    assert LINK.findall(_old_table(before)) == ["css/contexts/shipment/dashboard-table-extras.css"]
    assert LINK.findall(after) == ["dist/ship-board-table.css"]


def test_줄에_적던_모양은_CSS_파일에_같은_값으로_있다(seen) -> None:
    _fill_day()
    db_session.commit()
    before, after = seen()
    assert "style=" not in after
    css = (ROOT / "frontend/ship_board/styles/table-edit.css").read_text(encoding="utf-8")
    for style, name in OLD_STYLES.items():
        assert style in _old_table(before)
        rule = re.search(rf"\.shipment-site-extra-row \.{name} \{{([^}}]*)\}}", css)
        assert rule, name
        wanted = re.search(r'"(.*)"', style)[1]
        assert set(re.findall(r"[\w-]+: \w+", rule[1])) == set(re.findall(r"[\w-]+: \w+", wanted))
