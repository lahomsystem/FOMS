"""알림을 누르면 그 집 · 그 주문으로 열리는지(사장님 12-18 질문 창 답 — 시공 완료 · 시공 배정 · 상차지 · 출고 · 삭제 · 반려).

종 목록(``notification_target``)과 폰 알림 여는 길(``open_target``)이 같은 주소를 내는지, 받는 사람 팀 · 폰/PC 마다 본다.
"""
from __future__ import annotations

import datetime
import pathlib
from types import SimpleNamespace

import pytest

from foms.services.notifications import link_target as lt
from foms.services.notifications import push_sender
from foms.services.notifications.drawing_factory_request_push import factory_request_deep_link
from foms.services.notifications.installer_notice_text import construction_home_link, push_parts
from tests.domains.test_notification_type_catalog import ORDER_ID, ORDER_SD, RECIPIENTS, _note, _route_ok

ROOT = pathlib.Path(__file__).resolve().parents[2]

INSTALLER = SimpleNamespace(team="CONSTRUCTION", role="STAFF", partner_org_id=None)
MANAGER = SimpleNamespace(team="SALES", role="MANAGER", partner_org_id=None)
NON_PARTNER = {k: v for k, v in RECIPIENTS.items() if k != "협력사"}
SITE = f"/erp/construction/dashboard?focus_order={ORDER_ID}"


def _both(note, sd, recipient, phone):
    """(종 목록 주소, 여는 길 주소) — 둘이 늘 같아야 한다."""
    listed = lt.notification_target(note, sd, recipient, phone=phone).url
    opened = lt.open_target(note, sd, recipient, phone=phone).url
    assert listed == opened
    return listed


# ── 1. 시공 완료 → 시공 완료 탭 그 집(출고팀도 완료 사진) ───────────────────────


@pytest.mark.parametrize("who", sorted(NON_PARTNER))
@pytest.mark.parametrize("phone", [True, False])
def test_construction_done_opens_completion_tab_for_everyone(app, who, phone):
    url = _both(_note("CONSTRUCTION_DONE", ORDER_ID), ORDER_SD, NON_PARTNER[who], phone)
    assert url == f"/erp/completion?focus_order={ORDER_ID}"
    assert _route_ok(app, url)


def test_construction_done_without_order_opens_completion_tab(app):
    url = _both(_note("CONSTRUCTION_DONE", None), None, RECIPIENTS["출고"], False)
    assert url == "/erp/completion" and _route_ok(app, url)


def test_construction_done_is_still_a_known_type():
    assert lt.is_known_type("CONSTRUCTION_DONE")


# ── 2. 시공 배정 → 시공 탭 그 집 현장 상세(종 목록 · 폰 알림 둘 다) ──────────────


@pytest.mark.parametrize("phone", [True, False])
def test_installer_assigned_bell_opens_that_site_with_day(app, phone):
    url = _both(_note("INSTALLER_ASSIGNED", ORDER_ID), ORDER_SD, INSTALLER, phone)
    assert url == f"{SITE}&date=2026-12-18"
    assert _route_ok(app, url)


def test_installer_assigned_bell_without_day_or_order():
    assert _both(_note("INSTALLER_ASSIGNED", ORDER_ID), None, INSTALLER, True) == SITE
    assert _both(_note("INSTALLER_ASSIGNED", None), None, INSTALLER, True) == "/erp/construction/dashboard"


def test_installer_dayoff_result_stays_on_home():
    assert _both(_note("INSTALLER_DAYOFF_DECIDED", ORDER_ID), ORDER_SD, INSTALLER, True) == "/erp/construction/dashboard"


def test_installer_push_link_names_the_site():
    assert construction_home_link("2026-12-23", ORDER_ID) == f"{SITE}&date=2026-12-23"
    assert construction_home_link("", ORDER_ID) == SITE
    assert construction_home_link("2026-12-23") == "/erp/construction/dashboard?date=2026-12-23"
    assert construction_home_link() == "/erp/construction/dashboard"
    assert push_parts("INSTALLER_ASSIGNED", "[배정] 12/23(수) 가짜", "2026-12-23", ORDER_ID)[2] == f"{SITE}&date=2026-12-23"
    assert push_parts("INSTALLER_DAYOFF_DECIDED", "휴무를 받아 주었습니다", "", ORDER_ID)[2] == "/erp/construction/dashboard"


