"""시공 탭 — 태블릿 3분할 상세 · 넓은 PC 목록도 출고 일정 그대로(사장님 2026-12-17).

"시공팀 > 시공 탭에는 도면이 생산으로 넘어 왔던 안 왔던, 일단 출고팀에서 일정 잡으면 시공팀이 일정 보이게 변경"
· 질문 창 답 "시공 탭에도 희망일 보이기" · "상세 고치고 글자도 바꾸기".
폰 · 태블릿 첫 화면은 test_construction_wish_day_1217 이 본다. 여기서는 판정 일꾼이 짚은 나머지 두 화면을 본다.
"""

from __future__ import annotations

import datetime

from db import db_session
from tests.support import construction_home_paths as home_code
from tests.support.construction_home_paths import mark_wish_dates, scheduled_wait_ids, wish_dates_for
from tests.support.construction_home_paths import build_construction_row_dtos
from foms.services.datetime_kst import get_today_kst
from models import Order
from tests.domains.test_construction_dashboard_mobile import _login_plain_admin
from tests.domains.test_construction_tablet_d43 import _cut, _get, _login
from tests.domains.test_construction_wish_day_1217 import TODAY, _admin, _d, _plain_order, _wish_order, db  # noqa: F401


def _q(*ids: int):
    return db_session.query(Order).filter(Order.id.in_(ids))


def test_tablet_detail_left_list_marks_wish_row_with_time(db) -> None:
    """태블릿 상세 왼쪽 목록 — 희망일 줄은 희망 시간과 '협력사 희망' 표식을 받는다(시간 미정으로 그리지 않는다)."""
    wish_id = _wish_order("희망태블릿", wish=_d(1), time="오후")
    plain_id = _plain_order("시공일태블릿", day=_d(1), stage="CONSTRUCTION")
    focus = db_session.get(Order, wish_id)
    out = home_code.build_detail(db_session, focus=focus, user=_admin(), mine_only=False, partner_org="",
                          date_arg=_d(1), worker_arg="", today=TODAY)
    rows = {o.id: o for o in out["orders"]}
    assert getattr(rows[wish_id], home_code.ROW_IS_WISH_ATTR) is True
    assert getattr(rows[wish_id], home_code.ROW_WISH_TIME_ATTR) == "오후"
    assert getattr(rows[plain_id], home_code.ROW_IS_WISH_ATTR) is False  # 대조군 — 우리 시공일 집


def test_tablet_workmode_template_draws_wish_pill() -> None:
    """틀이 희망 줄에 '협력사 희망' 알약과 희망 시간을 그린다 — '시간 미정' 으로 그리지 않는다."""
    with open("templates/construction/partials/tablet_workmode_body.html", encoding="utf-8") as fh:
        body = fh.read()
    assert "{% elif o.cons_row_is_wish %}" in body
    assert "{{ o.cons_row_wish_time }}" in body and 'class="foms-cwork-card__wish" data-cons-wish>협력사 희망<' in body
    assert body.index("o.cons_row_is_wish") < body.index("시간 미정")


def test_pc_wait_ids_take_dated_pre_production_houses_only(db) -> None:
    """PC 목록에 더할 집 = 오늘 이후 시공일 · 희망일이 있는 생산 전 · 생산 단계. 날짜 없는 집 · 지난 날 · 시공 단계는 아니다."""
    drawing = _plain_order("도면대기PC", day=_d(2), stage="DRAWING")
    measure = _plain_order("실측대기PC", day=_d(0), stage="MEASURE")
    past = _plain_order("지난날PC", day=_d(-1), stage="DRAWING")
    cons = _plain_order("시공단계PC", day=_d(2), stage="CONSTRUCTION")
    wish = _wish_order("희망생산PC", wish=_d(3), stage="PRODUCTION")
    old_wish = _wish_order("지난희망PC", wish=_d(-2), stage="PRODUCTION")
    got = scheduled_wait_ids(_q(drawing, measure, past, cons, wish, old_wish), TODAY)
    assert got == sorted([drawing, measure, wish])


