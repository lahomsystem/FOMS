"""목록 캐시(foms/core/board_cache)의 약속: 옛 이름, 캐시 이름, 담는 값, 끊겼을 때, 한꺼번에 물었을 때."""

import datetime
from types import SimpleNamespace

import pytest
import redis
from flask import Flask
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from foms.core.board_cache import connection, families, observe, order_save, slices, sweep
from tests.support.board_cache_redis import FakeRedis

KEY = "foms:dashcache:v1:orders:summary_counts:a82e7e11b66fec3fae7e"


class Clock:
    """기다린 만큼만 흐르는 시계."""

    def __init__(self) -> None:
        self.now = 1000.0
        self.slept: list[float] = []

    def monotonic(self) -> float:
        return self.now

    perf_counter = monotonic

    def sleep(self, seconds: float) -> None:
        self.slept.append(seconds)
        self.now += seconds


@pytest.fixture(autouse=True)
def _fresh_connection(monkeypatch):
    connection.reset_dashboard_cache_runtime_for_tests()
    monkeypatch.setenv("REDIS_URL", "redis://x")
    monkeypatch.setenv("FOMS_DASHBOARD_MICRO_CACHE_ENABLED", "1")
    yield
    connection.reset_dashboard_cache_runtime_for_tests()


@pytest.fixture
def clock(monkeypatch):
    clock = Clock()
    monkeypatch.setattr(slices, "time", clock)
    monkeypatch.setattr(connection, "time", clock)
    return clock


def _plug(monkeypatch, server: FakeRedis) -> FakeRedis:
    monkeypatch.setattr(redis.Redis, "from_url", lambda _url, **_kw: server)
    return server


def _ask(compute, key=KEY, ttl=30):
    return slices.get_or_compute_dashboard_slice(key, ttl, compute, page="orders", slice_name="summary_counts")


def _never():
    raise AssertionError("다시 셈하면 안 된다")


def test_old_name_is_the_same_module():
    """옛 이름에 넣은 가짜가 도는 코드에 닿으려면 두 이름이 같은 모듈이어야 한다."""
    from foms.services.common import dashboard_cache

    assert dashboard_cache is slices


def test_every_public_name_is_the_one_from_its_own_file():
    """목록 이름 · 연결 · 주문 저장 규칙은 slices 를 거쳐 불러도 원래 파일의 것이다."""
    for name in slices.__all__:
        for home in (connection, families, order_save, observe):
            if hasattr(home, name):
                assert getattr(slices, name) is getattr(home, name), name


def test_cache_names_never_change():
    """배포가 겹치는 동안 옛 서버와 새 서버가 같은 이름으로 읽고 지운다. 글자가 바뀌면 서로 못 본다."""
    build = connection.build_dashboard_cache_key
    assert build("orders", "summary_counts", {"mine": False, "q": "거실", "uid": 7}) == KEY
    assert build(" orders ", "summary_counts", {"uid": 7, "q": "거실", "mine": False}) == KEY
    assert families.ALL_DASHBOARD_FAMILIES == (
        "orders", "measurement", "shipment", "construction", "history", "production", "drawing",
    )


def test_value_left_by_the_old_server_is_read(monkeypatch):
    """옛 서버가 담아 둔 글자를 새 서버가 그대로 읽는다. 담긴 null 도 답이다."""
    server = _plug(monkeypatch, FakeRedis())
    server.values[KEY] = '{"rows":[{"id":3,"name":"거실장"}],"total":1}'
    assert _ask(_never) == {"rows": [{"id": 3, "name": "거실장"}], "total": 1}
    server.values[KEY] = "null"
    assert _ask(_never) is None


def test_first_request_computes_and_stores(monkeypatch):
    """먼저 온 요청: 읽어 보고, 10초짜리 자물쇠를 걸고, 셈해 담고, 자물쇠를 푼다."""
    server = _plug(monkeypatch, FakeRedis())
    assert _ask(lambda: {"이름": "거실장", "n": 1}) == {"이름": "거실장", "n": 1}
    lock = f"{KEY}:sf"
    assert server.asked == [
        ("ping",),
        ("get", KEY),
        ("set", lock, True, 10),
        ("setex", KEY, 30, '{"이름":"거실장","n":1}'),
        ("get", lock),
        ("delete", lock),
    ]