def test_installer_push_payload_carries_order_number():
    notif = SimpleNamespace(notification_type="INSTALLER_ASSIGNED", message="[배정] 12/23(수) 가짜", order_id=ORDER_ID)
    payload = push_sender._special_payload("INSTALLER_ASSIGNED", notif, 7, "시공 배정", False, "2026-12-23")
    assert payload["data"]["deep_link"] == f"{SITE}&date=2026-12-23"


# ── 3. 상차지 변경 → 시공 기사님은 시공 탭 그 집, 나머지는 출고 탭 그 날 그 주문 ──


def _load_note(date="2026-12-20"):
    note = _note("SHIPMENT_LOAD_CHANGED", ORDER_ID)
    note.facts = {"kind": "shipment_load_changed", "date": date} if date else None
    return note


@pytest.mark.parametrize("phone", [True, False])
def test_load_change_for_installer_opens_site_on_that_day(app, phone):
    url = _both(_load_note(), ORDER_SD, INSTALLER, phone)
    assert url == f"{SITE}&date=2026-12-20" and _route_ok(app, url)


def test_load_change_for_installer_without_fact_day_still_names_the_site():
    sd = {"schedule": {"construction": {"date": "2000-01-01"}}}  # 오늘 · 내일이 아니라 날짜를 못 정한다
    assert _both(_load_note(None), sd, INSTALLER, True) == SITE


@pytest.mark.parametrize("who", ["출고", "영업", "관리자", "CS"])
@pytest.mark.parametrize("phone", [True, False])
def test_load_change_for_others_opens_shipment_tab_with_order(app, who, phone):
    url = _both(_load_note(), ORDER_SD, NON_PARTNER[who], phone)
    assert url == f"/erp/shipment?date=2026-12-20&focus_order={ORDER_ID}" and _route_ok(app, url)


def test_load_change_without_order_stays_on_shipment_tab():
    assert _both(_note("SHIPMENT_LOAD_CHANGED", None), None, INSTALLER, True) == "/erp/shipment"


def test_dayoff_removed_by_shipment_opens_my_dayoffs(app):
    note = _note("INSTALLER_DAYOFF_DECIDED", None)
    note.title = "휴무 취소"
    assert _both(note, None, INSTALLER, True) == "/erp/construction/dashboard?dayoff=mine"


def test_dayoff_cancel_opens_past_requests(app):
    for phone, url in ((True, "/erp/shipment?dayoff=past"), (False, "/erp/shipment-settings?tab=workers&dayoff=past")):
        assert _both(_note("INSTALLER_DAYOFF_CANCELED", None), None, NON_PARTNER["출고"], phone) == url and _route_ok(app, url)


# ── 4. 출고 탭으로 가는 주문 알림에 주문 짚기 ────────────────────────────────


def test_shipment_order_changed_names_the_order():
    note = _note("SHIPMENT_ORDER_CHANGED", ORDER_ID)
    note.facts = {"kind": "shipment_date_changed", "date_from": "2026-12-16", "date_to": "2026-12-20"}
    assert _both(note, ORDER_SD, RECIPIENTS["출고"], False) == f"/erp/shipment?date=2026-12-20&focus_order={ORDER_ID}"
    note.facts = None
    assert _both(note, ORDER_SD, RECIPIENTS["출고"], True) == f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"
    assert _both(note, None, RECIPIENTS["출고"], True) == f"/erp/shipment?focus_order={ORDER_ID}"
    assert _both(_note("SHIPMENT_ORDER_CHANGED", None), None, RECIPIENTS["출고"], True) == "/erp/shipment"


def test_order_screen_for_shipment_team_names_the_order():
    note = _note("DRAWING_HANDED_TO_PRODUCTION", ORDER_ID)
    assert _both(note, ORDER_SD, RECIPIENTS["출고"], True) == f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"
    assert lt.order_screen_url(ORDER_ID, None, RECIPIENTS["출고"], phone=False) == f"/erp/shipment?focus_order={ORDER_ID}"


def _wish_sd(wish="2026-12-27", confirmed=""):
    sd = {"partner_intake": {"requested_construction": {"date": wish, "time": "오후"}}}
    if confirmed:
        sd["schedule"] = {"construction": {"date": confirmed}}
    return sd


@pytest.mark.parametrize("who", ["출고", "관리자", "CS"])
def test_partner_wish_day_opens_the_wished_day_not_today(app, who):
    url = _both(_note("PARTNER_CONSTRUCTION_REQUESTED", ORDER_ID), _wish_sd(), NON_PARTNER[who], False)
    assert url == f"/erp/shipment?date=2026-12-27&focus_order={ORDER_ID}" and _route_ok(app, url)


