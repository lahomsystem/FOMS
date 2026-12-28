"""거리 재기가 옛 코드와 새 코드에서 같은지 본다."""
from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy.exc import IntegrityError, SQLAlchemyError

from db import db_session
from models import (
    InstallerPayDistance, Order,
)
from tests.domains._crew_pay_money_support import quiet  # noqa: F401 — 시험이 이름으로 받는 준비물
from tests.domains._crew_pay_money_support import (
    NOW,
    TODAY,
    answer,
    boom,
    config,
    new,
    old,
    plain,
    stored,
    twice,
    user,
)
from tests.domains._crew_pay_plant_support import (
    broken_commit,
    place,
    web,
)



# ── 거리 ─────────────────────────────────────────────────────────────────────


class Road:
    """길 찾기 대신 쓰는 것. 좌표(위도)마다 정한 답을 주고 부른 것을 적어 둔다."""

    def __init__(self, answers):
        self.answers, self.calls = answers, []

    def calculate_route(self, *points, **kw):
        self.calls.append([*points, kw])
        said = self.answers.get(points[2], {"status": "success", "distance_m": 85_460})
        if isinstance(said, Exception):
            raise said
        return said


ROADS = {36.01: {"status": "success", "distance_m": 0}, 36.02: {"status": "success", "distance_m": None},
         36.03: {"status": "success", "distance_m": True}, 36.04: {"status": "success", "distance_m": -1},
         36.05: {"status": "error", "failure_kind": "NO_ROUTE", "message": "길 없음" * 200},
         36.06: {"status": "error", "failure_kind": "TRANSIENT", "message": "바쁨"}, 36.07: {"status": "error"},
         36.08: ValueError("끊김"), 36.09: None}


def known(number: int, status: str, origin="37.5,127", **kw) -> None:
    row = db_session.get(Order, number)
    db_session.add(InstallerPayDistance(origin_key=origin, address_hash=row.address_hash, status=status, attempts=1, **kw))
    db_session.commit()


def places(service) -> tuple:
    """처음 재는 곳 열 · 이미 아는 곳 여섯 · 잴 수 없는 곳 여섯."""
    dist = service("distance")
    key = dist.origin_key_for(37.5, 127.0)
    ids = [place(n) for n in range(1, 11)]
    for n, (status, kw) in enumerate((("OK", {"distance_m": 7_499}), ("MANUAL", {"manual_km": Decimal("12.5")}),
                                      ("ROUTE_FAIL", {"last_error": "길 없음"}), ("REFRESH", {"distance_m": 50_000}),
                                      ("RETRY", {"distance_m": 40_000, "last_error": "바쁨"}), ("MANUAL", {}), ("OK", {})), 11):
        ids.append(place(n))
        known(ids[-1], status, key, **kw)
    ids += [place(21, state="pending"), place(22, stored_hash="다른지문"), place(23, stored_hash=""),
            place(24, day="2027-01-31"), place(25, day="2027-04-01"), place(26, status="CANCELLED"), place(1)]
    return dist, key, ids