def test_value_that_cannot_be_stored_is_still_returned(monkeypatch):
    """JSON 으로 못 바꾸는 값은 담지 않고 돌려주며, 자물쇠도 푼다."""
    server = _plug(monkeypatch, FakeRedis())
    answer = {1, 2}
    assert _ask(lambda: answer) is answer
    assert server.values == {}


def test_later_request_reads_what_the_first_one_stored(monkeypatch, clock):
    """누가 이미 셈하는 중이면 0.05초마다 들여다보고, 담기는 대로 읽는다."""
    server = _plug(monkeypatch, FakeRedis())
    server.values[f"{KEY}:sf"] = "먼저 온 요청"

    def sleep(seconds):
        Clock.sleep(clock, seconds)
        if len(clock.slept) == 3:
            server.values[KEY] = "[1]"

    clock.sleep = sleep
    assert _ask(_never) == [1]
    assert clock.slept == [0.05] * 3
    assert server.values[f"{KEY}:sf"] == "먼저 온 요청"


def test_later_request_computes_after_three_seconds(monkeypatch, clock):
    """3초를 기다려도 담기지 않으면 직접 셈한다. 남의 자물쇠는 풀지 않는다."""
    server = _plug(monkeypatch, FakeRedis())
    server.values[f"{KEY}:sf"] = "먼저 온 요청"
    assert _ask(lambda: "직접") == "직접"
    assert 3.0 <= clock.now - 1000.0 < 3.1
    assert server.values[f"{KEY}:sf"] == "먼저 온 요청"


@pytest.mark.parametrize("broken", [("get",), ("set",), ("setex",), ("delete",), ("get", "set", "setex", "delete")])
def test_broken_redis_never_breaks_the_page(monkeypatch, broken):
    _plug(monkeypatch, FakeRedis(broken))
    assert _ask(lambda: [1, 2]) == [1, 2]


def test_failed_connection_waits_a_minute_then_recovers(monkeypatch, clock):
    """처음에 못 붙으면 60초 동안은 연결을 시도하지 않고, 그 뒤 첫 요청이 다시 붙는다."""
    server = _plug(monkeypatch, FakeRedis(broken=("ping",)))
    assert connection.get_dashboard_redis() is None
    server.broken = ()
    clock.now += 59.9
    assert connection.get_dashboard_redis() is None
    assert server.asked == [("ping",)]
    clock.now += 0.1
    assert connection.get_dashboard_redis() is server
    assert server.asked == [("ping",), ("ping",)]


def test_every_way_out_is_observed(monkeypatch, clock):
    """셈한 값이든 읽은 값이든 어떤 길로 나가도 진단에 남는다."""
    server = _plug(monkeypatch, FakeRedis())
    with Flask(__name__).test_request_context():
        _ask(lambda: 1)
        _ask(_never)
        del server.values[KEY]
        server.values[f"{KEY}:sf"] = "먼저 온 요청"
        clock.sleep = lambda _seconds: server.values.update({KEY: "1"})
        _ask(_never)
        monkeypatch.delenv("FOMS_DASHBOARD_MICRO_CACHE_ENABLED")
        _ask(lambda: 1)
        assert observe.format_slice_observations() == (
            "summary_counts=miss:0;summary_counts=hit:0;summary_counts=hit_sf:0;summary_counts=bypass:0"
        )


def test_clearing_deletes_in_batches(monkeypatch):
    """한 묶음의 것만 500개씩 지우고, 10,000개를 넘으면 멈춘다."""
    server = _plug(monkeypatch, FakeRedis())
    server.values = {f"foms:dashcache:v1:orders:s:{n}": "1" for n in range(1200)}
    server.values["foms:dashcache:v1:history:s:1"] = "1"
    assert slices.invalidate_dashboard_family("orders") == 1200
    assert [len(call) - 1 for call in server.asked if call[0] == "unlink"] == [500, 500, 200]
    assert list(server.values) == ["foms:dashcache:v1:history:s:1"]

    server.values = {f"foms:dashcache:v1:orders:s:{n}": "1" for n in range(10_300)}
    assert slices.invalidate_dashboard_family("orders") == 10_000


def test_one_failed_batch_does_not_stop_the_rest(monkeypatch):
    server = _plug(monkeypatch, FakeRedis(broken=("unlink",)))
    server.values = {f"foms:dashcache:v1:orders:s:{n}": "1" for n in range(600)}
    assert sweep.clear_family(server, "orders") == 0
    assert [call[0] for call in server.asked] == ["scan", "unlink", "unlink"]