def test_partner_wish_day_yields_to_confirmed_construction_day():
    sd = _wish_sd(confirmed="2026-12-30")
    assert _both(_note("PARTNER_CONSTRUCTION_REQUESTED", ORDER_ID), sd, RECIPIENTS["출고"], False) == (
        f"/erp/shipment?date=2026-12-30&focus_order={ORDER_ID}")


def test_partner_wish_day_unreadable_falls_back_to_shipment_tab():
    note = _note("PARTNER_CONSTRUCTION_REQUESTED", ORDER_ID)
    assert _both(note, _wish_sd("다음 주"), RECIPIENTS["출고"], False) == f"/erp/shipment?focus_order={ORDER_ID}"
    assert _both(_note("PARTNER_CONSTRUCTION_REQUESTED", None), None, RECIPIENTS["출고"], False) == "/erp/shipment"


# ── 5. 협력사 주문 삭제 → 관리자 · 매니저는 휴지통, 나머지는 종 목록 ─────────────


@pytest.mark.parametrize("recipient", [RECIPIENTS["관리자"], MANAGER], ids=["관리자", "매니저"])
@pytest.mark.parametrize("phone", [True, False])
def test_partner_order_deleted_opens_trash_for_admin_and_manager(app, recipient, phone):
    url = _both(_note("PARTNER_ORDER_DELETED", ORDER_ID), ORDER_SD, recipient, phone)
    assert url == "/trash" and _route_ok(app, url)


@pytest.mark.parametrize("who", ["영업", "CS", "도면", "생산", "출고"])
@pytest.mark.parametrize("phone", [True, False])
def test_partner_order_deleted_opens_bell_list_for_others(app, who, phone):
    url = _both(_note("PARTNER_ORDER_DELETED", ORDER_ID), ORDER_SD, NON_PARTNER[who], phone)
    assert url == "/erp/dashboard?open_notif=1" and _route_ok(app, url)


def test_partner_order_deleted_is_still_known_and_partner_staff_unchanged():
    assert lt.is_known_type("PARTNER_ORDER_DELETED")
    assert _both(_note("PARTNER_ORDER_DELETED", ORDER_ID), None, RECIPIENTS["협력사"], False) == f"/partner/orders/{ORDER_ID}"


# ── 6. 도면 요청 반려 → 생산 '바뀐 것' 탭 그 주문 줄 ───────────────────────────


def test_factory_request_rejected_names_the_order():
    assert factory_request_deep_link("DRAWING_FACTORY_REQUEST_REJECTED", ORDER_ID) == (
        f"/erp/production/home?tab=changes&order={ORDER_ID}")
    assert factory_request_deep_link("DRAWING_FACTORY_REQUEST_REJECTED", None) == "/erp/production/home?tab=changes"
    assert factory_request_deep_link("DRAWING_FACTORY_REQUEST", ORDER_ID) == f"/erp/drawing-workbench/{ORDER_ID}?tab=requests"


def test_factory_request_rejected_bell_and_template_read_the_same_query(app):
    url = _both(_note("DRAWING_FACTORY_REQUEST_REJECTED", ORDER_ID), ORDER_SD, RECIPIENTS["생산"], False)
    assert url == f"/erp/production/home?tab=changes&order={ORDER_ID}" and _route_ok(app, url)
    template = (ROOT / "templates/production/partials/home_changes.html").read_text(encoding="utf-8")
    assert "request.args.get('order')" in template


# ── 7. 재시공 알림 → 출고 탭 맨 위 재시공 묶음에서 그 주문 줄 ─────────────────


@pytest.mark.parametrize("ntype", ["REMAKE_REGISTERED", "REMAKE_MADE"])
@pytest.mark.parametrize("who", ["영업", "CS", "관리자", "출고"])
def test_remake_alert_names_the_order_in_shipment_remake_board(app, ntype, who):
    """PC: 주문 번호가 있으면 출고 탭에 그 주문을 알린다(remake=1 은 묶음에서 고르라는 표). 종 목록 = 여는 길.

    묶음은 안 끝난 재시공만 담는다 — 재방문을 마친 뒤 옛 알림이면 묶음에 없으니 시공일(date=)도 실어 그날 출고표의 그 줄로
    떨어지게 한다(12-18 판정: 날짜가 없으면 오늘 출고표로 떨어져 짚을 줄이 없고 다른 집 재방문 판만 보였다).
    """
    url = _both(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS[who], False)
    assert url == f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}&remake=1" and _route_ok(app, url)


