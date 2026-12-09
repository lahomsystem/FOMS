"""설치 시공비 1-C — 거리 읽기 · 밤 재기 · 길 찾기 반환 칸(설계서 docs/specs/2026-12-09-installer-pay_SPEC.md §5.1.4-§5.1.5, §5.2.5, §5.6.5).

- 읽기(화면 요청): 카카오 호출 0 · 행 쓰기 0. 지금 주소 지문 == 주문 지문 이고 geocode 가 success 일 때만 미터를 준다.
- 밤 재기: 기억이 없는 주소 · RETRY · REFRESH 만 잰다. 잠깐 실패는 RETRY, 길 없음은 ROUTE_FAIL.
- 미터 → km 는 freight.km_from_meters 한 곳(85,460m → 85km, 두 번 반올림 없음).
- address_converter.calculate_route 는 기존 칸을 그대로 두고 distance_m · failure_kind 만 더한다.
카카오는 가짜로 바꿔 끼운다(실제 호출 없음). 주소 · 좌표는 모두 지어낸 값이다.
"""
from __future__ import annotations

import types
from datetime import date, datetime
from unittest.mock import MagicMock, patch

import pytest
import requests
from sqlalchemy import event

from db import db_session
from foms.services.common import address_converter as ac
from foms.services.geocode_helpers import compute_address_hash
from foms.services.installer_pay import distance as dist
from foms.services.installer_pay.freight import km_from_meters
from models import InstallerPayDistance, InstallerPayStatement, Order, OrderScheduleDate

TODAY = date(2026, 12, 9)
ORIGIN_LAT, ORIGIN_LNG = 37.5, 127.0
SETTINGS = {"origin": {"address": "가짜시 본사로 1", "lat": ORIGIN_LAT, "lng": ORIGIN_LNG}}
ORIGIN_KEY = dist.origin_key_for(ORIGIN_LAT, ORIGIN_LNG)
_seq = 0


class FakeConverter:
    """카카오 대신 쓰는 변환기. 호출을 세고, 주소 좌표별로 정한 결과(없으면 기본 결과)를 돌려준다."""

    def __init__(self, default=None, by_lat=None):
        self.calls: list[tuple] = []
        self.default = default or {"status": "success", "distance_m": 85460, "distance_km": 85.5}
        self.by_lat = by_lat or {}

    def calculate_route(self, start_lat, start_lng, end_lat, end_lng, timeout=None, priority="RECOMMEND"):
        self.calls.append((start_lat, start_lng, end_lat, end_lng, priority))
        return dict(self.by_lat.get(end_lat, self.default))


def _order(address="가짜시 가나구 다라로 1", *, lat=37.0, lng=127.5, geocode="success", stored_hash="auto",
           status="RECEIVED", construction="2026-12-15", erp=True, address_hash_from=None) -> Order:
    global _seq
    _seq += 1
    order = Order(
        received_date="2026-12-01", customer_name=f"시험손님{_seq}", phone="010-0000-0000", address=address,
        product="붙박이장", status=status, is_erp_order=erp, lat=lat, lng=lng, geocode_status=geocode,
        address_hash=(compute_address_hash(address_hash_from or address) if stored_hash == "auto" else stored_hash),
    )
    db_session.add(order)
    db_session.flush()
    if construction:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=construction, source="test"))
    db_session.commit()
    return order


def _row(address_hash, status="OK", distance_m=None, **kw) -> InstallerPayDistance:
    row = InstallerPayDistance(origin_key=ORIGIN_KEY, address_hash=address_hash, status=status,
                               distance_m=distance_m, attempts=kw.pop("attempts", 0), **kw)
    db_session.add(row)
    db_session.commit()
    return row


def _rows() -> dict[str, InstallerPayDistance]:
    db_session.expire_all()
    return {r.address_hash: r for r in db_session.query(InstallerPayDistance).all()}