@pytest.fixture
def cleared(monkeypatch):
    """지운 목록 묶음과, 추천 캐시를 지운 까닭."""
    done = []
    monkeypatch.setattr(slices, "invalidate_dashboard_family", lambda family: done.append(family) or 1)
    monkeypatch.setattr(
        "foms.services.shipment_as_recommendation_cache.invalidate_shipment_as_recommendation_cache",
        lambda *, reason: done.append(reason),
    )
    return done


def test_delete_clears_recommendations_too(cleared):
    assert slices.invalidate_dashboard_caches_after_delete_transition("order_delete") == 7
    assert cleared == [*families.ALL_DASHBOARD_FAMILIES, "order_delete"]


def test_committed_mutation_clears_its_families(cleared):
    """저장이 끝나야 비운다. 되돌린 저장의 뜻은 다음 저장으로 새지 않는다."""
    import app  # noqa: F401 — 앱이 뜰 때 저장을 지켜보는 일을 건다

    engine = create_engine("sqlite://")
    key = families.MUTATION_CACHE_INTENT_KEY
    with Session(engine) as session:
        session.connection()
        session.info[key] = {"broad": False, "stages": ["MEASURE", "MEASURE"]}
        session.rollback()
        session.connection()
        session.commit()
        assert cleared == []
        session.connection()
        session.info[key] = {"broad": True}
        session.commit()
    assert cleared == [*families.ALL_DASHBOARD_FAMILIES, "order_mutation"]


def _order(**changes):
    data = {
        "workflow": {"stage": "MEASURE", "current_quest": {"owner_person": "담당 가"}},
        "schedule": {"measurement": {"date": "2026-9-3", "time": "10:00"}, "construction": {"date": "2027/01/05"}},
        "parties": {"customer": {"name": "손님 가"}, "manager": {"name": "담당 가", "names": ["담당 가", "담당 나"]}},
        "items": [{"product_name": "거실장", "construction_date": "2027-01-06"}, "깨진 값"],
        "remake": {"cycles": [{"visit": {"date": "2027-01-07"}}]},
        "drawing_status": "TRANSFERRED",
        **changes.pop("data", {}),
    }
    return SimpleNamespace(**{"status": "RECEIVED", "is_erp_order": True, "erp_stage_code": "MEASURE",
                              "structured_data": data, **changes})


def test_order_snapshot_is_written_the_same_way():
    """저장 전과 뒤를 견주는 값. 날짜 꼴을 맞추고 품목 · 재방문 날짜까지 담는다."""
    snap = order_save.order_dashboard_cache_axes(_order())
    assert snap["core"] == '["RECEIVED", false, true, false]'
    assert snap["stages"] == ("MEASURE", "MEASURE", "")
    assert snap["measurement_dates"] == ("2026-09-03",)
    assert snap["shipment_dates"] == ("2027-01-05", "2027-01-06", "2027-01-07")
    assert snap["loading_date"] == ()
    assert snap["drawing"] == '["TRANSFERRED", null, null, null, null]'
    assert '"손님 가"' in snap["identity"]
    assert '"거실장"' in snap["identity"]


@pytest.mark.parametrize(
    ("changes", "picked"),
    [
        ({}, ("orders", "measurement")),
        ({"customer_name": "손님 나"}, ("orders", "measurement", "history")),
        ({"shipping_scheduled_date": "2026-03-01"}, ("orders", "measurement", "shipment")),
        ({"data": {"drawing_status": "CONFIRMED"}}, ("orders", "measurement", "drawing")),
        ({"status": "DELETED"}, families.ALL_DASHBOARD_FAMILIES),
        ({"erp_stage_code": "처음 보는 단계"}, families.ALL_DASHBOARD_FAMILIES),
    ],
)
def test_order_save_picks_the_families(changes, picked):
    snap = order_save.order_dashboard_cache_axes
    today = datetime.date(2026, 6, 1)
    assert order_save.dashboard_families_for_order_save(snap(_order()), snap(_order(**changes)), today=today) == picked


def test_order_save_clears_boards_that_show_the_next_two_weeks():
    """날짜가 그대로여도 오늘부터 14일 안이면 날짜로 보는 목록을 비운다."""
    snap = order_save.order_dashboard_cache_axes(_order())
    pick = order_save.dashboard_families_for_order_save
    assert "shipment" in pick(snap, snap, today=datetime.date(2026, 12, 22))
    assert "shipment" not in pick(snap, snap, today=datetime.date(2026, 12, 21))