def test_remake_alert_on_pc_without_construction_day_still_names_the_order(app):
    url = _both(_note("REMAKE_MADE", ORDER_ID), {}, RECIPIENTS["출고"], False)
    assert url == f"/erp/shipment?focus_order={ORDER_ID}&remake=1"


def _remake_sd(visit_date="2026-12-22", status="MADE"):
    sd = dict(ORDER_SD)
    sd["remake"] = {"current_cycle_id": "c2", "cycles": [
        {"cycle_id": "c1", "no": 1, "status": "CANCELLED", "visit": {"date": "2026-12-20"}},
        {"cycle_id": "c2", "no": 2, "status": status, "visit": {"date": visit_date} if visit_date else {}},
    ]}
    return sd


@pytest.mark.parametrize("phone", [True, False])
def test_remake_alert_opens_the_remake_visit_day_not_the_first_construction_day(app, phone):
    """재방문 날이 잡혔으면 그날 출고표(재시공 품목 줄이 서는 날) — 처음 시공일(12-18)이 아니다. 취소 건 날짜는 안 쓴다."""
    url = _both(_note("REMAKE_MADE", ORDER_ID), _remake_sd(), RECIPIENTS["출고"], phone)
    want = f"/erp/shipment?date=2026-12-22&focus_order={ORDER_ID}"
    assert url == (want if phone else f"{want}&remake=1") and _route_ok(app, url)


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("status", ["CLOSED", "CANCELLED"])
def test_finished_remake_alert_goes_back_to_construction_day(app, phone, status):
    """재방문까지 마친(닫힌) 건의 날은 출고표가 안 불러와 그 주문 줄이 없다 — 시공일 출고표의 그 줄로(12-18 판정 반례)."""
    url = _both(_note("REMAKE_MADE", ORDER_ID), _remake_sd(status=status), RECIPIENTS["출고"], phone)
    want = f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"
    assert url == (want if phone else f"{want}&remake=1")


def test_remake_alert_without_visit_day_keeps_first_construction_day(app):
    url = _both(_note("REMAKE_REGISTERED", ORDER_ID), _remake_sd(visit_date=""), RECIPIENTS["출고"], True)
    assert url == f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}"


def test_shipment_focus_falls_back_to_that_day_row_when_remake_is_not_in_board():
    js = (ROOT / "static/js/shipment/shipment-change-alert.js").read_text(encoding="utf-8")
    after = js.split("window.fomsShipFocusRemake(id)", 1)[1]
    # 묶음에 없으면(false) 돌아오지 않고 아래 보통 줄 짚기(date= 같은 날 줄 우선)로 넘어간다.
    assert "params.get('date')" in after and "fomsShipFocusMark" in after


@pytest.mark.parametrize("ntype", ["REMAKE_REGISTERED", "REMAKE_MADE"])
@pytest.mark.parametrize("who", ["영업", "CS", "관리자", "출고"])
def test_remake_alert_on_phone_opens_that_day_row_not_missing_board(app, ntype, who):
    """폰 출고 화면에는 재시공 묶음이 없다(ship_omit_pc_table) — 그 주문 시공일 출고표의 그 줄로(12-18 "그 주문 날짜 출고표")."""
    url = _both(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS[who], True)
    assert url == f"/erp/shipment?date=2026-12-18&focus_order={ORDER_ID}" and _route_ok(app, url)
    assert "remake=1" not in url


@pytest.mark.parametrize("who", ["영업", "관리자", "출고"])
def test_remake_alert_on_phone_without_construction_day_opens_that_order(app, who):
    """시공일이 아직 없으면 날짜 없는 출고표(오늘 '이 날은 출고가 없어요') 대신 폰 주문 상세(출고팀도)."""
    url = _both(_note("REMAKE_MADE", ORDER_ID), {}, RECIPIENTS[who], True)
    assert url == f"/erp/orders/{ORDER_ID}/mobile" and _route_ok(app, url)


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("ntype", ["REMAKE_REGISTERED", "REMAKE_MADE"])
def test_remake_alert_for_drawing_team_opens_workbench_remake_card(app, ntype, phone):
    """도면팀은 재시공 접수를 요청 서랍으로 받는다(사장님 12-21) — 출고표가 아니라 작업실 상세의 재시공 카드로."""
    url = _both(_note(ntype, ORDER_ID), ORDER_SD, RECIPIENTS["도면"], phone)
    assert url == f"/erp/drawing-workbench/{ORDER_ID}" and _route_ok(app, url)