# --------------------------------------------------------------------------- #
# 읽기
# --------------------------------------------------------------------------- #
def test_read_returns_meters_and_makes_no_kakao_call_and_no_write(app):
    a = _order("가짜시 가나구 다라로 1")
    b = _order("가짜시 마바구 사아로 2", lat=37.1)
    _row(a.address_hash, "OK", 85460)
    orders = [a, b]
    writes: list[str] = []
    converter = FakeConverter()

    def _spy(conn, cursor, statement, *args):
        if statement.lstrip().split(None, 1)[0].upper() in {"INSERT", "UPDATE", "DELETE"}:
            writes.append(statement)

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", _spy)
    try:
        with patch.object(ac.FOMSAddressConverter, "calculate_route", side_effect=AssertionError("카카오 호출 금지")):
            result = dist.read_distances(db_session, orders, ORIGIN_KEY)
    finally:
        event.remove(engine, "before_cursor_execute", _spy)
    assert result[a.id].meters == 85460 and result[a.id].source == "KAKAO" and result[a.id].ok
    assert result[b.id].meters is None and result[b.id].reason == dist.REASON_NOT_MEASURED
    assert converter.calls == []
    assert writes == []
    assert len(_rows()) == 1  # 못 잰 주소의 행을 만들지 않았다


def test_read_without_origin_says_no_origin(app):
    a = _order()
    result = dist.read_distances(db_session, [a], None)
    assert result[a.id].meters is None and result[a.id].reason == dist.REASON_NO_ORIGIN


def test_read_refuses_when_address_changed_after_memory(app):
    # 주소를 고쳤지만 지문 칸은 옛것 그대로(좌표 채우기가 아직 안 돌았다) — 옛 주소의 거리로 운임이 나가면 안 된다.
    order = _order("가짜시 새주소로 9", address_hash_from="가짜시 옛주소로 1")
    _row(order.address_hash, "OK", 12000)
    reading = dist.read_distances(db_session, [order], ORIGIN_KEY)[order.id]
    assert reading.meters is None and reading.reason == dist.REASON_ADDRESS_CHANGED


@pytest.mark.parametrize("geocode", ["pending", "failed", None])
def test_read_refuses_when_geocode_is_not_success(app, geocode):
    order = _order(geocode=geocode)
    _row(order.address_hash, "OK", 12000)
    reading = dist.read_distances(db_session, [order], ORIGIN_KEY)[order.id]
    assert reading.meters is None and reading.reason == dist.REASON_GEOCODE_NOT_READY


def test_read_refuses_when_stored_hash_is_empty(app):
    order = _order(stored_hash="")
    reading = dist.read_distances(db_session, [order], ORIGIN_KEY)[order.id]
    assert reading.meters is None and reading.reason == dist.REASON_NO_ADDRESS


def test_read_reasons_for_failed_and_refreshing_rows_and_manual(app):
    retry, fail, refresh, manual = (_order(f"가짜시 읽기로 {i}", lat=36.0 + i) for i in range(4))
    _row(retry.address_hash, "RETRY", None, last_error="시간 초과")
    _row(fail.address_hash, "ROUTE_FAIL", None, last_error="길 없음")
    _row(refresh.address_hash, "REFRESH", 40000)
    _row(manual.address_hash, "MANUAL", None, manual_km=12.5)
    result = dist.read_distances(db_session, [retry, fail, refresh, manual], ORIGIN_KEY)
    assert result[retry.id].reason == dist.REASON_RETRY and result[retry.id].last_error == "시간 초과"
    assert result[fail.id].reason == dist.REASON_ROUTE_FAIL
    # 다시 재는 중인 행의 옛 값은 보여 주기만 한다 — 셈에는 쓰지 않는다.
    assert result[refresh.id].meters is None and result[refresh.id].previous_m == 40000
    assert result[refresh.id].reason == dist.REASON_REFRESHING
    assert result[manual.id].meters == 12500 and result[manual.id].source == "MANUAL"


def test_other_origin_memory_is_not_used(app):
    order = _order()
    db_session.add(InstallerPayDistance(origin_key="f" * 64, address_hash=order.address_hash, status="OK",
                                        distance_m=999, attempts=1))
    db_session.commit()
    assert dist.read_distances(db_session, [order], ORIGIN_KEY)[order.id].reason == dist.REASON_NOT_MEASURED


def test_meters_to_km_rounds_once():
    assert km_from_meters(85460) == 85  # 85.46km — 85.5km 로 먼저 줄인 뒤 다시 반올림하면 86 이 된다
    assert km_from_meters(85500) == 86
    assert km_from_meters(499) == 0


