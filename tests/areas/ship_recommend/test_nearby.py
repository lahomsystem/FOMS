"""가까운 일정을 고르는 셈이 옛 코드와 같은 차례 · 같은 값을 주는지 본다."""

from __future__ import annotations

import copy
import json
import threading
from concurrent.futures import Future
from types import SimpleNamespace
from typing import Any

import pytest
import time_machine
from sqlalchemy import event, insert

from db import db_session, engine
from foms.areas.ship_recommend.service import nearby as new_nearby
from foms.areas.ship_recommend.service import nearby_items as new_items
from foms.areas.ship_recommend.service import nearby_targets as new_targets
from foms.services import schedule_recommendations as old
from models import Order, OrderScheduleDate
from tests.areas.ship_recommend.compare import NOW, TODAY, first_difference, one_worker

START = (37.5, 127.0)


class Map:
    """주소마다 정해 둔 좌표와 길을 주는 가짜 지도."""

    def __init__(self, places: dict[str, Any], routes: dict[float, Any] | None = None):
        self.places, self.routes = places, routes or {}
        self.calls: list[tuple] = []

    def analyze_address(self, address: str) -> tuple:
        self.calls.append(("address", address))
        place = self.places.get(address)
        if isinstance(place, Exception):
            raise place
        return (*(place or (None, None)), "", None)

    def calculate_route(self, *points: float, timeout: float | None = None) -> dict[str, Any]:
        self.calls.append(("route", points, timeout))
        info = self.routes.get(points[2], {"status": "success", "distance_km": 4.5, "duration_min": 12})
        if isinstance(info, Exception):
            raise info
        return dict(info)


class _Finished(Future):
    """끝난 답을 가져갔는지 알려 주는 일감."""

    def __init__(self) -> None:
        super().__init__()
        self.taken = threading.Event()

    def result(self, timeout: float | None = None) -> Any:
        self.taken.set()
        return super().result(timeout)


class InTurn:
    """맡은 일을 정해 둔 차례로 끝내는 가짜 스레드 묶음. 앞의 답을 가져간 뒤에야 다음 일을 끝낸다.

    좌표를 찾을 때만 쓰인다. 그다음 길을 찾을 때 달라고 하면 일꾼 하나짜리를 내준다.
    """

    def __init__(self, turns: list[int]) -> None:
        self.turns = turns
        self.jobs: list[tuple] = []
        self.helper = threading.Thread(target=self._finish_all, daemon=True)

    def __call__(self, max_workers: int) -> Any:
        return one_worker(max_workers) if self.jobs else self

    def __enter__(self) -> "InTurn":
        return self

    def __exit__(self, *_error: Any) -> None:
        self.helper.join()

    def submit(self, work: Any, *args: Any) -> Future:
        future = _Finished()
        self.jobs.append((future, work, args))
        if len(self.jobs) == len(self.turns):
            self.helper.start()
        return future

    def _finish_all(self) -> None:
        for turn in self.turns:
            future, work, args = self.jobs[turn]
            future.set_result(work(*args))
            future.taken.wait(timeout=5)


def _run(function: Any, make_map: Any, **values: Any) -> dict[str, Any]:
    """함수를 한 번 불러 답 · 넘긴 값이 바뀐 모습 · 경고 · 바깥에 물은 것을 모은다."""
    values, converter, warnings = copy.deepcopy(values), make_map(), []
    with time_machine.travel(NOW, tick=False):
        answer = function(
            converter=converter, log_warning=lambda text, *args: warnings.append(text % args), **values
        )
    return {
        "answer": answer, "values": values, "warnings": sorted(warnings), "calls": sorted(converter.calls, key=repr),
    }


def _same(old_function: Any, new_function: Any, make_map: Any, **values: Any) -> dict[str, Any]:
    before = _run(old_function, make_map, **values)
    after = _run(new_function, make_map, **values)
    for part in before:
        assert after[part] == before[part], first_difference(part, before[part], after[part])
    return after


