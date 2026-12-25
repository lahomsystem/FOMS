"""재시공 기사님 폰 화면(설계서 2026-12-16-remake-one-item §6) — 카드 매크로를 직접 그려 본다.

- 스위치(flag_remake)가 꺼지면 [재시공 접수] 단추 · 상태 띠 · 재방문 카드가 하나도 없다(대조군).
- 켜지면 시공중 카드의 [시공 불가] 옆에 [재시공 접수]가 선다.
- 열린 재시공이 있으면 상태 띠 "주문 상태: 시공 · 재시공 접수"가 서고, [시공 불가] · [재시공 접수]는 감춘다(서버 409).
- 재방문 날이면 재방문 카드(배지 "재방문" · "재시공 N회", [시공 완료] = 완료 창).
- 재방문 날이 처음 시공일과 달라도 그날 폰 첫 화면 줄에 든다(스위치 꺼짐이면 안 든다).
"""
from __future__ import annotations

import datetime

from db import db_session
from tests.support import construction_home_paths as home_code
from foms.services.orders import remake_state as rs
from models import Order, OrderScheduleDate
from tests.domains.test_auth_finance import _make_user

TEMPLATE = "construction/partials/mobile_site_card.html"
BASE = {"id": 7, "customer": "가나다", "day": "2026-12-16", "drawing_missing": False, "phase": "doing",
        "phase_label": "시공중", "address": "어느 시 어느 길 1", "map_query": "어느 시 어느 길 1", "product": "붙박이장"}
OPEN_RM = {"no": 1, "status": "RECEIVED", "visit_date": "", "items": ["오른쪽 문짝"]}


def _card(app, card: dict, *, flag: bool, can: bool = True) -> str:
    with app.test_request_context():
        mod = app.jinja_env.get_template(TEMPLATE).make_module({"flag_remake": flag})
        return str(mod.site_card(card, can=can))


def test_switch_off_has_no_remake_button_or_strip(app) -> None:
    html = _card(app, {**BASE, "remake": OPEN_RM}, flag=False)
    assert "data-remake-open" not in html and "fld-rm-strip" not in html and "fld-rv" not in html
    assert 'data-action="constructionFail"' in html  # 꺼지면 [시공 불가]는 예전 그대로


def test_switch_on_doing_card_has_remake_button_next_to_fail(app) -> None:
    html = _card(app, {**BASE, "remake": None}, flag=True)
    assert 'data-remake-open="7"' in html and "재시공 접수" in html
    assert html.index('data-action="constructionFail"') < html.index("data-remake-open")
    waiting = _card(app, {**BASE, "phase": "wait", "phase_label": "시공 대기", "remake": None}, flag=True)
    assert "data-remake-open" not in waiting  # 대조군: 시공중이 아니면 단추 없음
    no_right = _card(app, {**BASE, "remake": None}, flag=True, can=False)
    assert "data-remake-open" not in no_right  # 대조군: 시공 권한 없음


def test_open_remake_shows_status_strip_and_hides_fail(app) -> None:
    html = _card(app, {**BASE, "remake": OPEN_RM}, flag=True)
    assert "주문 상태: 시공 · 재시공 접수" in html
    assert "constructionFail" not in html and "data-remake-open" not in html
    making = _card(app, {**BASE, "remake": {**OPEN_RM, "status": "MAKING"}}, flag=True)
    assert "주문 상태: 시공 · 제작 중" in making


def test_revisit_day_card_badges_and_complete_button(app) -> None:
    rm = {**OPEN_RM, "no": 2, "status": "MADE", "visit_date": "2026-12-16", "items": ["오른쪽 문짝"]}
    html = _card(app, {**BASE, "phase": "wait", "remake": rm}, flag=True)
    assert "fld-rv" in html and "재방문" in html and "재시공 2회" in html
    assert "오른쪽 문짝 — 다시 만든 것" in html and 'data-action="openCompleteGate"' in html
    assert "fld-card__main" not in html  # 보통 카드 대신 재방문 카드 하나만
    other_day = _card(app, {**BASE, "phase": "wait", "remake": {**rm, "visit_date": "2026-12-20"}}, flag=True)
    assert "fld-rv" not in other_day and "주문 상태: 시공 · 제작 완료" in other_day  # 대조군: 재방문 날이 아님