def test_remake_board_is_not_drawn_on_phone_shipment():
    """폰 표면에서 재시공 묶음을 그리지 않는다는 전제를 묶어 둔다 — 그리게 되면 폰 주소도 묶음으로 바꿀 수 있다."""
    src = (ROOT / "foms/web/shipment/dashboard.py").read_text(encoding="utf-8")
    assert "remake_board=(None if (freelancer_viewer or ship_omit_pc_table)" in src


@pytest.mark.parametrize("who", ["영업", "관리자", "출고"])
def test_remake_alert_without_order_opens_shipment_tab_as_before(app, who):
    url = _both(_note("REMAKE_MADE", None), None, RECIPIENTS[who], False)
    assert url == "/erp/shipment" and _route_ok(app, url)


def test_remake_alert_to_production_team_keeps_production_address():
    url = _both(_note("REMAKE_TO_FACTORY", ORDER_ID), ORDER_SD, RECIPIENTS["생산"], False)
    assert url == f"/erp/production/home?order={ORDER_ID}"


# ── 7. 남은 다섯 가지(생산 불량 · 명세서 · 상담 보고 · 작업 처리기 · AS 도면) — 그 주문 · 그 알림까지 ──────────────────


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("who", ["생산", "관리자", "영업"])
def test_defect_alert_names_the_order_on_the_defects_tab(app, who, phone, monkeypatch):
    monkeypatch.setattr("foms.services.datetime_kst.get_today_kst", lambda: datetime.date(2026, 12, 18))
    url = _both(_note("PRODUCTION_DEFECT_ALERT", ORDER_ID), ORDER_SD, NON_PARTNER[who], phone)
    assert url == f"/erp/production/home?tab=defects&order={ORDER_ID}" and _route_ok(app, url)


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize(("today", "expect_sheet"), [
    (datetime.date(2026, 12, 30), False),   # 12-17 알림 · 탭 기간 첫날 12-17 → 아직 탭에 있다
    (datetime.date(2026, 12, 31), True),    # 첫날이 12-18 로 밀려 탭에서 빠졌다 → 작업 시트
])
def test_defect_alert_older_than_tab_window_opens_that_order_sheet(app, phone, today, expect_sheet, monkeypatch):
    """'불량' 탭은 최근 14일만 보여서, 그보다 오래된 알림이면 빈 탭 대신 그 주문 작업 시트(12-18 판정 알림 2215)."""
    monkeypatch.setattr("foms.services.datetime_kst.get_today_kst", lambda: today)
    url = _both(_note("PRODUCTION_DEFECT_ALERT", ORDER_ID), ORDER_SD, NON_PARTNER["생산"], phone)
    want = f"/erp/production/sheet/{ORDER_ID}" if expect_sheet else f"/erp/production/home?tab=defects&order={ORDER_ID}"
    assert url == want and _route_ok(app, url)


def test_defect_alert_without_order_stays_on_the_defects_tab():
    assert _both(_note("PRODUCTION_DEFECT_ALERT", None), None, RECIPIENTS["생산"], True) == "/erp/production/home?tab=defects"


@pytest.mark.parametrize("phone", [True, False])
def test_statement_due_names_the_order(app, phone):
    url = _both(_note("PARTNER_STATEMENT_DUE", ORDER_ID), ORDER_SD, RECIPIENTS["CS"], phone)
    assert url == f"/erp/partner-statements?order={ORDER_ID}" and _route_ok(app, url)


def test_statement_due_without_order_opens_the_list():
    assert _both(_note("PARTNER_STATEMENT_DUE", None), None, RECIPIENTS["CS"], False) == "/erp/partner-statements"


@pytest.mark.parametrize("ntype", ["CS_MORNING_REPORT", "CS_PROMISE_OVERDUE", "WORKER_STALLED", "WORKER_RECOVERED"])
@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("who", ["관리자", "CS", "영업"])
def test_report_and_worker_alerts_open_the_bell_list_item(app, ntype, who, phone):
    url = _both(_note(ntype, None), None, NON_PARTNER[who], phone)
    assert url == "/erp/dashboard?open_notif=1" and _route_ok(app, url)


@pytest.mark.parametrize("ntype", ["CS_WEBHOOK_PENDING", "CS_INBOUND_MISSING", "CS_MEMO_PUBLIC", "CS_MEMO_UNVERIFIED",
                                   "CS_MODEL_CHANGED"])