def _item(number: int, address: str, date: Any = "2031-03-10", at: tuple | None = None) -> dict[str, Any]:
    item = {"id": number, "customer_name": f"손님{number}", "address": address, "date": date, "type": "시공"}
    return {**item, "_db_lat": at[0], "_db_lng": at[1]} if at else item


def _near(items: list[dict], make_map: Any, ref_date: Any = TODAY) -> dict[str, Any]:
    return _same(
        old.compute_nearby_success_payload, new_nearby.compute_nearby_success_payload, make_map,
        valid_items=items, start_lat=START[0], start_lng=START[1], ref_date=ref_date, route_timeout_sec=2.5,
    )


SPREAD = [_item(n, f"서울 {n}", f"2031-03-{20 - n:02d}", (37.5 + n / 100, 127.0)) for n in range(1, 9)]
NEARBY_CASES = {
    "후보 없음": ([], TODAY),
    "다섯보다 많음": (SPREAD, TODAY),
    "같은 날짜가 여럿": ([{**item, "date": "2031-03-10"} for item in SPREAD], TODAY),
    "모두 기준일": ([{**item, "date": TODAY} for item in SPREAD[:3]], TODAY),
    "날짜가 없거나 이상함": (
        [{**SPREAD[0], "date": None}, {**SPREAD[1], "date": "미정"}, SPREAD[2], {**SPREAD[3], "date": ""}], TODAY,
    ),
    "읽을 날짜가 하나도 없음": ([{**SPREAD[0], "date": None}, {**SPREAD[1], "date": "미정"}], TODAY),
    "지난 날짜": ([{**SPREAD[0], "date": "2031-01-01"}, SPREAD[1]], TODAY),
    "기준일을 못 읽음": (SPREAD, "언젠가"),
    "기준일 없음": (SPREAD, None),
    "모두 반경 밖": ([_item(1, "먼 곳", at=(35.0, 127.0)), _item(2, "더 먼 곳", at=(34.0, 127.0))], TODAY),
    "반경 안팎이 섞임": ([_item(1, "먼 곳", at=(35.0, 127.0)), *SPREAD[:2]], TODAY),
    "출발지와 같은 자리": ([_item(1, "여기", at=START), _item(2, "여기도", at=START)], TODAY),
    "번호가 같은 후보": ([SPREAD[0], {**SPREAD[1], "id": 1}], TODAY),
}


@pytest.mark.parametrize("name", NEARBY_CASES)
def test_nearby_order_is_same(monkeypatch, name: str) -> None:
    for module in (old, new_nearby):
        monkeypatch.setattr(module, "ThreadPoolExecutor", one_worker)
    items, ref_date = NEARBY_CASES[name]
    _near(items, lambda: Map({}), ref_date)


def test_same_distance_keeps_finishing_order(monkeypatch) -> None:
    """거리도 날짜도 같으면 좌표를 먼저 찾은 후보가 앞선다."""
    names = [f"서울 {letter}" for letter in "가나다라"]
    for module in (old, new_nearby):
        monkeypatch.setattr(module, "ThreadPoolExecutor", InTurn([3, 1, 2, 0]))
    result = _near(
        [_item(n, name) for n, name in enumerate(names, 1)],
        lambda: Map(dict.fromkeys(names, (37.51, 127.0))),
    )
    assert [item["id"] for item in result["answer"]["by_distance"]] == [4, 2, 3, 1]


def test_addresses_are_looked_up_as_before() -> None:
    """못 찾은 주소에만 '경기' 를 붙여 다시 묻고, 묻다가 실패한 후보는 경고를 남기고 뺀다."""
    items = [
        _item(1, "어느 읍 1"), _item(2, "경기 없는 곳"), _item(3, "서울 고장"), _item(4, "서울 있음"),
        _item(5, "어디에도 없는 곳"), _item(6, "저장됨", at=(37.52, 127.0)),
    ]
    places = {"경기 어느 읍 1": (37.51, 127.0), "서울 있음": (37.53, 127.0), "서울 고장": RuntimeError("고장")}
    result = _near(items, lambda: Map(places))
    assert ("address", "경기 경기 없는 곳") not in result["calls"]
    assert result["warnings"] == ["[NEARBY] 좌표 변환 실패: 고장"]
    assert [item["id"] for item in result["answer"]["by_distance"]] == [1, 6, 4]


