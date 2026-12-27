"""실측 현황의 화면 · 날짜 요약 · 날짜 없는 주문 · 도면 전달 단추가 옛 함수와 같은지 본다.

옛 view 와 새 view 를 같은 주소에 번갈아 끼우고, 답과 화면 틀에 넘긴 값과 DB 에 물은 글을 견준다.
저장하는 것은 ``test_measure_same_as_old_saves.py`` 가 본다.
"""
from __future__ import annotations

import inspect
import itertools
import json
import re
from datetime import datetime, timedelta
from types import SimpleNamespace

import pytest
import time_machine
from bs4 import BeautifulSoup
from sqlalchemy import event

from db import db_session, engine
from foms.api.measurement import routes as old_api
from foms.areas.measure.routes import api as new_api
from foms.areas.measure.routes import page as new_page
from foms.areas.measure.service import drawing_transfer_cta as new_cta
from foms.areas.measure.service import summary as new_summary
from foms.areas.measure.service import undated as new_undated
from foms.services import measurement_undated as old_undated
from foms.services.common import dashboard_cache
from foms.services.measurement import drawing_transfer_cta as old_cta
from foms.services.sales_commission.settings import load_settings, save_freelancer
from foms.web.measurement import dashboard as old_page
from models import Order, OrderAttachment, OrderFreelancerLink
from tests.domains.drawing_transfer_helpers import _create_order, _legacy_team_quest, _measure_assignee_quest
from tests.domains.test_measure_same_as_old_rows import NOW, _orders  # noqa: F401  (이름으로 부르는 준비물)
from tests.domains.test_measurement_sales_delivery_render import _assign, _create_delivery_order
from tests.services.integrations.test_naver_bulk_dispatch_measurement_strip import _naver_measured_today
from tests.support.fragver_fake_redis import FakeRedis
from tests.support.page_bones import bones
from tests.support.session_login import login_new_user, login_user
from tests.support.users import create_user

PAGE = "erp_measurement_dashboard.erp_measurement_dashboard"
SUMMARY = "erp_measurement.api_erp_measurement_summary"
UNDATED = "erp_measurement.api_erp_measurement_undated"
#: endpoint → (옛 view, 새 view)
VIEWS = {
    PAGE: (old_page.erp_measurement_dashboard, new_page.erp_measurement_dashboard),
    SUMMARY: (old_api.api_erp_measurement_summary, new_api.api_erp_measurement_summary),
    UNDATED: (old_api.api_erp_measurement_undated, new_api.api_erp_measurement_undated),
}
URLS = {PAGE: "/erp/measurement", SUMMARY: "/api/erp/measurement/summary", UNDATED: "/api/erp/measurement/undated"}
#: 새 템플릿 → 그 자리의 옛 템플릿
TEMPLATES = {
    "measure/page.html": "measurement/dashboard.html",
    "measure/fragment.html": "measurement/partials/dashboard_fragment.html",
}
#: 부를 때마다 달라지는 머리글.
CHANGING = ("date", "x-request-id", "x-foms-req-diag", "server-timing", "set-cookie")


@pytest.fixture(autouse=True)
def _stopped_clock(app):  # noqa: ARG001  (DB 를 먼저 비우고 나서 주문을 넣는다)
    with time_machine.travel(NOW, tick=False):
        yield


