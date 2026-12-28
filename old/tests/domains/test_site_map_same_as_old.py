"""지도의 새 코드가 옛 함수와 같은 답을 내는지 본다. 비교용 주문을 심고 같은 주소를 옛 view 와 새 view 로 연다."""
from __future__ import annotations

import datetime
import itertools
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import urlencode

import pytest
import time_machine
from sqlalchemy import create_mock_engine
from sqlalchemy.dialects import postgresql, sqlite

from db import db_session
from foms.api import erp_map as old_map
from foms.areas.site_map.queries import as_orders, measure_orders
from foms.areas.site_map.routes import address, data, fallback, page
from foms.areas.site_map.schemas import map_filters
from foms.areas.site_map.service import as_pins, map_page, payload, snapshot
from foms.services import map_snapshot as old_snapshot
from foms.services.common import address_converter, map_generator
from foms.services.erp_shipment_settings import save_erp_shipment_settings
from models import User
from tests.support.session_login import login_user
from tools.qa.fixtures import _make_role_users, people
from tools.qa.fixtures import site_map as sample
from tools.qa.fixtures.completion import Desk

NOW = datetime.datetime.fromisoformat("2026-12-16T14:00:00+09:00")
NEW_VIEWS = {**page.NEW_VIEWS, **data.NEW_VIEWS, **fallback.NEW_VIEWS, **address.NEW_VIEWS}
#: endpoint → (옛 view, 새 view)
VIEWS = {name: (getattr(old_map, name.partition(".")[2]), view) for name, view in NEW_VIEWS.items()}
ENDPOINTS = {"/map_view": "erp_map.map_view", "/api/map_data": "erp_map.api_map_data",
             "/api/calculate_route": "erp_map.api_calculate_route", "/api/generate_map": "erp_map.api_generate_map"}
URL_LISTS = Path(sample.__file__).parents[1] / "urls"
#: 부를 때마다 달라지는 머리글.
_CHANGING = ("date", "x-request-id", "x-foms-req-diag", "server-timing", "set-cookie")


@pytest.fixture(autouse=True)
def _stopped_clock():
    """로그인부터 답까지 같은 시각에 돌린다."""
    with time_machine.travel(NOW, tick=False):
        yield


def plant(app, monkeypatch) -> dict[str, int]:
    """계정과 비교용 주문을 심고 {계정 이름: 사용자 번호}를 돌려준다. 주소 변환기는 시험이 끝나면 되돌아간다."""
    monkeypatch.setattr(address_converter, "FOMSAddressConverter", sample.FakeConverter)
    monkeypatch.setattr(old_map, "_converter_instance", sample.FakeConverter())
    users = _make_role_users(User, db_session, sample.LOGINS)
    admin = User(username="qa_admin", password="x", role="ADMIN", name="시험관리", is_active=True)
    db_session.add(admin)
    db_session.commit()
    ctx = SimpleNamespace(flask_app=app, db_session=db_session, users=users, user=admin)
    people.finish(ctx)
    save_erp_shipment_settings({"measurement_manager": [sample.SALES, sample.MEASURER]})
    desk = Desk(ctx)
    for part in (sample.seed_measure, sample.seed_edges, sample.seed_as, sample.seed_ship):
        part(desk)
    return {who: user.id for who, user in {**users, "admin": admin}.items()}


def same_ids(text: str) -> str:
    """지도 HTML 은 만들 때마다 이름이 달라진다. 나온 차례의 이름으로 바꾼다."""
    names: dict[str, str] = {}
    return re.sub(r"[0-9a-f]{32}", lambda found: names.setdefault(found.group(), f"이름{len(names)}"), text)


def answer(response) -> tuple:
    """답 하나를 견줄 수 있는 값으로 바꾼다."""
    headers = {key: value for key, value in response.headers.items() if key.lower() not in _CHANGING}
    return response.status_code, same_ids(response.get_data(as_text=True)), headers


def result(function, *args, **kwargs):
    """돌려준 값, 또는 난 예외의 종류와 글."""
    try:
        return function(*args, **kwargs)
    except Exception as error:  # noqa: BLE001 — 예외까지 같은지 본다
        return type(error), str(error)