@pytest.mark.parametrize("info", [{"status": "error"}, RuntimeError("길 고장")], ids=["길 없음", "길 예외"])
def test_missing_route_is_same(info: Any) -> None:
    result = _near(SPREAD[:3], lambda: Map({}, {37.52: info}))
    assert len(result["warnings"]) == (1 if isinstance(info, Exception) else 0)


@pytest.mark.parametrize("items", [[], SPREAD, [_item(1, "가 나", None), _item(2, "가 나 다"), _item(3, "라")]])
def test_address_fallback_is_same(items: list[dict]) -> None:
    before, after = copy.deepcopy(items), copy.deepcopy(items)
    expected = old.compute_construction_nearby_fallback_payload(before, "가 나 다")
    assert new_nearby.compute_construction_nearby_fallback_payload(after, "가 나 다") == expected
    assert after == before


def _target(number: int, **fields: Any) -> dict[str, Any]:
    return {
        "order_id": number, "customer_name": f"출고{number}", "address": f"서울 큰길 {number}", "target_date": TODAY,
        "workers": ["가나"], "cached_lat": 37.5, "cached_lng": 127.0, **fields,
    }


def _candidate(number: int, lat: Any = None, **fields: Any) -> dict[str, Any]:
    return {
        "order_id": number, "customer_name": f"에이{number}", "address": f"서울 샛길 {number}",
        "as_content_text": "문", "as_content_html": "<p>문</p>", "as_info_id": number * 10,
        "cached_lat": 37.5 + number / 100 if lat is None else lat, "cached_lng": 127.0, **fields,
    }