def test_origin_key_is_stable_and_none_for_bad_input():
    assert ORIGIN_KEY == dist.origin_key_for("37.5", "127.0000001") and len(ORIGIN_KEY) == 64
    assert dist.origin_key_for(37.5, 127.1) != ORIGIN_KEY
    assert dist.origin_key_for(None, 127.0) is None and dist.origin_key_for("가", "나") is None
    assert dist.origin_key_for(95, 127.0) is None
    assert dist.origin_from_settings({"origin": {"lat": None, "lng": None}}) is None
    assert dist.origin_from_settings({}) is None
    assert dist.origin_from_settings(SETTINGS) == (ORIGIN_KEY, ORIGIN_LAT, ORIGIN_LNG)


def test_month_window_spans_previous_to_next_month_end():
    assert dist.month_window(date(2026, 12, 9)) == ("2026-11-01", "2027-01-31")
    assert dist.month_window(date(2026, 1, 31)) == ("2025-12-01", "2026-02-28")
    assert dist.month_window(date(2026, 6, 1)) == ("2026-05-01", "2026-07-31")


def _statements(month, *statuses):
    for n, status in enumerate(statuses):
        db_session.add(InstallerPayStatement(month=month, worker_key=f"기사{n}", worker_name=f"기사{n}", status=status))
    db_session.commit()


def test_measure_window_reaches_back_to_earliest_open_month(app):
    # 명세가 하나도 없으면 6달 앞(6월)까지 열려 있다.
    assert dist.measure_window(db_session, TODAY) == ("2026-06-01", "2027-01-31")
    for month in ("2026-06", "2026-07", "2026-09", "2026-10"):
        _statements(month, "CLOSED", "PAID")
    _statements("2026-08", "CLOSED", "OPEN")       # 한 사람이라도 안 끝났으면 열린 달
    assert dist.measure_window(db_session, TODAY) == ("2026-08-01", "2027-01-31")
    db_session.query(InstallerPayStatement).filter_by(status="OPEN").update({"status": "PAID"})
    db_session.commit()
    assert dist.measure_window(db_session, TODAY) == dist.month_window(TODAY)  # 다 끝났으면 지난달부터


def test_nightly_measures_as_visits_and_open_past_months(app):
    as_only = _order("가짜시 에이에스로 1", lat=35.1, construction=None)
    db_session.add(OrderScheduleDate(order_id=as_only.id, kind="as_visit", date="2026-12-20", source="test"))
    _order("가짜시 넉달전로 2", lat=35.2, construction="2026-08-15")
    _order("가짜시 일곱달전로 3", lat=35.3, construction="2026-05-20")   # 6달 상한 밖
    other = _order("가짜시 실측로 4", lat=35.4, construction=None)
    db_session.add(OrderScheduleDate(order_id=other.id, kind="measurement", date="2026-12-20", source="test"))
    db_session.commit()
    converter = FakeConverter()
    dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert sorted(c[2] for c in converter.calls) == [35.1, 35.2]
    # 그 달을 마감했으면 더는 잡지 않는다.
    for month in ("2026-06", "2026-07", "2026-08", "2026-09", "2026-10"):
        _statements(month, "CLOSED")
    db_session.query(InstallerPayDistance).delete()
    db_session.commit()
    converter = FakeConverter()
    dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert [c[2] for c in converter.calls] == [35.1]


