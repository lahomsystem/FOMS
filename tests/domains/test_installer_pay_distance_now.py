"""설치 시공비 — [거리 다시 재기] 요청(설계서 docs/specs/2026-12-09-installer-pay_SPEC.md §5.2.5).

사장님 12-15 "거리재기 버튼 누르면 바로 잴 수 있게" · 질문 창 답 "바로 재고, 안 되면 밤에".
- 누른 자리에서 많아야 20곳 · 15초 안에서 재고 OK 로 쓴다. 손으로 넣은 km(MANUAL)는 건드리지 않는다.
- 좌표 채우는 중 · 잠깐 실패 · 상한 넘김은 REFRESH · RETRY 로 남아 밤 재기가 잰다.
카카오는 가짜로 바꿔 끼운다(실제 호출 없음). 주소 · 좌표는 모두 지어낸 값이다.
test_installer_pay_api.py · test_installer_pay_distance.py 가 500줄 래칫에 닿아 따로 둔다.
"""
from __future__ import annotations

from db import db_session
from foms.services.installer_pay import distance as dist
from models import InstallerPayDistance
from tests.domains.test_installer_pay_api import PAY_SETTINGS, URL, _client, _order, _save_settings
from tests.domains.test_installer_pay_distance import (
    ORIGIN_KEY, ORIGIN_LAT, ORIGIN_LNG, FakeConverter, _row, _rows,
)
from tests.domains.test_installer_pay_distance import _order as _geo_order


class _RouteSpy:
    """카카오 대신 쓰는 길 찾기. 부른 끝 좌표를 센다."""

    def __init__(self, result=None):
        self.calls = []
        self.result = result or {"status": "success", "distance_m": 21_000, "distance_km": 21.0}

    def calculate_route(self, start_lat, start_lng, end_lat, end_lng, timeout=None, priority="RECOMMEND"):
        self.calls.append(end_lat)
        return dict(self.result)


def test_refresh_distances_marks_rows_and_leaves_unready_for_night(app, monkeypatch):
    from foms.api.installer_pay import settings_api
    spy = _RouteSpy()
    monkeypatch.setattr(settings_api, "_route_converter", lambda: spy)
    client, _ = _client(app)
    assert client.post(f"{URL}/distances/refresh", json={"order_ids": [1]}).status_code == 400  # 본사 좌표 없음
    payload = dict(PAY_SETTINGS, origin={"address": "본사 어딘가", "lat": 37.1, "lng": 127.1})
    assert _save_settings(client, payload).status_code == 200
    origin_key = client.get(f"{URL}/settings").get_json()["data"]["settings"]["origin"]
    assert origin_key["lat"] == 37.1

    from foms.services.installer_pay.distance import origin_from_settings
    key = origin_from_settings({"origin": origin_key})[0]
    measured = _order("잰 곳", address_hash="h" * 64)
    waiting = _order("안 잰 곳", address_hash="w" * 64)
    db_session.add(InstallerPayDistance(origin_key=key, address_hash="h" * 64, distance_m=12_000, status="OK",
                                        attempts=2))
    db_session.commit()
    measured_id, waiting_id = measured.id, waiting.id

    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [measured_id, waiting_id, 999_999]})
    assert resp.status_code == 200
    # 지금 주소의 지문이 기억한 지문과 달라(좌표 채우는 중) 바로 재지 못한다 → 표시만 남기고 밤에 잰다.
    later = {"ok": [], "later": sorted([measured_id, waiting_id]), "route_fail": []}
    assert resp.get_json()["data"] == {"refreshed": 1, "not_measured_yet": [waiting_id], "skipped": [999_999],
                                       "measured": later}
    assert spy.calls == []
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(address_hash="h" * 64).one()
    assert (row.status, row.prev_distance_m, row.distance_m, row.attempts) == ("REFRESH", 12_000, 12_000, 0)
    assert client.post(f"{URL}/distances/refresh", json={"order_ids": []}).status_code == 400
    # 손으로 넣은 거리(MANUAL)는 다시 재기로 지우지 않고 skipped 로 돌려준다.
    manual = _order("손 입력 곳", address_hash="m" * 64)
    db_session.add(InstallerPayDistance(origin_key=key, address_hash="m" * 64, status="MANUAL", manual_km=7))
    db_session.commit()
    manual_id = manual.id
    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [manual_id]})
    assert resp.get_json()["data"] == {"refreshed": 0, "not_measured_yet": [], "skipped": [manual_id],
                                       "measured": {"ok": [], "later": [], "route_fail": []}}
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(address_hash="m" * 64).one()
    assert (row.status, row.manual_km) == ("MANUAL", 7)
    assert spy.calls == []