MANY = [_candidate(n) for n in range(7, 0, -1)]
LONG = {"status": "success", "distance_km": 40, "duration_min": 31}
FAILED = {"status": "error", "message": "없음"}
#: 이름 → (출고 줄, 후보, 더 넘길 값, 길, 좌표)
TARGET_CASES = {
    "아무것도 없음": ([], [], {}, {}, {}),
    "후보 없음": ([_target(1)], [], {}, {}, {}),
    "둘까지만": ([_target(1)], MANY, {}, {}, {}),
    "기사 이름도 줌": ([_target(1), _target(2, workers=None)], MANY, {"include_workers": True}, {}, {}),
    "출고가 다섯보다 많음": ([_target(n) for n in range(1, 8)], MANY, {}, {}, {}),
    "횟수가 가운데서 끝남": ([_target(1), _target(2)], MANY, {"max_route_calls_per_request": 9}, {}, {}),
    "횟수가 딱 맞음": (
        [_target(1), _target(2)], MANY[:3], {"max_route_calls_per_request": 6}, {}, {},
    ),
    "첫 출고에서 횟수가 끝남": (
        [_target(1), _target(2, cached_lat=None)], MANY[:3], {"max_route_calls_per_request": 3}, {}, {},
    ),
    "횟수 없음": ([_target(1)], MANY, {"max_route_calls_per_request": 0}, {}, {}),
    "출고 좌표를 못 찾음": ([_target(1, cached_lat=None), _target(2)], MANY, {}, {}, {}),
    "좌표가 숫자가 아님": (
        [_target(1, cached_lat="글자")], [_candidate(1, lat="글자"), _candidate(2)], {}, {},
        {"서울 큰길 1": (37.5, 127.0), "서울 샛길 1": (37.51, 127.0)},
    ),
    "주소로 찾음": (
        [_target(1)], [_candidate(1, cached_lat=None), _candidate(2, cached_lat=None, address="샛길 2")], {}, {},
        {"서울 샛길 1": (37.51, 127.0), "경기 샛길 2": (37.505, 127.0)},
    ),
    "좌표 찾다 고장": (
        [_target(1)], [_candidate(1, cached_lat=None), _candidate(2)], {}, {}, {"서울 샛길 1": RuntimeError("고장")},
    ),
    "모두 삼십 분 넘음": ([_target(1)], MANY[-2:], {}, {37.51: LONG, 37.52: LONG}, {}),
    "일부만 삼십 분 넘음": ([_target(1)], MANY[-3:], {}, {37.51: LONG}, {}),
    "길을 하나도 못 찾음": ([_target(1)], MANY[-3:], {}, {37.51: FAILED, 37.52: FAILED, 37.53: FAILED}, {}),
    "길 하나가 고장": ([_target(1)], MANY[-3:], {}, {37.52: RuntimeError("길 고장")}, {}),
    "못 찾은 길과 긴 길": ([_target(1)], MANY[-2:], {}, {37.51: FAILED, 37.52: LONG}, {}),
    "겹치는 낱말이 없는 같은 자리": (
        [_target(1)], [_candidate(1, lat=37.5, address="딴 곳"), _candidate(2, address="먼 데")], {},
        {37.5: FAILED, 37.52: FAILED}, {},
    ),
    "길 시간이 비었음": ([_target(1)], MANY[-2:], {}, {37.52: {"status": "success", "duration_min": None}}, {}),
    "방문일이 있거나 주소가 없음": (
        [_target(1)], [_candidate(1, current_visit_date="2031-03-09"), _candidate(2, address=" "), _candidate(3)],
        {}, {}, {},
    ),
    "같은 자리의 후보": (
        [_target(1)], [_candidate(n, lat=37.51) for n in (3, 1, 2)], {"route_candidates_per_target": 2}, {}, {},
    ),
    "같은 시간이면 날짜와 번호": (
        [_target(1)],
        [_candidate(3, sort_date="2031-01-02"), _candidate(2, sort_date="2031-01-02"), _candidate(1)],
        {"per_target_limit": 5}, {}, {},
    ),
    "시공일이 화면 날짜와 다름": (
        [_target(1), _target(2, target_date="2031-03-06"), _target(3, target_date=None)], MANY,
        {"reference_date": TODAY}, {}, {},
    ),
    "빈 칸이 많은 줄": (
        [{"order_id": "1", "address": None, "cached_lat": 37.5, "cached_lng": 127.0}],
        [{"order_id": "2", "address": "서울 샛길", "cached_lat": 37.51, "cached_lng": 127.0}], {}, {}, {},
    ),
}


@pytest.mark.parametrize("name", TARGET_CASES)
def test_targets_are_same(name: str) -> None:
    targets, candidates, more, routes, places = TARGET_CASES[name]
    _same(
        old.recommend_nearby_schedules_for_targets, new_targets.recommend_nearby_schedules_for_targets,
        lambda: Map(places, routes), targets=targets, candidates=candidates, **more,
    )


def test_given_route_finder_is_used() -> None:
    """길 찾는 함수를 따로 넘기면 그것만 부른다."""
    result = _same(
        old.recommend_nearby_schedules_for_targets, new_targets.recommend_nearby_schedules_for_targets,
        lambda: Map({}), targets=[_target(1)], candidates=MANY,
        route_provider=lambda *_points, timeout: {"status": "success", "distance_km": 1, "duration_min": timeout},
    )
    assert result["calls"] == []


def _order(number: int, status: str = "RECEIVED", kind: str = "", day: str = "2031-03-08", **fields: Any) -> int:
    order = Order(
        received_date=TODAY, phone="010", product="장",
        **{"customer_name": f"손님{number}", "address": f"경기 길 {number}", "status": status, **fields},
    )
    db_session.add(order)
    db_session.commit()
    if kind:
        db_session.execute(insert(OrderScheduleDate).values(order_id=order.id, kind=kind, date=day, source="test"))
        db_session.commit()
    return order.id