# --------------------------------------------------------------------------- #
# 재방문 날 첫 화면 줄 · 카드 값(설계서 2026-12-16-remake-one-item §5 · §6)
# --------------------------------------------------------------------------- #
def _remake_order(day: str, visit_day: str, *, stage: str = "CONSTRUCTION", remake_status: str | None = "MADE") -> int:
    cycle = {"cycle_id": "c1", "no": 1, "status": remake_status, "items": [{"name": "상부장 2번", "spec": "900 x 350"}],
             "note": "문짝 색이 도면과 다름", "photo_ids": [11, 12],
             "visit": {"date": visit_day, "time": "오전 10:00", "workers": ["최우진"]}}
    sd = {"parties": {"customer": {"name": "재방문고객"}, "manager": {"name": "영업담당"}, "orderer": {"name": "라홈"}},
          "workflow": {"stage": stage}, "items": [{"product_name": "붙박이장", "spec_width": "3000", "quantity": 1}],
          "site": {"address_full": "경기도 화성시 동탄"}, "schedule": {"construction": {"date": day, "time": "오후"}},
          "shipment": {"construction_workers": ["최우진"]},
          "remake": {"current_cycle_id": "c1", "cycles": [cycle]}}
    order = Order(received_date=day, customer_name="재방문고객", phone="010-0000-0000", address="경기도 화성시 동탄",
                  product="장", status="CONSTRUCTION", manager_name="영업담당", is_erp_order=True,
                  structured_data=sd, erp_stage_code=stage, remake_status=remake_status)
    db_session.add(order)
    db_session.flush()
    db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.add(OrderScheduleDate(order_id=order.id, kind="remake_visit", date=visit_day, source="structured_remake"))
    db_session.commit()
    return order.id


def _first_screen_ids(selected: str) -> list[int]:
    result = home_code.build_tablet_first(db_session, user=_make_user("ADMIN", "CS"), mine_only=False,
                                   worker_settings=[{"name": "최우진", "capacity": 10, "off_dates": []}],
                                   selected=selected, today=datetime.date(2026, 12, 14))
    return [r["id"] for s in result["sections"] if s["date"] == selected for g in s["groups"] for r in g["rows"]]


def test_revisit_day_other_than_first_visit_shows_house_on_phone_first_screen(app, monkeypatch) -> None:
    oid = _remake_order("2026-12-14", "2026-12-19")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    assert _first_screen_ids("2026-12-19") == [oid]  # 재방문 날 ≠ 처음 시공일인데도 그날 줄로 든다
    assert _first_screen_ids("2026-12-14") == [oid]  # 처음 시공일 줄은 그대로
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "false")
    assert _first_screen_ids("2026-12-19") == []  # 대조군: 스위치 꺼짐이면 예전 그대로(재방문 날엔 안 뜬다)
    assert _first_screen_ids("2026-12-14") == [oid]


def test_revisit_day_needs_open_remake_and_construction_stage(app, monkeypatch) -> None:
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    closed = _remake_order("2026-12-14", "2026-12-19", remake_status=None)  # 재시공이 닫힌 주문의 남은 줄
    wrong_stage = _remake_order("2026-12-14", "2026-12-19", stage="PRODUCTION")
    assert _first_screen_ids("2026-12-19") == []
    assert closed and wrong_stage


def test_card_view_gives_note_photo_count_time_and_specs(app, monkeypatch) -> None:
    cycle = {"cycle_id": "c1", "no": 1, "status": "MADE", "items": [{"name": "상부장 2번", "spec": "900 x 350"}, {"name": "문짝"}],
             "note": " 문짝 색이 도면과 다름 ", "photo_ids": [11, 12],
             "visit": {"date": "2026-12-19", "time": "오전", "workers": ["최우진"]}}
    sd = {"remake": {"current_cycle_id": "c1", "cycles": [cycle]}}
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "false")
    assert rs.card_view(sd) is None  # 대조군: 스위치 꺼짐
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    view = rs.card_view(sd)
    assert view["note"] == "문짝 색이 도면과 다름" and view["photo_count"] == 2
    assert view["visit_time"] == "오전" and view["visit_date"] == "2026-12-19"
    assert view["items"] == ["상부장 2번", "문짝"] and view["specs"] == ["900 x 350", ""]


def test_revisit_card_shows_last_time_line_size_and_visit_time(app) -> None:
    rm = {**OPEN_RM, "status": "MADE", "visit_date": "2026-12-16", "visit_time": "오전", "items": ["상부장 2번"],
          "specs": ["900 x 350"], "note": "문짝 색이 도면과 다름", "photo_count": 2}
    html = _card(app, {**BASE, "phase": "wait", "time_text": "오후", "remake": rm}, flag=True)
    assert "상부장 2번 (900 × 350) — 다시 만든 것" in html
    assert "지난번: 문짝 색이 도면과 다름 · 사진 2장" in html
    assert ">오전<" in html and ">오후<" not in html  # 시각 칸은 재방문 시각을 먼저 쓴다