def _listed(name: str) -> list[tuple[str, str]]:
    """주소 목록에서 (계정, 주소)를 읽는다. 계정이 없으면 관리자다."""
    rows = []
    for line in (URL_LISTS / name).read_text(encoding="utf-8").splitlines():
        if line.startswith(("/", "@")):
            who, _, url = line.partition(" ") if line.startswith("@") else ("@admin", "", line)
            rows.append((who[1:], url.partition(" =>")[0]))
    return rows


@pytest.fixture
def both(client, monkeypatch):
    """옛 view 와 새 view 로 같은 주소를 열어 같은지 보고 답 번호를 돌려준다."""
    users = plant(client.application, monkeypatch)

    def _open(who: str | None, url: str) -> int:
        endpoint = ENDPOINTS[url.partition("?")[0]]
        answers = []
        for view in VIEWS[endpoint]:
            monkeypatch.setitem(client.application.view_functions, endpoint, view)
            if who:
                login_user(client, db_session.get(User, users[who]))
            answers.append(answer(client.get(url)))
        was, now = answers
        if url.partition("?")[0] == "/map_view" and was[0] == 200:
            # 화면은 새 템플릿으로 그린다. 모양까지 같은지는 test_site_map_page_same_as_old.py 가 본다.
            assert now[0] == was[0], (who, url)
        else:
            assert now == was, (who, url)
        return was[0]

    return _open


def test_listed_urls_answer_the_same(both):
    assert {both(None, url) for url in ENDPOINTS} <= {302, 401}
    rows = _listed("site_map_read.txt")
    assert len(rows) > 80
    statuses = {both(who, url) for who, url in rows}
    assert {200, 302, 400, 403, 500} <= statuses


@pytest.mark.parametrize("dashboard", ["measurement", "as", "shipment", ""])
def test_mixed_filters_answer_the_same(both, dashboard):
    """담당 · 검색어 · 건수 · 날짜를 섞는다."""
    days = {"measurement": sample.DAY, "shipment": "2026-12-24"}
    for day, manager, search, limit, mine in itertools.product(
            (days.get(dashboard, ""), ""), ("", " 시험실측 "), ("", " 서울  시험로 ", "101호", "확인"), ("", "1", "-3"), ("", "1")):
        query = {"dashboard": dashboard, "date": day, "manager": manager, "q": search, "limit": limit, "mine": mine}
        assert both("measurer", "/api/map_data?" + urlencode({k: v for k, v in query.items() if v})) == 200


def test_broken_database_answers_the_same(both, monkeypatch):
    """조회가 깨져도 같은 모양으로 답한다."""
    for module in ("api.erp_map", "api.shipment.ship_map", "api.measurement.map", "api.cs.as_map", "areas.site_map.routes.data",
                   "areas.site_map.routes.fallback", "areas.site_map.routes.as_map", "areas.site_map.routes.ship_map"):
        monkeypatch.setattr(f"foms.{module}.get_db", lambda: 1 / 0)
    for path, dashboard in itertools.product(("/api/map_data", "/api/generate_map"), ("measurement", "as", "shipment", "")):
        if (path, dashboard) != ("/api/generate_map", "shipment"):
            assert both("admin", f"{path}?dashboard={dashboard}&date={sample.DAY}") == 500


DATES = (None, "", "  ", "2026-12-16", " 2026-12-16 ", "2026-12-16T10:00", "2026-13-99", "2026/12/16", "2026-1-2",
         "20261216", "2026.12.16", "가나다라-마바-사아", "2026-12", "2026-12-16-1", "2026-00-00")


def test_url_values_are_read_the_same(monkeypatch):
    for raw in DATES:
        assert map_filters._normalize_map_date(raw) == old_map._normalize_map_date(raw), raw
    assert map_filters._MAP_SCAN_MAX_LIMIT == old_map._MAP_SCAN_MAX_LIMIT
    for setting in (None, "", " ", "글", "7", "50", "51", " 900 ", "-1", "3.5"):
        monkeypatch.delenv("ERP_MAP_MAX_LIMIT", raising=False)
        if setting is not None:
            monkeypatch.setenv("ERP_MAP_MAX_LIMIT", setting)
        for raw, default in itertools.product((None, "", "0", "1", "-1", "x", "499", "501", "9999", 3), (100, 200, 500)):
            assert map_filters._resolve_map_limit(raw, default) == old_map._resolve_map_limit(raw, default), (setting, raw)