# --------------------------------------------------------------------------- #
# 밤 재기
# --------------------------------------------------------------------------- #
def test_nightly_measures_only_empty_retry_and_refresh(app):
    new = _order("가짜시 새로 1", lat=30.1)
    retry = _order("가짜시 재시도로 2", lat=30.2)
    refresh = _order("가짜시 새로고침로 3", lat=30.3)
    done = _order("가짜시 끝로 4", lat=30.4)
    manual = _order("가짜시 손입력로 5", lat=30.5)
    broken = _order("가짜시 길없음로 6", lat=30.6)
    _row(retry.address_hash, "RETRY", None, attempts=1)
    _row(refresh.address_hash, "REFRESH", 40000, attempts=2)
    _row(done.address_hash, "OK", 1000, attempts=1)
    _row(manual.address_hash, "MANUAL", None, manual_km=3)
    _row(broken.address_hash, "ROUTE_FAIL", None, attempts=1)
    converter = FakeConverter()
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert summary["status"] == "done" and summary["pending"] == 3 and summary["ok"] == 3
    assert sorted(c[2] for c in converter.calls) == [30.1, 30.2, 30.3]  # 끝 · 손입력 · 길없음은 재지 않는다
    assert all(c[:2] == (ORIGIN_LAT, ORIGIN_LNG) and c[4] == "RECOMMEND" for c in converter.calls)
    rows = _rows()
    assert rows[new.address_hash].status == "OK" and rows[new.address_hash].distance_m == 85460
    assert rows[new.address_hash].attempts == 1 and rows[new.address_hash].priority == "RECOMMEND"
    assert rows[retry.address_hash].status == "OK" and rows[retry.address_hash].attempts == 2
    # 다시 재기였으면 앞 값은 prev_distance_m 에 남는다.
    assert rows[refresh.address_hash].distance_m == 85460 and rows[refresh.address_hash].prev_distance_m == 40000
    assert rows[done.address_hash].distance_m == 1000 and rows[manual.address_hash].status == "MANUAL"
    assert rows[broken.address_hash].status == "ROUTE_FAIL"


def test_nightly_order_is_refresh_then_new_then_retry(app):
    new = _order("가짜시 새로 1", lat=31.1)
    retry = _order("가짜시 재시도로 2", lat=31.2)
    refresh = _order("가짜시 새로고침로 3", lat=31.3)
    _row(retry.address_hash, "RETRY")
    _row(refresh.address_hash, "REFRESH")
    converter = FakeConverter()
    dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert [c[2] for c in converter.calls] == [31.3, 31.1, 31.2]


def test_nightly_failures_split_into_retry_and_route_fail(app):
    transient = _order("가짜시 잠깐로 1", lat=32.1)
    no_route = _order("가짜시 길없음로 2", lat=32.2)
    no_distance = _order("가짜시 거리없음로 3", lat=32.3)
    unknown = _order("가짜시 모름로 4", lat=32.4)
    converter = FakeConverter(by_lat={
        32.1: {"status": "error", "message": "시간 초과", "failure_kind": "TRANSIENT"},
        32.2: {"status": "error", "message": "경로 없음", "failure_kind": "NO_ROUTE"},
        32.3: {"status": "success", "distance_m": None},
        32.4: {"status": "error", "message": "이유 모름"},
    })
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    rows = _rows()
    assert rows[transient.address_hash].status == "RETRY" and rows[transient.address_hash].last_error == "시간 초과"
    assert rows[no_route.address_hash].status == "ROUTE_FAIL" and rows[no_route.address_hash].distance_m is None
    assert rows[no_distance.address_hash].status == "ROUTE_FAIL"
    assert rows[unknown.address_hash].status == "RETRY"  # 모르는 실패는 다음 밤에 다시
    assert (summary["retry"], summary["route_fail"], summary["ok"]) == (2, 2, 0)
    assert summary["left"] == 2  # 길 없음 둘은 끝, 다시 해 볼 둘이 남는다


def test_nightly_retry_failure_keeps_previous_value_and_counts_attempts(app):
    order = _order(lat=33.1)
    _row(order.address_hash, "REFRESH", 40000, attempts=1)
    converter = FakeConverter(default={"status": "error", "message": "시간 초과", "failure_kind": "TRANSIENT"})
    dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    row = _rows()[order.address_hash]
    assert row.status == "RETRY" and row.distance_m == 40000 and row.attempts == 2


def test_nightly_skips_orders_that_do_not_count(app):
    same_address = "가짜시 같은주소로 1"
    first = _order(same_address, lat=34.1)
    _order(same_address, lat=34.1)                                    # 같은 주소는 한 번만
    _order("가짜시 먼날로 2", lat=34.2, construction="2027-03-01")    # 시공일이 창 밖
    _order("가짜시 날짜없음로 3", lat=34.3, construction=None)
    _order("가짜시 취소로 4", lat=34.4, status="CANCELLED")
    _order("가짜시 취소2로 5", lat=34.5, status="CANCELED")
    _order("가짜시 휴지통로 6", lat=34.6).deleted_at = "2026-12-01"
    _order("가짜시 대기로 7", lat=34.7, geocode="pending")
    _order("가짜시 바뀜로 8", lat=34.8, address_hash_from="가짜시 옛주소로 8")
    _order("가짜시 일반주문로 9", lat=34.9, erp=False)
    db_session.commit()
    converter = FakeConverter()
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert [c[2] for c in converter.calls] == [34.1]
    assert summary["pending"] == 1
    assert list(_rows()) == [first.address_hash]