def test_open_remake_hides_complete_prep_until_revisit_day(app) -> None:
    """사장님 2026-12-19 "재시공 접수를 했는데 완료준비 버튼이 있는건 좀 이상하지 않나?" → 「재방문 날까지 숨기기」.
    열린 재시공이 있으면 서버가 완료를 막으므로(REMAKE_OPEN) 보통 카드에는 [완료 준비]를 두지 않는다.
    재방문 날에는 재방문 카드의 [시공 완료]가 그 자리를 맡는다."""
    html = _card(app, {**BASE, "remake": OPEN_RM}, flag=True)
    assert 'data-action="openCompleteGate"' not in html and "완료 준비" not in html
    later = _card(app, {**BASE, "remake": {**OPEN_RM, "status": "MADE", "visit_date": "2026-12-20"}}, flag=True)
    assert 'data-action="openCompleteGate"' not in later  # 재방문 날이 따로 잡혀도 그날 전까지는 없다
    plain = _card(app, {**BASE, "remake": None}, flag=True)
    assert 'data-action="openCompleteGate"' in plain  # 대조군: 재시공이 없으면 그대로
    off = _card(app, {**BASE, "remake": OPEN_RM}, flag=False)
    assert 'data-action="openCompleteGate"' in off  # 대조군: 스위치 꺼짐이면 예전 그대로


def test_open_remake_hides_complete_prep_on_site_detail(app) -> None:
    """현장 상세(카드 몸통을 누르면 열리는 화면)의 [완료 준비]도 첫 화면 카드와 같이 재방문 날까지 감춘다."""
    from flask import render_template

    def _detail(card: dict, flag: bool) -> str:
        with app.test_request_context("/erp/construction/dashboard?tab=info"):
            return render_template("construction/partials/mobile_site_detail.html", site=card,
                                   flag_remake=flag, can_act_construction=True)

    assert 'data-action="openCompleteGate"' not in _detail({**BASE, "remake": OPEN_RM}, True)
    assert 'data-action="openCompleteGate"' in _detail({**BASE, "remake": None}, True)  # 대조군: 재시공 없음
    assert 'data-action="openCompleteGate"' in _detail({**BASE, "remake": OPEN_RM}, False)  # 대조군: 스위치 꺼짐


def test_old_phone_list_hides_complete_prep_while_remake_is_open(app, client, monkeypatch) -> None:
    """옛 폰 목록(mobile_queue) · PC 표 · 태블릿 작업 화면도 열린 재시공 집은 상태만 보이고, 재방문 날부터 [시공 완료]만 둔다."""
    import datetime
    import re

    from foms.services.datetime_kst import get_today_kst
    from tests.domains.test_construction_dashboard_mobile import _login_plain_admin

    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true")
    monkeypatch.setenv("FOMS_REMAKE_ENABLED", "true")
    user = _login_plain_admin(client)
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", str(user.id))
    today = get_today_kst()
    later = (today + datetime.timedelta(days=5)).isoformat()

    pc_acts: list[set] = []

    def actions(oid):
        body = client.get(f"/erp/construction/dashboard?view=list&focus_order={oid}").get_data(as_text=True)
        phone = body[body.index("erp-construction-mobile-v2"):body.index('foms-construction-legacy-queue')]
        pc = body[body.index('foms-construction-legacy-queue'):body.index('class="foms-construction-workmode"')]
        tablet = body[body.index('class="foms-construction-workmode"'):]
        names = r'(startConstruction|openCompleteGate|completeConstruction|constructionFail|openAsAcceptModal)'
        assert "foms-queue-card-v2" in phone
        pc_acts.append(set(re.findall(rf'data-action="{names}"', pc)))
        return (set(re.findall(rf'data-action="{names}"', phone)), phone,
                set(re.findall(rf'class="foms-cwork-[^>]*data-action="{names}"', tablet)), tablet)

    phone_acts, phone, tablet_acts, tablet = actions(_remake_order(today.isoformat(), later))
    assert phone_acts == set() and "재시공 중" in phone
    assert tablet_acts == set() and "재시공 중이에요" in tablet and "data-cwork-fail data-order-id" not in tablet
    phone_acts, _, tablet_acts, _ = actions(_remake_order(today.isoformat(), today.isoformat()))
    assert phone_acts == {"completeConstruction"} and tablet_acts == {"openCompleteGate"}
    phone_acts, _, tablet_acts, _ = actions(_remake_order(today.isoformat(), later, remake_status="DONE"))
    assert phone_acts and phone_acts != {"completeConstruction"} and "openAsAcceptModal" in tablet_acts
    assert pc_acts[:2] == [set(), {"completeConstruction"}] and pc_acts[2]