def test_distances_same(app, quiet, monkeypatch):
    """거리 읽기 · 잴 곳 고르기 · 밤 재기 · 바로 재기."""
    settings = {"origin": {"address": "가짜시 본사 1", "lat": 37.5, "lng": 127.0}}

    def clock(*ticks):
        left = list(ticks)
        return lambda: left.pop(0) if len(left) > 1 else left[0]

    def story(service):
        dist, key, ids = places(service)
        orders = db_session.query(Order).order_by(Order.id).all()
        out = {"열쇠": [answer(dist.origin_key_for, *p) for p in ((37.5, 127.0), (None, 127), ("글자", 1), (91, 1), (True, 2))],
               "본사": [answer(dist.origin_from_settings, s) for s in (settings, None, {}, {"origin": {"lat": 1}})],
               "읽기": answer(dist.read_distances, db_session, orders, key),
               "본사 없음": answer(dist.read_distances, db_session, orders, None),
               "잴 수 없는 것만": answer(dist.read_distances, db_session, orders[17:20], key),
               "달": [answer(dist.month_window, date(2027, m, 9)) for m in (1, 6, 11, 12)],
               "고르기": [answer(dist.pick_targets, db_session, key, TODAY, limit) for limit in (None, 3, 0, -1)],
               "빈 고르기": answer(dist.pick_targets, db_session, key, date(2030, 1, 1))}
        out["표"] = answer(dist.distance_dicts, dist.read_distances(db_session, orders, key))
        road = Road(ROADS)
        run = lambda **kw: answer(dist.run_nightly, db_session, settings=settings, converter=road, today=TODAY, now=NOW, **kw)  # noqa: E731
        out["밤"] = [answer(dist.run_nightly, db_session, settings={}), run(apply=False), run(max_per_night=2),
                    run(time_budget_seconds=5, clock=clock(0, 1, 6)), run(), run(), run(max_per_night=0)]
        out["부른 것"] = [plain(road.calls), stored((InstallerPayDistance,))]
        # 고른 뒤 다른 쪽이 먼저 채운 곳
        target = dist.MeasureTarget(orders[0].address_hash, 36.01, 127.5, orders[0].id, "NEW")
        out["먼저 채움"] = answer(dist.measure_target, db_session, target, origin_key=key, origin_lat=37.5, origin_lng=127.0,
                              converter=road, now=NOW)
        # 저장이 막힌 밤
        far = place(31)
        with monkeypatch.context() as broken:
            broken.setattr(db_session, "commit", boom(RuntimeError("저장 실패")))
            out["저장 실패"] = [run(), answer(dist.measure_now, db_session, [db_session.get(Order, far)], origin=(key, 37.5, 127.0),
                                      converter=road, now=NOW)]
        db_session.query(InstallerPayDistance).delete()
        db_session.commit()
        orders = db_session.query(Order).order_by(Order.id).all()
        now = lambda **kw: answer(dist.measure_now, db_session, orders, origin=(key, 37.5, 127.0), converter=Road(ROADS),  # noqa: E731
                                  now=NOW, **kw)
        out["바로"] = [now(limit=2), now(time_budget_seconds=5, clock=clock(0, 1, 1, 9)), now(), now(limit=0)]
        return out

    said = twice(monkeypatch, story)["답"]
    night = said["밤"][4]
    assert night["status"] == "done" and min(night["ok"], night["retry"], night["route_fail"]) > 0
    assert said["밤"][3]["status"] == "time_budget" and said["저장 실패"][0]["skipped"] > 0
    assert said["먼저 채움"] == "SKIPPED"
    assert {r["prev_distance_m"] for r in said["부른 것"][1]["installer_pay_distances"]} >= {50_000, 40_000}


def test_distance_race_same(quiet, monkeypatch):
    """재는 사이에 다른 일꾼이 같은 행을 먼저 넣으면 그쪽 값을 둔다."""
    def story(service):
        dist = service("distance")
        place(5)
        place(12)
        target = dist.MeasureTarget("지문", 36.5, 127.5, 1, "NEW")
        with monkeypatch.context() as raced:
            raced.setattr(dist, "FOMSAddressConverter", lambda: Road(ROADS))
            raced.setattr(db_session, "begin_nested", boom(IntegrityError("같은 행", {}, Exception())))
            said = answer(dist.measure_target, db_session, target, origin_key="k", origin_lat=37.5, origin_lng=127.0,
                          converter=Road({}), now=NOW)
            night = answer(dist.run_nightly, db_session, today=TODAY, now=NOW,
                           settings={"origin": {"address": "가짜시 본사 1", "lat": 37.5, "lng": 127.0}})
        db_session.rollback()
        return [said, night]

    said = twice(monkeypatch, story)["답"]
    assert said[0] == "SKIPPED" and said[1]["skipped"] == 2 and said[1]["measured"] == 0, said