def test_other_cs_agent_alerts_keep_the_cs_agent_screen(ntype):
    assert _both(_note(ntype, None), None, RECIPIENTS["관리자"], False) == "/admin/cs-agent"


def test_report_without_notification_id_opens_the_dashboard():
    note = _note("CS_MORNING_REPORT", None)
    note.id = None
    assert lt.notification_target(note, None, RECIPIENTS["관리자"], phone=False).url == "/erp/dashboard"


AS_FOCUS = f"/edit/{ORDER_ID}?open=erp-order&focus=as-drawing"


@pytest.mark.parametrize("phone", [True, False])
@pytest.mark.parametrize("who", ["영업", "CS", "관리자"])
def test_as_drawing_transferred_opens_the_as_drawing_group_for_sales_cs_admin(app, who, phone):
    url = _both(_note("AS_DRAWING_TRANSFERRED", ORDER_ID), ORDER_SD, NON_PARTNER[who], phone)
    assert url == AS_FOCUS and _route_ok(app, url)


def test_as_drawing_transferred_keeps_team_screens_for_drawing_production_shipment():
    for who, expected in (("도면", f"/erp/drawing-workbench/{ORDER_ID}"), ("생산", None), ("출고", None)):
        url = _both(_note("AS_DRAWING_TRANSFERRED", ORDER_ID), ORDER_SD, NON_PARTNER[who], False)
        assert "focus=as-drawing" not in url, who
        if expected:
            assert url == expected


def test_as_drawing_transferred_keeps_freelancer_phone_detail_and_partner_screen():
    note = _note("AS_DRAWING_TRANSFERRED", ORDER_ID)
    assert lt.notification_target(note, ORDER_SD, RECIPIENTS["영업"], phone=True, freelancer=True).url == f"/erp/orders/{ORDER_ID}/mobile"
    assert _both(note, None, RECIPIENTS["협력사"], False) == f"/partner/orders/{ORDER_ID}"


def test_as_drawing_transferred_without_order_opens_dashboard():
    assert _both(_note("AS_DRAWING_TRANSFERRED", None), None, RECIPIENTS["영업"], False) == "/erp/dashboard"


def test_edit_order_page_handles_focus_as_drawing_and_the_group_exists_on_both_surfaces():
    page = (ROOT / "templates/orders/edit_order.html").read_text(encoding="utf-8")
    assert "focusTarget === 'as-drawing'" in page and "'is-notif-focus'" in page
    branch = page.split("focusTarget === 'as-drawing'", 1)[1].split("bootstrap.Tab.getOrCreateInstance(btn).show()", 1)[0]
    # 주문 탭은 처음부터 열려 있어 shown.bs.tab 이 오지 않는다 — 이벤트에 기대면 짚기가 아예 안 돈다(12-18 로컬 실화면).
    assert "shown.bs.tab" not in branch
    # 폰은 묶음이 접힌 '사진/동영상' 칸 안에 있어 먼저 편다.
    assert "closest('.collapse')" in branch and "bootstrap.Collapse" in branch
    for name in ("erp_order_tab.html", "erp_order_tab_mobile.html"):  # PC · 폰 주문 탭 둘 다 묶음이 있어야 같은 주소가 된다
        assert 'id="erp-as-drawing-panel"' in (ROOT / "templates/orders/partials" / name).read_text(encoding="utf-8")
    css = (ROOT / "static/css/contexts/drawing/workbench-as.css").read_text(encoding="utf-8")
    assert ".dw-as-card.is-notif-focus" in css and 'style="' not in page.split("focusAsDrawing")[1][:600]


def test_partner_statements_js_reads_the_order_and_marks_the_row():
    js = (ROOT / "static/js/cs/partner-statements.js").read_text(encoding="utf-8")
    assert "data-ps-focus-order" in js and "function focusOrder" in js and "foms-ps__focus" in js and "data-ps-order" in js and "scrollIntoView" in js
    assert ".foms-ps__table tr.foms-ps__focus" in (ROOT / "static/css/contexts/cs/partner-statements.css").read_text(encoding="utf-8")


def test_bell_item_message_keeps_line_breaks_for_multiline_reports():
    css = (ROOT / "static/css/components/foms-notification-center.css").read_text(encoding="utf-8")
    block = css[css.index(".erp-mobile-notif-item__msg"):]
    assert "white-space: pre-line" in block[:block.index("}")]