def _open(value):
    """주문은 붙인 칸까지 모두 풀고, 다른 표의 것은 이름과 번호로 바꾼다."""
    if isinstance(value, Order):
        held = {key: _open(item) for key, item in vars(value).items() if key not in ("_sa_instance_state", "schedule_dates")}
        held["schedule_dates"] = [(row.kind, row.date, row.source) for row in vars(value).get("schedule_dates", ())]
        return held
    if hasattr(value, "_sa_instance_state"):
        return type(value).__name__, value.id
    if isinstance(value, dict):
        return {key: _open(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_open(item) for item in value]
    return value


def _headers(response) -> dict:
    """걸린 시간은 숫자만 지운다. 어느 조각을 쟀는지는 남는다."""
    return {
        key: re.sub(r"\d+(\.\d+)?", "0", value) if key.upper().startswith("X-") else value
        for key, value in response.headers.items() if key.lower() not in CHANGING
    }


@pytest.fixture
def ask(client, monkeypatch):
    """옛 view 와 새 view 를 같은 주소로 부르고, 같은지 본 뒤 옛 쪽의 (답, 화면 틀에 넘긴 것)을 돌려준다."""
    given: list = []
    asked: list = []
    drawing = {"on": False}

    def _keep_given(real):
        def _render(template, **values):
            given.append((TEMPLATES.get(template, template), {key: _open(value) for key, value in values.items()}))
            return real(template, **values) if drawing["on"] else TEMPLATES.get(template, template)
        return _render

    for module in (old_page, new_page):
        monkeypatch.setattr(module, "render_template", _keep_given(module.render_template))

    def _keep_asked(_conn, _cursor, statement, params, *_rest):
        asked.append((statement, repr(params)))

    def _once(endpoint, view, query, headers):
        monkeypatch.setitem(client.application.view_functions, endpoint, view)
        client.delete_cookie("foms_partner_org")  # 앞 주소에서 고른 협력사가 남으면 뒤 주소들이 모두 0줄이 된다.
        given.clear()
        asked.clear()
        response = client.get(URLS[endpoint] + query, headers=headers)
        body = response.get_json() if response.is_json else response.get_data(as_text=True)
        headers = _headers(response)
        if drawing["on"]:  # 스타일과 스크립트를 떼어 냈으므로 길이와 ETag 는 다르고, 접힌 줄은 style 대신 hidden 을 쓴다.
            body = bones(body, unseen=("hidden",))
            for name in ("Content-Length", "ETag"):
                headers.pop(name, None)
        return (response.status_code, body, headers), list(given), list(asked)

    def _ask(endpoint, query="", *, draw=False, headers=None):
        drawing["on"] = draw
        old, new = VIEWS[endpoint]
        _once(endpoint, old, query, headers)  # 처음 한 번만 읽는 설정을 먼저 읽혀 둔다.
        was, now = _once(endpoint, old, query, headers), _once(endpoint, new, query, headers)
        for part, before, after in zip(("답", "화면 틀에 넘긴 것", "DB 에 물은 글"), was, now, strict=True):
            assert after == before, (part, endpoint, query)
        return was[0], was[1]

    event.listen(engine, "before_cursor_execute", _keep_asked)
    yield _ask
    event.remove(engine, "before_cursor_execute", _keep_asked)


def test_old_and_new_views_are_really_different_code():
    """``__module__`` 은 둘 다 옛 이름이라 믿을 수 없다. 함수가 적힌 파일을 본다."""
    for old, new in VIEWS.values():
        assert "/foms/areas/measure/routes/" in inspect.unwrap(new).__code__.co_filename.replace("\\", "/")
        assert "/areas/" not in inspect.unwrap(old).__code__.co_filename.replace("\\", "/")


def test_only_the_new_view_runs_the_new_inside(client, monkeypatch):
    login_new_user(client, "qa_admin", "ADMIN")
    for endpoint, module, inside in (
        (PAGE, new_page, "build_screen"), (SUMMARY, new_api, "upcoming_days"), (UNDATED, new_api, "build_measurement_undated_payload"),
    ):
        called = []
        real = getattr(module, inside)
        monkeypatch.setattr(module, inside, lambda *a, _real=real, _called=called, **k: _called.append(1) or _real(*a, **k))
        for view, times in zip(VIEWS[endpoint], (0, 1), strict=True):
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            assert client.get(URLS[endpoint]).status_code == 200
            assert len(called) == times


# ---------------------------------------------------------------- 화면

@pytest.fixture
def _busy(_orders):  # noqa: F811
    """주문에 동행 전달 · 네이버 주문 · 두 달 넘게 지난 끝난 주문을 더한다."""
    numbers = [order_id for order_id, in db_session.query(Order.id).filter(Order.measurement_date == "2026-12-16").order_by(Order.id)]
    for place, order_id in enumerate(numbers[:4]):
        _assign(_create_delivery_order(customer_name=f"시험전달{place}"), order_id, ref_date="2026-12-16", delivered=place == 1)
    _naver_measured_today("2026-12-16", customer="시험손님가")
    old_day = datetime(2026, 8, 3, 9, 0)
    for number in range(3):
        db_session.add(Order(
            received_date="2026-08-01", customer_name=f"시험지난손님{number}", phone="010-0000-7777", address="서울 시험구 7", product="붙박이장",
            status="COMPLETED", measurement_date="2026-08-05", is_erp_order=True, created_at=old_day, structured_updated_at=old_day,
            structured_data={"schedule": {"measurement": {"date": "2026-08-05"}}, "workflow": {"stage": "COMPLETED"}}))
    db_session.commit()


QUERIES = (
    "", "?mine=1", "?mine=0", "?date=2026-12-16", "?date=2026-12-16&mine=1", "?date=2026-11-01&focus_order=1", "?date=2026-12-16&focus_order=99999",
    "?focus_order=글자", "?date=2026-12-16&manager_filter=시험담당1", "?date=2026-12-16&manager_filter=없는사람", "?q=시험손님1", "?q=시험손님1&date=2026-12-16",
    "?q=%20%20", "?date_from=2026-12-16&date_to=2026-12-28", "?date_from=2026-08-01&date_to=2026-08-31", "?date_from=2026-08-01&date_to=2026-12-20&mine=1",
    "?date_from=2026-12-28&date_to=2026-12-16", "?date_from=2026-13-99&date_to=2026-12-28", "?date_from=2026-08-01", "?date=못읽는글", "?date=2026-12-16&partner_org=1",
    "?partner_org=all&date=2026-12-16", "?partner_org=글자", "?open_map=1&date=2026-12-16&q=시험", "?view=fragment&date=2026-12-16", "?foms_shell=1&date=2026-12-16",
)


def _people(client) -> dict:
    """관리자 · 이름이 주문에 적힌 영업 · 보기만 하는 사람 · 협력사 · 켜진 프리랜서."""
    users = {
        "관리자": create_user("qa_admin", "시험관리자", role="ADMIN", team="CS"),
        "영업": create_user("qa_mine", "시험담당1", role="STAFF", team="SALES"),
        "보기만": create_user("qa_view", "시험보기", role="VIEWER", team=None),
        "협력사": create_user("qa_partner", "시험협력", role="PARTNER", team=None, partner_org_id=1),
        "프리랜서": create_user("qa_free", "시험담당2", role="STAFF", team="SALES"),
    }
    save_freelancer(db_session, users["프리랜서"].id, {
        "match_name": "시험담당2", "start_month": "2020-01", "tax_type": "NONE", "active": True},
        base_version=load_settings(db_session)[0], actor_user_id=None)
    # 프리랜서의 "내 주문"은 이름이 아니라 연결 표가 정한다.
    for order_id, in db_session.query(Order.id).filter(Order.manager_name == "시험담당2").order_by(Order.id).all():
        db_session.add(OrderFreelancerLink(order_id=order_id, user_id=users["프리랜서"].id, relation="MANAGER"))
    db_session.commit()
    # 요청이 끝나면 세션이 닫힌다. 로그인에 쓸 값만 담아 둔다.
    return {who: SimpleNamespace(id=user.id, username=user.username, role=user.role) for who, user in users.items()}


#: 휴대폰 틀을 켰는지, 어떤 기기와 창인지.
PHONE, PC = {"foms_ptr": "coarse", "foms_vw": "narrow"}, {"foms_ptr": "fine", "foms_vw": "wide"}
SHELL = {"X-FOMS-ERP-Shell": "1"}


def _screen_of(client, monkeypatch, users, *, phone_shell: bool, device: dict) -> None:
    monkeypatch.setenv("ERP_MOBILE_V2_ENABLED", "true" if phone_shell else "false")
    monkeypatch.setenv("FOMS_V3_SHELL_COHORT", ",".join(str(user_id) for user_id in users))
    for name in ("foms_ptr", "foms_vw"):
        client.delete_cookie(name)
    for name, value in device.items():
        client.set_cookie(name, value)


@pytest.mark.parametrize("who", ["관리자", "영업", "보기만", "협력사", "프리랜서"])
@pytest.mark.usefixtures("_busy")
def test_screen_gets_the_same_values(client, monkeypatch, ask, who):
    users = _people(client)
    login_user(client, users[who])
    ids = [user.id for user in users.values()]
    shown = []
    for phone_shell, device in ((False, {}), (True, PHONE), (True, PC), (False, PHONE)):
        _screen_of(client, monkeypatch, ids, phone_shell=phone_shell, device=device)
        for query in QUERIES if (phone_shell, device) == (True, PHONE) else QUERIES[3:16:3]:
            (status, *_rest), given = ask(PAGE, query)
            shown.append((query, status, given))
    if who == "협력사":
        assert not any(given for *_rest, given in shown)  # 이 화면에 들어오지 못한다.
        return
    values = [given[0][1] for *_rest, given in shown if given]
    assert {status for _query, status, _given in shown} >= {200, 302}
    assert len({len(value["rows"]) for value in values}) > 3
    assert any(value["mobile_queue_rows"] for value in values) and any(not value["mobile_queue_rows"] for value in values)
    assert any(value["tablet_card_view"] for value in values)
    assert any(value["measurement_visit_date"] for value in values) and any(not value["measurement_visit_date"] for value in values)
    # 동행 전달과 네이버 띠는 남의 주문이라 프리랜서에게는 없다.
    seen_by_all = who != "프리랜서"
    assert any(value["sales_delivery_visible_total"] for value in values) is seen_by_all
    assert any(value["bulk_dispatch"] for value in values) is seen_by_all
    assert any(value["can_mark_measurement_visit"] for value in values) is (who != "보기만")


@pytest.mark.usefixtures("_busy")
def test_drawn_page_and_fragment_are_the_same(client, monkeypatch, ask):
    users = _people(client)
    login_user(client, users["관리자"])
    names, words = set(), set()
    for phone_shell, device in ((False, PC), (True, PHONE)):
        _screen_of(client, monkeypatch, [user.id for user in users.values()], phone_shell=phone_shell, device=device)
        for query, headers in (("?date=2026-12-16", None), ("?date=2026-12-16&view=fragment", SHELL), ("?foms_shell=fragment&q=시험손님", SHELL)):
            (status, body, _headers_), given = ask(PAGE, query, draw=True, headers=headers)
            assert status == 200 and any("시험손님" in bone for bone in body if isinstance(bone, str))
            names.add(given[0][0])
            words.update(bone for bone in body if isinstance(bone, str))
    assert names == {"measurement/dashboard.html", "measurement/partials/dashboard_fragment.html"}
    assert "모든 날짜에서 찾기" in words  # 휴대폰에서 찾았을 때만 나오는 줄도 견주었다.


def _photo_places(html: str) -> list[dict]:
    """상세에 놓인 실측 사진 칸이 크게 보는 창에 넘기는 값."""
    return [{key: value for key, value in place.attrs.items() if key.startswith("data-") and key != "data-meas-photo"}
            for place in BeautifulSoup(html, "html.parser").select(".dw-attach-thumb")]


@pytest.mark.usefixtures("_busy")
def test_detail_photos_hand_over_the_same_values(client, monkeypatch):
    """사진을 누르면 여는 창은 이 값만 보고 그림을 찾는다."""
    login_user(client, _people(client)["관리자"])
    order = db_session.query(Order).filter(Order.measurement_date == "2026-12-16", Order.is_erp_order.is_(True)).order_by(Order.id).first()
    order.structured_data = {**(order.structured_data or {}), "items": [{"product_name": "붙박이장"}, {"product_name": "신발장"}]}
    for name, item_index in (("앞.png", 0), ("옆.png", 0), ("신발장.png", 1)):
        db_session.add(OrderAttachment(
            order_id=order.id, filename=name, file_type="image", category="measurement", item_index=item_index, storage_key=f"orders/{name}"))
    order_id = order.id
    db_session.commit()
    seen = []
    for view in VIEWS[PAGE]:
        monkeypatch.setitem(client.application.view_functions, PAGE, view)
        seen.append(_photo_places(client.get(f"{URLS[PAGE]}?date=2026-12-16").get_data(as_text=True)))
    assert seen[1] == seen[0]
    assert [place["data-filename"] for place in seen[0]] == ["앞.png", "옆.png", "신발장.png"]
    assert {place["data-group-key"] for place in seen[0]} == {f"measure_detail_{order_id}_item_0", f"measure_detail_{order_id}_item_1"}
    assert all(place["data-view-url"] and place["data-download-url"] for place in seen[0])


@pytest.mark.usefixtures("_busy")
def test_strip_and_caps_follow_the_same_switches(client, monkeypatch, ask):
    """네이버 띠를 끈 때, 표와 전달을 상한으로 자른 때."""
    login_user(client, _people(client)["관리자"])
    from foms.areas.measure.service import delivery, main_rows, screen
    for module in (old_page, screen):
        monkeypatch.setattr(module, "is_naver_bulk_dispatch_enabled", lambda: False)
    for module in (old_page, delivery):
        monkeypatch.setattr(module, "MEASUREMENT_SALES_DELIVERY_CAP", 2)
    from foms.services import measurement_read_model as old_model
    for module in (old_page, old_model, main_rows, screen):
        monkeypatch.setattr(module, "MEASUREMENT_MAIN_DISPLAY_CAP", 3)
    _answer, given = ask(PAGE, "?date=2026-12-16")
    values = given[0][1]
    assert values["naver_bulk_dispatch_enabled"] is False and values["sales_delivery_truncated"] is True
    assert values["main_rows_truncated"] is True and values["main_rows_display_cap"] == 3 == len(values["rows"])


@pytest.mark.usefixtures("_busy")
def test_kept_slices_have_the_same_names_and_values(client, monkeypatch, ask):
    """담아 두는 이름이 다르면 옛것과 새것이 서로 담아 둔 값을 못 쓴다."""
    users = _people(client)
    monkeypatch.setattr(dashboard_cache, "is_dashboard_micro_cache_enabled", lambda: True)
    for who, query in itertools.product(("관리자", "영업", "프리랜서"), ("", *QUERIES[3:6], *QUERIES[10:15], "?date=2026-12-16&partner_org=1")):
        login_user(client, users[who])
        client.get(URLS[PAGE] + query)  # 로그인한 뒤 첫 요청은 담아 둔 것을 비운다.
        kept = []
        for view in VIEWS[PAGE]:
            fake = FakeRedis()
            seconds: dict = {}
            real = fake.setex
            monkeypatch.setattr(fake, "setex", lambda key, ttl, value, _real=real, _seconds=seconds: _seconds.update({key: ttl}) or _real(key, ttl, value))
            monkeypatch.setattr(dashboard_cache, "get_dashboard_redis", lambda _fake=fake: _fake)
            monkeypatch.setitem(client.application.view_functions, PAGE, view)
            status = client.get(URLS[PAGE] + query).status_code
            kept.append(({key: json.loads(value) if value[:1] in "[{" else value for key, value in fake.kv.items() if ":measurement:" in key},
                         {key: ttl for key, ttl in seconds.items() if ":measurement:" in key}))
        assert kept[1] == kept[0], (who, query)
        # 프리랜서가 남의 주문을 짚으면 404 다.
        assert status == 404 and who == "프리랜서" or len(kept[0][0]) == 3 == len(kept[0][1])
        # 마지막에 새것이 담은 값을 옛것도 새것도 꺼내 쓴다.
        ask(PAGE, query)


# ---------------------------------------------------------------- 날짜 요약

SHEETS = (
    {}, {"site": None, "parties": None, "schedule": None}, {"site": {"address_full": "서울 시험로 1"}}, {"site": {"address_full": "  서울 시험로 2 "}},
    {"site": {"address_full": "-", "address_main": " 부산 시험로 3 ", "address_detail": " 101호 "}}, {"site": {"address_full": " - ", "address_main": "부산"}},
    {"site": {"address_full": "", "address_main": "대구 시험로 4", "address_detail": "-"}}, {"site": {"address_full": "  ", "address_main": "대구 시험로 5", "address_detail": "  "}},
    {"site": {"address_main": "대구 시험로 6"}}, {"site": {"address_main": "  ", "address_detail": "202호"}}, {"site": {"address_detail": "203호"}}, {"site": {"address_main": "-", "address_detail": " - "}},
    {"site": {"address_full": "서울 시험로 7", "address_main": 7, "address_detail": 101}}, {"site": {"address_main": "", "address_detail": 101}},
    {"parties": {"customer": None}}, {"parties": {"customer": {"name": ""}}}, {"parties": {"customer": {"name": "문서손님"}}},
    {"schedule": {"measurement": {"time": "오후 3시"}}}, {"schedule": {"measurement": {"time": ""}}},
)


@pytest.fixture
def _sheets(_orders):  # noqa: F811
    for place, (sheet, is_erp) in enumerate(itertools.product(SHEETS, (True, False))):
        db_session.add(Order(
            received_date="2026-12-01", customer_name="" if place % 7 == 0 else f"시험칸손님{place}", phone="010-0000-8888",
            address="" if place % 5 == 0 else "인천 시험구 8", product="붙박이장", status="MEASURE", measurement_date="2026-12-18",
            measurement_time=(None, "10:00", "오전")[place % 3], is_erp_order=is_erp, structured_data=sheet, is_regional=(True, False, None)[place % 3]))
    db_session.commit()


@pytest.mark.parametrize("now", [NOW, NOW + timedelta(days=9)], ids=["평소", "해를 넘김"])
@pytest.mark.usefixtures("_sheets")
def test_summary_is_the_same(client, ask, now):
    users = _people(client)
    counts = set()
    with time_machine.travel(now, tick=False):
        for (who, user), query in itertools.product(users.items(), ("", "?mine=1", "?mine=0", "?mine=1&focus_order=1")):
            login_user(client, user)
            (status, body, _), _given = ask(SUMMARY, query)
            assert status == (403 if who == "협력사" else 200)
            if status == 200:
                counts.add(sum(day["count"] for day in body["panel_dates"]))
                assert len(body["panel_dates"]) == 15 and any(day["is_holiday"] for day in body["panel_dates"])
    assert len(counts) > 2


@pytest.mark.usefixtures("_orders")
def test_summary_is_cut_and_warned_the_same(client, monkeypatch, ask, caplog):
    login_new_user(client, "qa_admin", "ADMIN")
    for cap in (1, 5, 5000):
        for module in (old_api, new_summary):
            monkeypatch.setattr(module, "MEASUREMENT_PANEL_SAFETY_CAP", cap)
        caplog.clear()
        ask(SUMMARY)
        warned = [record.getMessage() for record in caplog.records if "safety cap" in record.getMessage()]
        assert len(warned) == (3 if cap < 5000 else 0) and len(set(warned)) <= 1  # 옛것 두 번 · 새것 한 번


# ---------------------------------------------------------------- 날짜 없는 주문

@pytest.mark.usefixtures("_orders")
def test_undated_answer_is_the_same(client, monkeypatch, ask):
    users = _people(client)
    totals = set()
    for cap in (3, 500):
        for module in (old_undated, new_undated):
            monkeypatch.setattr(module, "MEASUREMENT_UNDATED_DISPLAY_CAP", cap)
        for (who, user), query in itertools.product(users.items(), (
            "", "?mine=1", "?mine=0", "?q=%20시험손님1%20", "?q=없는말", "?manager_filter=%20시험담당1%20", "?q=시험손님&manager_filter=시험담당1&mine=1",
        )):
            login_user(client, user)
            (status, body, _), _given = ask(UNDATED, query)
            assert status == (403 if who == "협력사" else 200)
            if status == 200:
                totals.add((body["data"]["total"], body["data"]["truncated"]))
    assert len(totals) > 4 and {cut for _total, cut in totals} == {True, False}


def test_lists_are_closed_the_same_to_strangers(ask):
    for endpoint in VIEWS:
        (status, *_rest), given = ask(endpoint)
        assert status in (302, 401) and not given


# ---------------------------------------------------------------- 도면 전달 단추

def test_drawing_transfer_button_is_the_same(app):
    people = [None, create_user("qa_admin", role="ADMIN", team="CS"), create_user("qa_mine", "시험담당1", team="SALES"),
              create_user("qa_draw", team="DRAWING"), create_user("qa_view", role="VIEWER")]
    quests = {
        "없음": None, "빈 목록": [], "담당 승인": [_measure_assignee_quest()], "이름으로 적힌 단계": [_measure_assignee_quest("실측")],
        "팀 승인": [_legacy_team_quest()], "다른 단계": [_measure_assignee_quest("DRAWING")],
        "끝남": [{**_measure_assignee_quest(), "status": "COMPLETED"}],
    }
    orders = [
        _create_order(stage=stage, quests=quest, status=status, manager_name=manager, **more)
        for stage, quest, status, manager, more in itertools.product(
            ("MEASURE", "실측", "DRAWING", "도면", None, "모르는 단계"), quests.values(), ("MEASURE", "AS_RECEIVED", "COMPLETED"),
            ("시험담당1", None), ({}, {"erp_stage_code": "DRAWING"}))
    ]
    orders += [_create_order(structured_data=None), *(_create_order(structured_data={
        "workflow": {"stage": "MEASURE"}, "quests": [_measure_assignee_quest()],
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1", "transitions": [{"to": status}]}]},
    }) for status in ("RECEIVED", "IN_PROGRESS", "COMPLETED"))]
    seen = set()
    for order, user in itertools.product(orders, people):
        was, now = old_cta._build_one(db_session, order, user), new_cta._build_one(db_session, order, user)
        assert now == was
        seen.add((was["visible"], was["enabled"], was["blocked_reason"]))
    for user in people:
        for given in (orders, None):
            assert new_cta.build_drawing_transfer_ctas(db_session, given, user) == old_cta.build_drawing_transfer_ctas(db_session, given, user)
    assert (False, False, "") in seen and (True, True, "") in seen and len(seen) > 3