def _asking(dialect):
    """DB 종류를 정해 준 세션. None 이면 종류를 묻다가 예외가 난다."""
    def bind():
        if dialect is None:
            raise RuntimeError("DB 종류를 모름")
        return dialect if isinstance(dialect, SimpleNamespace) else create_mock_engine(f"{dialect}://", None)

    return SimpleNamespace(query=db_session.query, get_bind=bind)


def _sql(function, db, *args, **kwargs) -> tuple:
    """쿼리를 두 DB 의 글로 적은 것과 넣는 값."""
    query = result(function, db, *args, **kwargs)
    if isinstance(query, tuple):
        return query
    made = [query.statement.compile(dialect=dialect) for dialect in (postgresql.dialect(), sqlite.dialect())]
    return tuple((str(one), one.params) for one in made)


@pytest.mark.parametrize("dialect", ["postgresql", "sqlite", None, SimpleNamespace(), SimpleNamespace(dialect=SimpleNamespace(name=None))],
                         ids=["postgresql", "sqlite", "예외", "종류 없음", "빈 이름"])
def test_queries_ask_the_same(app, dialect):
    for day in DATES:
        assert measure_orders._measurement_date_variants(day) == old_snapshot._measurement_date_variants(day), day
    assert as_orders.load_as_bucket_id_sets(db_session, []) == old_snapshot._load_as_bucket_id_sets(db_session, []) == {}
    assert [as_pins._truncate_preview(text) for text in (None, 7, "글\n글", "글" * 61)] == [
        old_snapshot._truncate_preview(text) for text in (None, 7, "글\n글", "글" * 61)]
    db = _asking(dialect)
    for day, search, manager, dashboard in (
            *itertools.product(DATES, (None,), (None,), ("measurement", "as", None)),
            *itertools.product(("", "2026-12-16"), (None, " ", " 가 "), (None, " ", " 나 "), ("measurement", "as", None))):
        args = (day, search, manager, dashboard, 7)
        assert _sql(measure_orders.build_measurement_map_query, db, *args) == _sql(
            old_snapshot.build_measurement_map_query, db, *args), args
    for bucket, days, time in itertools.product(
            (None, " pending ", "visit_confirmed", "unassigned", "paid_unconfirmed", "zzz"),
            (None, " Weekday ", "weekend", "unknown", "any"), (None, " AM ", "pm", "evening", "any")):
        args, more = ("가", "나"), {"bucket": bucket, "avail_days": days, "avail_time": time}
        assert _sql(as_orders.build_as_incomplete_map_query, db, *args, **more) == _sql(
            old_snapshot.build_as_incomplete_map_query, db, *args, **more), more


SITES = (None, {}, {"address_full": " 서울 1 "}, {"address_full": "-", "address_main": " 서울 2 ", "address_detail": " 101호 "},
         {"address_full": " - ", "address_main": "서울 2", "address_detail": "-"}, {"address_full": "  ", "address_main": "  "},
         {"address_main": "서울 2", "address_detail": " - ", "address_note": "뒷문"}, {"address_full": 3, "address_main": 4})
ITEMS = (None, [], [{}], [{"product_name": "장"}], [{"name": "장"}, {}], [{"product_name": "", "name": "문"}, {}, {}], [{}, {"name": "장"}])
MANAGERS = (None, "시험하나", {"name": "시험하나"}, {"name": ""}, {"name": "시험하나", "names": ["시험하나", "시험둘"]}, {"names": ["시험둘"]})
SCHEDULES = (None, {}, {"measurement": {"date": "2026-12-16", "time": "14:00"}, "construction": {"date": "2026-12-30"}},
             {"measurement": {"date": ""}, "construction": None, "as_visit": {"availability": {"days": "weekend", "time": "pm"}}})
CUSTOMERS = (None, {}, {"name": "현장손님", "phone": "010-0000-0001"})


def _loose(number: int, **more) -> SimpleNamespace:
    """DB 에 넣지 않은 주문."""
    values = {"id": number, "customer_name": "시험손님", "phone": "010-0000-0000", "address": " 부산 1 ", "product": "붙박이장",
              "measurement_date": datetime.date(2026, 12, 1), "measurement_time": None, "scheduled_date": None,
              "completion_date": None, "received_date": "2026-12-01", "manager_name": None, "notes": None,
              "status": "MEASURE", "is_erp_order": True, "structured_data": {}, "lat": None, "lng": None,
              "geocode_status": None, "geocoded_at": None}
    return SimpleNamespace(**{**values, **more})