def _seed(kind: str) -> list[int]:
    """들어갈 주문과 빠질 주문을 섞어 넣는다."""
    erp = {"is_erp_order": True, "structured_data": {"schedule": {"construction": {"date": "2031-03-09"}}}}
    located = {"lat": 37.5, "lng": 127.0, "geocode_status": "success"}
    return [
        _order(1, kind=kind, **located), _order(2, kind=kind, day="2031-03-01"), _order(3, "DELETED", kind),
        _order(4, "AS_RECEIVED", kind), _order(5, "SELF_MEASURED", kind), _order(6, kind=kind, address=""),
        _order(7, kind=kind, is_regional=True), _order(8, kind=kind, is_self_measurement=True),
        _order(9, kind=kind, day="미정"), _order(10, kind=kind, **erp), _order(11, scheduled_date="2031-03-20"),
        _order(12), _order(13, kind=kind, lat=37.5, lng=127.0, geocode_status="failed", manager_name="담당",
               measurement_time=" 14:00 "),
    ]


#: 첫 주문 말고 후보로 남는 주문 번호
KEPT = {"construction": [5, 7, 8, 9, 10, 11, 13], "measurement": [4, 10, 13]}


@pytest.fixture()
def _json_path():
    """시험용 SQLite 에는 없는 PostgreSQL 함수를 이 시험 동안만 넣어 준다."""

    def path_text(document: str | None, *keys: str) -> str | None:
        found = json.loads(document or "null")
        for key in keys:
            found = found.get(key) if isinstance(found, dict) else None
        return found if found is None or isinstance(found, str) else json.dumps(found)

    def add_function(connection: Any) -> None:
        if engine.dialect.name == "sqlite":
            connection.connection.driver_connection.create_function("jsonb_extract_path_text", -1, path_text)

    event.listen(engine, "begin", add_function)
    yield
    event.remove(engine, "begin", add_function)


@pytest.mark.usefixtures("_json_path")
@pytest.mark.parametrize("kind", ["construction", "measurement"])
@pytest.mark.parametrize("skip_first", [False, True])
def test_candidate_orders_are_same(bench, kind: str, skip_first: bool) -> None:
    """후보 주문을 읽는 SQL 과 후보 줄이 같다."""
    name = f"load_{kind}_nearby_valid_items"

    def act(ids: list[int], mode: str) -> list[dict]:
        module = {"old": old, "new": new_items}[mode]
        return getattr(module, name)(db_session, TODAY, ids[0] if skip_first else None)

    result = bench.both(lambda: _seed(kind), act)
    first = [] if skip_first else [1]
    assert sorted(item["id"] for item in result["answer"]) == first + KEPT[kind]
    if kind == "measurement":
        assert {item["id"]: item["time"] for item in result["answer"]}[13] == "14:00"


@pytest.mark.parametrize("given", [(37.1, 127.1), (None, None), (0, 127.1)])
@pytest.mark.parametrize("place", [(37.2, 127.2), None])
@pytest.mark.parametrize("located", [True, False, None], ids=["좌표 있음", "좌표 없음", "번호 없음"])
def test_start_point_is_same(bench, given: tuple, place: Any, located: bool | None) -> None:
    def prepare() -> int | None:
        if located is None:
            return None
        return _order(1, **({"lat": 37.3, "lng": 127.3} if located else {}))

    def act(order_id: int | None, mode: str) -> Any:
        find = {"old": old, "new": new_nearby}[mode].resolve_nearby_start_coordinates
        converter = SimpleNamespace(analyze_address=lambda _address: (*(place or (None, None)), "", None))
        try:
            return find(db_session, converter, "서울 1", *given, order_id)
        except ValueError as error:
            return str(error)

    bench.both(prepare, act)