def test_nightly_no_origin_does_nothing(app):
    _order()
    converter = FakeConverter()
    for settings in (None, {}, {"origin": {"address": "가짜시", "lat": None, "lng": None}}):
        assert dist.run_nightly(db_session, settings=settings, converter=converter, today=TODAY)["status"] == "no_origin"
    assert converter.calls == [] and _rows() == {}


def test_nightly_dry_run_counts_but_neither_calls_nor_writes(app):
    _order(lat=35.1)
    _order("가짜시 다른로 2", lat=35.2)
    converter = FakeConverter()
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY, apply=False)
    assert summary["pending"] == 2 and summary["applied"] is False and summary["measured"] == 0
    assert converter.calls == [] and _rows() == {}


def test_nightly_respects_per_night_cap_and_time_budget(app):
    for i in range(5):
        _order(f"가짜시 상한로 {i}", lat=36.0 + i / 10)
    capped = FakeConverter()
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=capped, today=TODAY, max_per_night=2)
    assert len(capped.calls) == 2 and summary["pending"] == 5 and summary["left"] == 3

    ticks = iter([0.0, 0.0, 100.0, 100.0, 100.0, 100.0])  # 두 번째 건 앞에서 시간이 다 됐다
    timed = FakeConverter()
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=timed, today=TODAY,
                               time_budget_seconds=50, clock=lambda: next(ticks))
    assert summary["status"] == "time_budget" and len(timed.calls) == 1


def test_nightly_survives_converter_exception_as_retry(app):
    order = _order(lat=37.7)
    converter = MagicMock()
    converter.calculate_route.side_effect = RuntimeError("연결 끊김")
    summary = dist.run_nightly(db_session, settings=SETTINGS, converter=converter, today=TODAY)
    assert summary["retry"] == 1
    assert _rows()[order.address_hash].status == "RETRY"


def test_nightly_commits_one_by_one_so_earlier_results_survive(app):
    first = _order("가짜시 하나로 1", lat=38.1)
    second = _order("가짜시 둘로 2", lat=38.2)
    real = dist.measure_target
    seen = {"n": 0}

    def flaky(db, target, **kw):
        seen["n"] += 1
        if seen["n"] == 2:
            raise RuntimeError("저장 중 오류")
        return real(db, target, **kw)

    with patch.object(dist, "measure_target", side_effect=flaky):
        summary = dist.run_nightly(db_session, settings=SETTINGS, converter=FakeConverter(), today=TODAY)
    assert summary["ok"] == 1 and summary["skipped"] == 1
    assert set(_rows()) == {first.address_hash}
    assert second.address_hash not in _rows()


def test_measure_target_skips_when_other_side_already_filled(app):
    order = _order(lat=39.1)
    _row(order.address_hash, "OK", 5000, attempts=1)
    target = dist.MeasureTarget(order.address_hash, 39.1, 127.5, order.id, "NEW")
    converter = FakeConverter()
    out = dist.measure_target(db_session, target, origin_key=ORIGIN_KEY, origin_lat=ORIGIN_LAT,
                              origin_lng=ORIGIN_LNG, converter=converter, now=datetime(2026, 12, 9, 17, 0))
    assert out == "SKIPPED" and _rows()[order.address_hash].distance_m == 5000


# --------------------------------------------------------------------------- #
# 밤 단계 등록 · 실행 파일
# --------------------------------------------------------------------------- #
def test_nightly_step_is_registered():
    from tools.cron.nightly import NIGHTLY_STEPS

    steps = {s.name: s for s in NIGHTLY_STEPS}
    assert steps["installer_pay_distances"].script == "tools/cron/installer_pay_distances.py"
    assert tuple(steps["installer_pay_distances"].args) == ("--apply",)