def test_refresh_distances_measures_right_away(app, monkeypatch):
    """사장님 12-15 "바로 재고, 안 되면 밤에" — 좌표가 준비된 주소는 누른 자리에서 재서 OK 로 쓴다."""
    from foms.api.installer_pay import settings_api
    from foms.services.geocode_helpers import compute_address_hash, extract_address_from_order
    from foms.services.installer_pay.distance import origin_from_settings
    spy = _RouteSpy()
    monkeypatch.setattr(settings_api, "_route_converter", lambda: spy)
    client, _ = _client(app)
    payload = dict(PAY_SETTINGS, origin={"address": "본사 어딘가", "lat": 37.1, "lng": 127.1})
    assert _save_settings(client, payload).status_code == 200
    key = origin_from_settings({"origin": {"lat": 37.1, "lng": 127.1}})[0]
    ready = _order("좌표 있는 곳", lat=36.5, lng=127.3, geocode_status="success")
    ready.address_hash = compute_address_hash(extract_address_from_order(ready))
    db_session.add(InstallerPayDistance(origin_key=key, address_hash=ready.address_hash, distance_m=9_000,
                                        status="ROUTE_FAIL", attempts=1))
    db_session.commit()
    ready_id, ready_hash = ready.id, ready.address_hash
    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [ready_id]})
    assert resp.status_code == 200
    assert resp.get_json()["data"]["measured"] == {"ok": [ready_id], "later": [], "route_fail": []}
    assert spy.calls == [36.5]
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(origin_key=key, address_hash=ready_hash).one()
    assert (row.status, row.distance_m, row.prev_distance_m) == ("OK", 21_000, 9_000)

    # 카카오가 잠깐 안 되면 RETRY 로 남겨 밤 재기가 다시 잰다(앞 값은 지우지 않음).
    spy.result = {"status": "error", "message": "잠깐 안 됨", "failure_kind": "TRANSIENT"}
    resp = client.post(f"{URL}/distances/refresh", json={"order_ids": [ready_id]})
    assert resp.get_json()["data"]["measured"] == {"ok": [], "later": [ready_id], "route_fail": []}
    db_session.expire_all()
    row = db_session.query(InstallerPayDistance).filter_by(origin_key=key, address_hash=ready_hash).one()
    assert (row.status, row.distance_m) == ("RETRY", 21_000)


# --------------------------------------------------------------------------- #
# [거리 다시 재기] 누른 자리에서 바로 재기(사장님 12-15 "바로 재고, 안 되면 밤에")
# --------------------------------------------------------------------------- #
ORIGIN = (ORIGIN_KEY, ORIGIN_LAT, ORIGIN_LNG)


def test_measure_now_writes_ok_and_leaves_failures_for_the_night(app):
    good = _geo_order("가짜시 바로로 1", lat=36.1)
    twin = _geo_order("가짜시 바로로 1", lat=36.1)                           # 같은 주소는 한 번만 잰다
    flaky = _geo_order("가짜시 잠깐로 2", lat=36.2)
    noway = _geo_order("가짜시 섬로 3", lat=36.3)
    waiting = _geo_order("가짜시 대기로 4", lat=36.4, geocode="pending")       # 좌표 채우는 중 → 밤에
    _row(flaky.address_hash, status="REFRESH", distance_m=40_000)
    converter = FakeConverter(by_lat={
        36.2: {"status": "error", "message": "잠깐 안 됨", "failure_kind": "TRANSIENT"},
        36.3: {"status": "error", "message": "길 없음", "failure_kind": "NO_ROUTE"},
    })
    out = dist.measure_now(db_session, [good, twin, flaky, noway, waiting], origin=ORIGIN, converter=converter)
    assert out == {"ok": sorted([good.id, twin.id]), "later": sorted([flaky.id, waiting.id]), "route_fail": [noway.id]}
    assert sorted(c[2] for c in converter.calls) == [36.1, 36.2, 36.3]
    rows = _rows()
    assert (rows[good.address_hash].status, rows[good.address_hash].distance_m) == ("OK", 85460)
    assert (rows[flaky.address_hash].status, rows[flaky.address_hash].distance_m) == ("RETRY", 40_000)
    assert rows[noway.address_hash].status == "ROUTE_FAIL"
    assert waiting.address_hash not in rows


def test_measure_now_respects_limit_and_time_budget(app):
    a, b, c = _geo_order("가짜시 하나로 1", lat=36.5), _geo_order("가짜시 둘로 2", lat=36.6), _geo_order("가짜시 셋로 3", lat=36.7)
    converter = FakeConverter()
    out = dist.measure_now(db_session, [a, b, c], origin=ORIGIN, converter=converter, limit=2)
    assert out["ok"] == sorted([a.id, b.id]) and out["later"] == [c.id] and len(converter.calls) == 2
    ticks = iter([0.0, 0.0, 99.0, 99.0])
    d, e = _geo_order("가짜시 넷로 4", lat=36.8), _geo_order("가짜시 다섯로 5", lat=36.9)
    converter = FakeConverter()
    out = dist.measure_now(db_session, [d, e], origin=ORIGIN, converter=converter, time_budget_seconds=5,
                           clock=lambda: next(ticks))
    assert out["ok"] == [d.id] and out["later"] == [e.id] and len(converter.calls) == 1