def test_pc_rows_keep_wait_houses_with_wait_labels(db) -> None:
    """더한 집은 '도면 대기' · '실측 대기' · '생산중' 으로 남고, 번호가 없으면 예전처럼 빠진다."""
    drawing = _plain_order("도면줄PC", day=_d(2), stage="DRAWING")
    measure = _plain_order("실측줄PC", day=_d(2), stage="MEASURE")
    prod = _plain_order("생산줄PC", day=_d(2), stage="PRODUCTION")
    orders = _q(drawing, measure, prod).all()
    rows = {r["id"]: r for r in build_construction_row_dtos(orders, {}, "", wait_ids=[drawing, measure, prod])}
    assert rows[drawing]["stage"] == "도면 대기"
    assert rows[measure]["stage"] == "실측 대기"
    assert rows[prod]["stage"] == "생산중"
    assert build_construction_row_dtos(orders, {}, "") == []  # 대조군 — 번호 없이는 예전 그대로


def test_pc_wish_date_only_when_no_construction_date(db) -> None:
    wish = _wish_order("희망칸PC", wish=_d(3), stage="PRODUCTION")
    built = _wish_order("시공일칸PC", wish=_d(3), stage="PRODUCTION", build=_d(4))
    rows = [{"id": wish, "construction_date": None}, {"id": built, "construction_date": _d(4)}]
    mark_wish_dates(rows, wish_dates_for(_q(wish, built).all()))
    assert rows[0]["wish_date"] == _d(3)
    assert "wish_date" not in rows[1]


def test_pc_list_route_shows_drawing_wait_and_wish_houses(client, monkeypatch) -> None:
    """넓은 PC 목록 — 시공일 잡힌 도면 단계 집과 희망일 집이 보이고, 희망일 집 시공일 칸에 '협력사 희망'."""
    monkeypatch.delenv("ERP_MOBILE_V2_ENABLED", raising=False)
    _login_plain_admin(client)
    today = get_today_kst()
    day = (today + datetime.timedelta(days=2)).isoformat()
    _plain_order("PC도면대기집", day=day, stage="DRAWING")
    _wish_order("PC희망일집", wish=day, stage="PRODUCTION")
    _plain_order("PC날짜없는도면집", day="", stage="DRAWING")
    body = client.get("/erp/construction/dashboard").get_data(as_text=True)
    assert "PC도면대기집" in body and "PC희망일집" in body
    assert "PC날짜없는도면집" not in body  # 대조군 — 시공일 없는 도면 단계 집은 예전처럼 안 나온다
    assert "data-cons-wish>협력사 희망<" in body


def test_tablet_detail_route_draws_wish_pill_on_screen(client, monkeypatch) -> None:
    """실제 상세 화면 왼쪽 목록 — 희망 집 줄에 희망 시간과 '협력사 희망' 알약이 그려진다(틀은 줄 사전을 받는다)."""
    day = (get_today_kst() + datetime.timedelta(days=1)).isoformat()
    wish_id = _wish_order("화면희망집", wish=day, time="오후")
    plain_id = _plain_order("화면시공일집", day=day, stage="CONSTRUCTION")
    _login(client, monkeypatch)
    left = _cut(_get(client, f"?focus_order={wish_id}&date={day}&worker="), 'class="foms-cwork-timeline"', "</aside>")
    wish_card = left[left.index(f'data-order-id="{wish_id}"'):].split("</button>")[0]
    plain_card = left[left.index(f'data-order-id="{plain_id}"'):].split("</button>")[0]
    assert "오후" in wish_card and "data-cons-wish>협력사 희망<" in wish_card and "시간 미정" not in wish_card
    assert "data-cons-wish" not in plain_card  # 대조군 — 우리 시공일 집