def _shapes() -> list[SimpleNamespace]:
    """접수 화면에 적은 꼴을 섞은 주문."""
    rows = []
    for number, (site, items, manager, schedule, customer) in enumerate(
            itertools.product(SITES, ITEMS, MANAGERS, SCHEDULES, CUSTOMERS), 1):
        sd = {"site": site, "items": items, "schedule": schedule, "parties": {"customer": customer, "manager": manager}}
        rows.append(_loose(number, structured_data=sd, is_erp_order=bool(number % 5), manager_name=("시험표", None)[number % 2]))
    return [*rows, _loose(0), _loose(0, structured_data=None), _loose(0, structured_data={"parties": None}),
            _loose(0, structured_data={"parties": None}, address=None)]


def test_order_cells_are_read_the_same():
    for order in _shapes():
        assert result(payload._extract_map_order_display, order) == result(old_map._extract_map_order_display, order), order
        assert result(snapshot._extract_order_display_fields, order) == result(
            old_snapshot._extract_order_display_fields, order), order


@pytest.mark.parametrize("manager", ["", "시험", "하나, 시험둘", "없음"])
@pytest.mark.parametrize("search", ["", "서울2", "뒷문", "현장손님", "부산 1", "17", "외 2개", "없음"])
def test_payload_filters_the_same(manager, search):
    orders = [order for order in _shapes()[::7] if not isinstance(((order.structured_data or {}).get("site") or {}).get("address_full"), int)]
    for limit in (None, 0, 1, 40):
        args = {"manager_filter": manager, "search_query": search, "result_limit": limit}
        assert payload.build_map_payload(orders, **args) == old_map._build_map_payload(orders, **args)


STATUSES = (None, "", "success", "pending", "failed", "address_error", " FAILED ", "zzz")
SPOTS = ((None, None), (37.1, None), (None, 127.1), (Decimal("37.10"), "127.1"), (0, 0), (37.100000001, 127.100000001), (37.1, 127.1))


def _placed() -> list[SimpleNamespace]:
    """좌표 · 좌표 상태 · 맡긴 때 · 주소를 섞은 주문."""
    return [_loose(number, lat=spot[0], lng=spot[1], geocode_status=status, geocoded_at=when, address=where, is_erp_order=False,
                   notes=("", "메모")[number % 2], received_date=(None, datetime.date(2026, 12, 2))[number % 2],
                   completion_date="2026-12-20", manager_name=("시험영업", "시험실측", "모르는이", "")[number % 4])
            for number, (spot, status, when, where) in enumerate(itertools.product(
                SPOTS, STATUSES, (None, sample.JUST_NOW, sample.LONG_AGO), ("서울  1", " 서울 1", "-", " ", None)), 1)]


def test_places_become_the_same_pins(app):
    # 끝의 넷: 자리만 같은 둘 · 어디와도 겹치지 않는 둘
    lone = ((38.1, "서울 갑"), (38.1, "서울 을"), (38.2, "서울 병"), (None, "서울 정"))
    orders = [*_placed(), *(_loose(9000 + number, lat=lat, lng=lat, address=where) for number, (lat, where) in enumerate(lone))]
    for enqueue in (True, False):
        new, old = (build(orders, enqueue_missing=enqueue) for build in (payload.build_map_payload, old_map._build_map_payload))
        assert new == old and bool(new["to_geocode"]) is enqueue
    save_erp_shipment_settings({"measurement_manager": [{"name": "시험영업", "sort_order": 1}]})
    for manager, options, colors in itertools.product((None, "시험", "없음"), (None, [], [{"name": "시험실측", "sort_order": 1}]), (True, False)):
        args = (orders, manager, options, colors)
        assert snapshot.build_measurement_snapshot(*args) == old_snapshot.build_measurement_snapshot(*args)
    for order, has_address in itertools.product(orders, (True, False)):
        args = (order, order.lat, order.lng, has_address)
        assert snapshot._canonicalize_geocode_status(*args) == old_snapshot._canonicalize_geocode_status(*args), order
    assert snapshot._canonicalize_geocode_status(_loose(1, geocode_status="address_error"), None, None, True) == "failed"