def test_distance_addresses_same(app, quiet, monkeypatch):
    """거리 다시 재기 · 직접 적기 · 설정 저장(본사 좌표 찾기까지)."""
    roads: list[Road] = []

    def story(service):
        page = service.page
        user()
        roads.append(Road(ROADS))
        monkeypatch.setattr(page, "_route_converter", lambda: roads[-1])
        ask = web(app, 1)
        out = {"거절": [ask("/distances/refresh", {"order_ids": x}) for x in (None, [], "1", [True], ["글"], [1] * 201, [-1])]}
        out["본사 없음"] = [ask("/distances/refresh", {"order_ids": [1]}), ask("/distances/manual", {"order_id": 1, "km": 3, "reason": "실측"})]
        finds = iter([(37.5, 127.0), (None, None), (37.5, None), RuntimeError("열쇠 없음"), (37.5, 127.0)])

        def geocode(address):
            said = next(finds)
            if isinstance(said, Exception):
                raise said
            return said
        monkeypatch.setattr(page, "_geocode", geocode)
        bodies = [{"origin": {"address": " 가짜시 본사 1 ", "lat": None, "lng": ""}}] * 4 + [
            {"origin": {"address": "가짜시 본사 2", "lat": 37.5, "lng": 127.0}}, {"origin": {"address": " "}}, {"origin": "글"}]
        out["설정"] = [ask("/settings", {"base_version": v, "settings": {**config(), **b}}, "PUT") for v, b in zip((0, 1, 1, 1, 1, 0, 0), bodies)]
        out["설정 거절"] = [ask("/settings", b, "PUT") for b in ([1], {}, {"settings": "글"}, {"version": 2, "settings": {**config(), "workers": "글"}})]
        with broken_commit(SQLAlchemyError("끊김")):
            out["설정 끊김"] = ask("/settings", {"base_version": 2, "settings": config()}, "PUT")
        with broken_commit(IntegrityError("겹침", {}, Exception("겹침"))):
            out["설정 겹침"] = ask("/settings", {"base_version": 2, "settings": config()}, "PUT")
        _dist, _key, ids = places(service)
        out["다시"] = [ask("/distances/refresh", {"order_ids": x}) for x in ([*ids, 999, str(ids[0])], [999], [ids[11]], ids[10:14], [ids[0]] * 200)]
        with broken_commit(SQLAlchemyError("끊김")):
            out["다시 끊김"] = ask("/distances/refresh", {"order_ids": ids[:2]})
        monkeypatch.setattr(page, "_route_converter", boom(RuntimeError("열쇠 없음")))
        out["다시 재지 못함"] = ask("/distances/refresh", {"order_ids": ids[:3]})
        good = {"order_id": ids[0], "km": "12.34", "reason": " 실측 "}
        out["직접"] = [ask("/distances/manual", b) for b in (good, {**good, "km": 20}, {**good, "km": -1}, {**good, "km": "글"}, {**good, "reason": ""},
                                                           {**good, "order_id": 999}, {**good, "order_id": None}, {**good, "order_id": ids[18]}, [1])]
        with broken_commit(SQLAlchemyError("끊김")):
            out["직접 끊김"] = ask("/distances/manual", good)
        out["부른 길"] = roads[-1].calls
        return out

    from foms.api.installer_pay import settings_api
    from foms.areas.crew_pay.routes import settings as new_page
    old.page, new.page = settings_api, new_page
    said = twice(monkeypatch, story)["답"]
    assert {one[0] for one in said["거절"]} == {400} and [one[0] for one in said["설정"]][:2] == [200, 400]
    first = said["다시"][0][1]["data"]
    assert first["refreshed"] and first["not_measured_yet"] and first["skipped"] and all(first["measured"].values()), first
    assert said["다시 재지 못함"][1]["data"]["measured"]["ok"] == [] and said["부른 길"]
    assert said["직접"][0][0] == 200 and said["직접"][1][1]["data"]["previous_km"] is not None