def test_cron_run_without_origin_logs_and_does_nothing(app):
    from foms.services.installer_pay import settings as ips
    from tools.cron import installer_pay_distances as script

    _order()
    converter = FakeConverter()
    with patch.object(ips, "load_settings", return_value=(0, {"origin": {"address": "", "lat": None, "lng": None}})):
        summary = script.run(apply=True, session=db_session, converter=converter, today=TODAY)
    assert summary["status"] == "no_origin"
    assert converter.calls == [] and _rows() == {}


def test_cron_run_with_origin_measures(app):
    from foms.services.installer_pay import settings as ips
    from tools.cron import installer_pay_distances as script

    order = _order(lat=40.1)
    converter = FakeConverter()
    with patch.object(ips, "load_settings", return_value=(1, SETTINGS)):
        summary = script.run(apply=True, session=db_session, converter=converter, today=TODAY)
        dry = script.run(apply=False, session=db_session, converter=converter, today=TODAY)
    assert summary["ok"] == 1 and _rows()[order.address_hash].distance_m == 85460
    assert dry["pending"] == 0 and len(converter.calls) == 1


# --------------------------------------------------------------------------- #
# address_converter — 기존 반환 칸은 그대로, 칸만 더한다
# --------------------------------------------------------------------------- #
class _Resp:
    def __init__(self, status=200, payload=None):
        self.status_code = status
        self._payload = payload or {}
        self.text = "본문"

    def json(self):
        return self._payload


@pytest.fixture
def route_http(monkeypatch):
    """requests.get 을 가짜로. ``route_http.reply`` 에 응답이나 던질 예외를 넣는다."""
    state = types.SimpleNamespace(reply=_Resp(), calls=[])

    def _get(url, **kwargs):
        state.calls.append(kwargs)
        if isinstance(state.reply, BaseException):
            raise state.reply
        return state.reply

    monkeypatch.setattr(ac.requests, "get", _get)
    monkeypatch.setattr(ac, "kakao_rest_headers", lambda: {"Authorization": "KakaoAK test"})
    return state


def _route(**kw):
    return ac.FOMSAddressConverter().calculate_route(37.5, 127.0, 37.0, 127.5, **kw)


def test_calculate_route_success_adds_exact_meters_and_keeps_old_keys(route_http):
    route_http.reply = _Resp(200, {"routes": [{"summary": {"distance": 85460, "duration": 4000, "fare": {"toll": 1000}},
                                               "sections": []}]})
    result = _route()
    assert result["status"] == "success"
    assert result["distance_m"] == 85460
    assert result["distance_km"] == 85.5  # 옛 칸(소수 한 자리 km)은 그대로 — 새 셈은 distance_m 만 쓴다
    assert result["duration_min"] == 67 and result["toll"] == 1000 and result["route_coords"] == []
    assert result["summary"]["distance_text"] == "85.5km"
    assert route_http.calls[0]["params"]["priority"] == "RECOMMEND"
    assert km_from_meters(result["distance_m"]) == 85


def test_calculate_route_priority_is_passed_through(route_http):
    route_http.reply = _Resp(200, {"routes": [{"summary": {"distance": 1000}}]})
    _route(priority="DISTANCE")
    assert route_http.calls[0]["params"]["priority"] == "DISTANCE"


def test_calculate_route_without_distance_gives_none_meters(route_http):
    route_http.reply = _Resp(200, {"routes": [{"summary": {}}]})
    assert _route()["distance_m"] is None


def test_calculate_route_failures_carry_failure_kind(route_http):
    route_http.reply = _Resp(200, {"routes": []})
    result = _route()
    assert result["status"] == "error" and result["failure_kind"] == "NO_ROUTE" and result["message"]
    route_http.reply = _Resp(400)
    assert _route()["failure_kind"] == "NO_ROUTE"
    route_http.reply = _Resp(503)
    result = _route()
    assert result["status"] == "error" and result["failure_kind"] == "TRANSIENT"
    route_http.reply = requests.Timeout("시간 초과")
    result = _route()
    assert result["status"] == "error" and result["failure_kind"] == "TRANSIENT"