def _pins() -> list:
    """핀 갈래: 이름 길이 · 빈 값 · 태그 글 · 겹침 표시 · 담당 색 · 틀린 줄."""
    base = {"latitude": 37.1, "longitude": 127.1}
    return [
        {**base, "id": 1, "customer_name": "가나다라마바사아자차카타파하", "address": "<서울>\"1'", "status": "AS", "phone": "{x}", "manager_name": None},
        {**base, "id": 2, "customer_name": "나", "address": "서울  A", "status": "MEASURED", "received_date": "2026", "product": "장"},
        {**base, "id": 3, "customer_name": "", "address": " 서울 a", "status": None, "manager_bg_color": "#123456", "manager_bg_source": "palette"},
        {"latitude": 35.1, "longitude": 129.1, "address": "부산", "duplicate_group_size": 2, "duplicate_group_index": 1, "is_duplicate_location": True},
        {"latitude": 35.2, "longitude": 129.2, "address": "-", "duplicate_location_group_size": "3", "duplicate_location_group_index": 2,
         "duplicate_location_group_key": "35.2,129.2", "manager_bg_color": "#123456", "manager_bg_source": "default"},
        {"latitude": 35.2, "longitude": 129.2, "address": "주소없음", "duplicate_address_group_size": 2, "duplicate_address_group_index": 2,
         "duplicate_address_group_key": "주소", "status": "ZZZ", "manager_bg_color": "#fff", "manager_bg_source": "palette", "manager_text_color": " "},
        {"latitude": 36.0, "longitude": 128.0, "address": None, "customer_name": "가나다라마바사아"},
        {"latitude": 36.0, "longitude": 128.0, "customer_name": "가나다라마바사아자", "duplicate_group_size": 1},
        {"id": 9, "latitude": None, "longitude": 1.0}, {"id": 10, "latitude": 1.0}, "글",
    ]


def _page(maker, name: str, *args) -> object:
    page_made = result(getattr(maker(), name), *args)
    return same_ids(page_made.get_root().render()) if hasattr(page_made, "get_root") else page_made


@pytest.mark.parametrize("title", ["주문 지도", "<b>\"제목\" {a}", None])
def test_map_pages_are_drawn_the_same(title):
    makers = (map_page.FOMSMapGenerator, map_generator.FOMSMapGenerator)
    pins = _pins()
    for rows in (pins, None, [], pins[-3:], *([one] for one in pins[:8]), *itertools.combinations(pins[:8], 2)):
        new, old = (_page(maker, "create_map", list(rows) if rows else rows, title) for maker in makers)
        assert new == old
    new, old = (_page(maker, "create_empty_map", title) for maker in makers)
    assert new == old and "<html" in new


def test_map_page_parts_are_the_same():
    new, old = map_page.FOMSMapGenerator(), map_generator.FOMSMapGenerator()
    gaps = (0, .04, .05, .06, .1, .2, .5, .6, 1, 1.5, 2, 3)
    for spots in ([], [(1, None)], *([(0, 0), spot, (None, 9)] for gap in gaps for spot in ((gap, 0), (0, gap)))):
        rows = [{"latitude": lat, "longitude": lng} for lat, lng in spots]
        assert new._calculate_zoom_level(rows) == old._calculate_zoom_level(rows), spots
        assert new._calculate_center(rows) == old._calculate_center(rows), spots
    for status in {*re.findall(r"'([A-Z_]+)': +'#", Path(map_generator.__file__).read_text(encoding="utf-8")), None, "ZZZ"}:
        assert new._get_status_color(status) == old._get_status_color(status), status
    for row in ("글", {}, {"latitude": "글", "longitude": 1}, {"latitude": 1, "longitude": None}, {"latitude": 1.23456789, "longitude": 1},
                {"duplicate_group_key": "ㄱ", "address": "서울"}, {"address": " 주소없음 "}, {"address": " A  b "}):
        assert new._duplicate_group_key(row) == old._duplicate_group_key(row), row
    rows = _pins()
    assert new._prepare_marker_data(rows) == old._prepare_marker_data(rows)
