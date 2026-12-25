"""네이버 정산 호출 · 토큰 보관 · 앱 만료 알림이 옛것과 똑같이 도는지 견준다."""

from __future__ import annotations

import datetime as dt
import logging
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from models import Notification, NotificationUserState, SystemSetting, User
from tests.support.naver_twin import CLIENT, DB, fresh, same_answer
from tests.support.naver_twin_stage import pair

DAY = dt.date(2031, 1, 2)
NEXT = dt.date(2031, 1, 5)
NOON = dt.datetime(2031, 1, 2, 12, 30)


def _try(call: Any, *args: Any, **options: Any) -> tuple:
    try:
        return "답", call(*args, **options)
    except Exception as error:  # noqa: BLE001 — 낸 오류도 견줄 거리다
        return "오류", type(error).__name__, str(error), type(error.__cause__).__name__


# --- 정산 호출

def _settle(name: str, *steps: tuple[tuple, dict]) -> Any:
    """같은 호출을 여러 값으로 부른다. 나간 요청은 견줌 틀이 견준다."""
    def run(client: Any) -> list[tuple]:
        return [_try(getattr(client, name), *args, **options) for args, options in steps]

    return same_answer((run, run), CLIENT, wire=[{"elements": [n], "pagination": {"page": n}} for n in range(len(steps))])


def _sent(seen: Any) -> list[dict]:
    return [one for one in seen.wire if not one["url"].endswith("/oauth2/token")]


@pytest.mark.parametrize("name, path", [
    ("get_settle_daily", "settle/daily"), ("get_vat_daily", "vat/daily"), ("get_vat_cases", "vat/case"),
])
def test_calls_by_period(name, path):
    seen = _settle(
        name, ((DAY, NEXT), {}), ((NOON, NEXT), {"page": 2, "page_size": 7}), ((DAY, NEXT), {"page": "3", "page_size": 1}),
        ((DAY, NEXT), {"page_size": 1000}), (("2031-01-02", None), {"page": 0}), ((DAY, "2031-01-05"), {"page": 0}),
        ((DAY, NEXT), {"page": 0}), ((DAY, NEXT), {"page_size": 0}), ((DAY, NEXT), {"page_size": 1001}),
        ((DAY, NEXT), {"page": None}), ((DAY, NEXT), {"page_size": "글자"}))
    assert [one[0] for one in seen.result] == ["답"] * 4 + ["오류"] * 7
    first, second = _sent(seen)[:2]
    assert first["url"].endswith(f"/v1/pay-settle/{path}")
    assert list(first["params"].items()) == [
        ("startDate", "2031-01-02"), ("endDate", "2031-01-05"), ("pageNumber", 1), ("pageSize", 1000)]
    assert list(second["params"].values()) == ["2031-01-02", "2031-01-05", 2, 7]


@pytest.mark.parametrize("name, path", [
    ("get_settle_cases", "settle/case"), ("get_settle_commission_details", "settle/commission-details"),
])
def test_calls_by_day(name, path):
    kinds = {field: [*pair(f"settle_enums:{table}")[0], None, "", "  ", "없는 값"] for field, table in (
        ("period_type", "PERIOD_TYPES"), ("settle_type", "SETTLE_TYPES"), ("settle_decision_type", "SETTLE_DECISION_TYPES"))}
    steps: list[tuple[tuple, dict]] = [((DAY,), {field: value}) for field, values in kinds.items() for value in values]
    steps += [((DAY,), {field: value}) for field in ("order_id", "product_order_id") for value in (None, "", " ", " N-1 ", 12)]
    everything = {field: f" {values[0]} " for field, values in kinds.items()}
    steps += [((NOON,), {**everything, "order_id": "N-1", "product_order_id": "P-1", "page": 4, "page_size": 9}),
              (("글자",), {"period_type": "없는 값"}), ((DAY,), {"settle_type": "없는 값", "page": 0}), ((DAY,), {"page": 0}), ((DAY,), {})]
    seen = _settle(name, *steps)
    assert [one[0] for one in seen.result].count("오류") == 6
    sent = _sent(seen)
    assert {one["url"].partition("/v1/pay-settle/")[2] for one in sent} == {path}
    assert list(sent[-2]["params"]) == ["searchDate", "periodType", "settleType", "settleDecisionType", "orderId",
                                        "productOrderId", "pageNumber", "pageSize"]
    assert list(sent[-1]["params"]) == ["searchDate", "periodType", "pageNumber", "pageSize"]


# --- 응답 헤더

class _OnlyGet:
    def get(self, _name: str) -> Any:
        return " 3 "


class _OnlyItems:
    def items(self) -> list[tuple[Any, Any]]:
        return [(1, "숫자 이름"), ("X-LEFT", None), ("x-left", "둘째")]


@pytest.mark.parametrize("headers", [
    None, {}, {"X-Left": " 7 "}, {"x-left": "5", "X-LEFT": "6"}, {"X-LEFT": None, "x-left": "6"}, {"X-Left": None, "x-LEFT": 0},
    {"X-Left": 0}, {"X-Left": ""}, {"X-Left": "2.5"}, {"다른 것": "1"}, _OnlyGet(), _OnlyItems(), ["목록"],
], ids=lambda headers: type(headers).__name__ if not isinstance(headers, dict) else str(headers))
def test_reading_a_header(headers):
    for name in ("_header_text", "_header_int"):
        same_answer(f"client:{name}", SimpleNamespace(headers=headers), "X-Left")
        same_answer(f"client:{name}", object(), "X-Left")


# --- 호출 간격과 토큰 보관

def test_spacing_between_calls():
    def run(make: Any) -> Any:
        times = iter([10.0, 10.0, 10.1, 11.5, 30.0, 30.2])
        spacer = make(4, clock=lambda: next(times))
        return spacer.interval, [spacer.reserve() for _ in range(6)], [_try(make, bad) for bad in (0, -1, "글자")]

    waits = same_answer((run, run), fresh(lambda side: side.of("client:CallSpacer"))).result[1]
    assert waits[:2] == [0.0, 0.25]


class _Redis:
    """시킨 일을 적어 두는 가짜 Redis."""

    def __init__(self, answer: Any) -> None:
        self.answer, self.asked = answer, []

    def _do(self, *asked: Any) -> Any:
        self.asked.append(asked)
        if isinstance(self.answer, Exception):
            raise self.answer
        return self.answer

    def get(self, key: str) -> Any:
        return self._do("get", key)

    def setex(self, key: str, seconds: int, value: str) -> Any:
        return self._do("setex", key, seconds, value)


def _logs(caplog: Any) -> list[tuple[str, str]]:
    return [(one.levelname, one.getMessage()) for one in caplog.records if "[NAVER]" in one.getMessage()]


@pytest.mark.parametrize("answer", [None, "토큰".encode(), "토큰", 7, ConnectionError("끊김"), TimeoutError("늦음")], ids=repr)
def test_tokens_kept_in_redis(answer, caplog):
    def run(make: Any) -> Any:
        caplog.clear()
        server = _Redis(answer)
        cache = make(server)
        return cache.get("이름"), [cache.set("이름", "값", seconds) for seconds in (0, -5, 60)], server.asked, _logs(caplog)

    seen = same_answer((run, run), fresh(lambda side: side.of("client:RedisTokenCache")))
    assert ("setex", "이름", 1, "값") in seen.result[2]


def test_tokens_kept_in_memory():
    def run(make: Any) -> Any:
        now = [1000.0]
        with mock.patch("time.time", lambda: now[0]):
            cache = make()
            answers = [cache.get("이름")]
            for seconds, later in ((60, 59.0), (60, 60.0), (0, 0.5), (0, 1.0), (-3, 2.0)):
                cache.set("이름", f"값 {seconds}", seconds)
                now[0] += later
                answers.append((cache.get("이름"), dict(cache._store)))
        return answers

    same_answer((run, run), fresh(lambda side: side.of("client:MemoryTokenCache")))


@pytest.mark.parametrize("url, kind", [
    (None, "MemoryTokenCache"), ("", "MemoryTokenCache"), ("  ", "MemoryTokenCache"), ("틀린 주소", "MemoryTokenCache"),
    (" redis://example.test:6379/0", "MemoryTokenCache"), ("redis://example.test:6379/3", "RedisTokenCache"),
])
def test_where_tokens_are_kept(caplog, url, kind):
    """주소가 이상하면 메모리에 두고 계속 돈다. 만들 때는 Redis 에 연결하지 않는다."""
    def run(make: Any) -> Any:
        caplog.clear()
        with mock.patch.dict("os.environ", {} if url is None else {"REDIS_URL": url}):  # 견줌 틀이 지운 뒤에 넣는다
            cache = make()
        settings = cache._client.connection_pool.connection_kwargs if hasattr(cache, "_client") else {}
        plain = {key: value for key, value in settings.items() if isinstance(value, (str, int, float, type(None)))}
        return type(cache).__name__, plain, _logs(caplog)

    seen = same_answer((run, run), fresh(lambda side: side.of("client:default_token_cache")))
    assert seen.result[0] == kind
    assert (kind == "RedisTokenCache") == (seen.result[1].get("socket_timeout") == 2)
    assert bool(seen.result[2]) == (bool(url) and kind == "MemoryTokenCache")


@pytest.mark.parametrize("name", [
    "BASE_URL", "KST", "MAX_WINDOW", "DETAIL_BATCH_SIZE", "LAST_CHANGED_LIMIT", "LAST_CHANGED_MAX_PAGES",
    "TOKEN_REFRESH_MARGIN_SECONDS", "RETRYABLE_STATUS", "RATE_LIMIT_REPLENISH_HEADER", "RATE_LIMIT_REMAINING_HEADER",
    "RATE_LIMIT_BURST_HEADER", "RATE_LIMIT_WARN_REMAINING", "QUOTA_LIMIT_HEADER", "SETTLE_MAX_PAGE_SIZE",
    "DEFAULT_SETTLE_PERIOD_TYPE", "DEFAULT_TIMEOUT_SECONDS", "DEFAULT_MAX_RETRIES", "BACKOFF_BASE_SECONDS",
    "BACKOFF_CAP_SECONDS", "RATE_LIMIT_RPS", "RATE_LIMIT_RETRY_DELAY_SECONDS", "CLAIM_CALLS_PER_SECOND",
])
def test_numbers_and_names_are_the_same(name):
    old, new = pair(f"client:{name}")
    assert old == new


# --- 앱 만료 알림

KEY = "naver_app_expiry"
TODAY = dt.date(2031, 3, 10)


def _user(name: str, role: str = "ADMIN", *, active: bool = True) -> User:
    return User(username=name, password="x", name=name, role=role, team="CS", is_active=active)


@pytest.fixture
def staffed(twin, monkeypatch):
    """관리자 둘과, 알림을 받으면 안 되는 두 사람을 깔아 둔다."""
    monkeypatch.delenv("NAVER_COMMERCE_APP_EXPIRES_ON", raising=False)
    twin.session.add_all([_user("boss1"), _user("boss2"), _user("left", active=False), _user("staff", "STAFF")])
    twin.session.commit()
    return twin


def _save(twin: Any, value: Any) -> None:
    twin.session.add(SystemSetting(setting_key=KEY, setting_value=value, version=3))
    twin.session.commit()


def _in(days: int) -> str:
    return (TODAY + dt.timedelta(days=days)).isoformat()


@pytest.mark.parametrize("days, notified, sent", [
    (8, [], None), (7, [], 7), (7, [7], None), (5, [7], None), (4, None, 7), (3, [7], 3), (3, [], 3), (2, [7, 3], None),
    (1, [7, 3], 1), (0, [7, 3, 1], 0), (0, [7, 3, 1, 0], None), (-2, [], 0), (-2, [0], 1), (-2, [0, 1, 3, 7], None),
    (3, ["7", "글자", None, "-1", 2.5, "X7"], 3),
])
def test_when_the_warning_goes_out(staffed, caplog, days, notified, sent):
    _save(staffed, {"expires_on": _in(days), "notified": notified, "다른 칸": 1})

    def run(function: Any) -> Any:
        def go(session: Any) -> Any:
            caplog.clear()
            answer = function(session, today=TODAY, now=dt.datetime(2031, 3, 10, 1, 2))
            return answer, _logs(caplog)
        return go

    old, new = pair("app_expiry:check_and_notify")
    with caplog.at_level(logging.INFO):
        assert staffed.same((run(old), run(new)), DB).result[0] == sent
    notices = staffed.session.query(Notification).all()
    assert len(notices) == (sent is not None)
    assert staffed.session.query(NotificationUserState).count() == 2 * len(notices)
    row = staffed.session.get(SystemSetting, KEY)
    assert row.version == 3 + len(notices)
    if notices:
        assert row.setting_value["notified"][-1] == sent


def test_the_warning_uses_the_clock_when_no_day_is_given(staffed):
    _save(staffed, {"expires_on": "2026-09-16"})
    assert staffed.same("app_expiry:check_and_notify", DB).result == 1


@pytest.mark.parametrize("value", [{}, {"expires_on": "언젠가"}, {"expires_on": "  "}, ["목록"]], ids=str)
def test_no_warning_when_the_day_is_unknown(staffed, value):
    _save(staffed, value)
    assert staffed.same("app_expiry:check_and_notify", DB, today=TODAY).result is None


def test_nothing_is_marked_when_there_is_no_admin(twin):
    twin.session.add_all([_user("left", active=False), _user("staff", "STAFF")])
    _save(twin, {"expires_on": _in(1)})
    assert twin.same("app_expiry:check_and_notify", DB, today=TODAY).result is None
    assert twin.session.get(SystemSetting, KEY).setting_value == {"expires_on": _in(1)}


def test_a_failed_warning_is_not_marked_as_sent(staffed):
    _save(staffed, {"expires_on": _in(1)})

    def broken(*_args: Any) -> None:
        raise RuntimeError("받을 사람을 붙이지 못함")

    staffed.swap("foms.services.notifications.recipients:fan_out_new_notification", broken)
    staffed.same("app_expiry:check_and_notify", DB, today=TODAY, error="RuntimeError")
    staffed.session.rollback()
    assert staffed.session.get(SystemSetting, KEY).setting_value == {"expires_on": _in(1)}


@pytest.mark.parametrize("saved", [None, {"expires_on": "2031-04-01T00:00:00"}, {"expires_on": "2031-13-01"}, {"expires_on": ""},
                                   {"expires_on": 20310401}, {"expires_on": " 2031-04-01 "}], ids=str)
@pytest.mark.parametrize("env", [None, "", "  ", " 2031-05-06 ", "2031-05-06 09:00", "글자"])
def test_reading_the_last_day(twin, monkeypatch, caplog, saved, env):
    """날짜를 적지 않은 것은 조용히 넘기고, 적었는데 읽지 못하면 로그를 남긴다."""
    if env is None:
        monkeypatch.delenv("NAVER_COMMERCE_APP_EXPIRES_ON", raising=False)
    else:
        monkeypatch.setenv("NAVER_COMMERCE_APP_EXPIRES_ON", env)
    if saved is not None:
        _save(twin, saved)

    def run(function: Any) -> Any:
        def go(session: Any) -> Any:
            caplog.clear()
            return function(session), _logs(caplog)
        return go

    old, new = pair("app_expiry:read_expiry_date")
    twin.same((run(old), run(new)), DB)


@pytest.mark.parametrize("saved", [
    {}, {"expires_on": "2031-04-01", "notified": [7, 3], "다른 칸": 1}, {"expires_on": "2030-04-01", "notified": [7, 3]}, ["목록"],
], ids=str)
def test_saving_the_last_day(twin, saved):
    _save(twin, saved)
    twin.same("app_expiry:set_expiry_date", DB, dt.date(2031, 4, 1))
    assert twin.session.get(SystemSetting, KEY).version == 4


def test_the_setting_is_made_when_missing(staffed, monkeypatch):
    """저장된 줄이 없는 서버에서는 새로 만든다. 만료일을 적을 때만 설명 칸을 채운다."""
    session = staffed.session
    monkeypatch.setenv("NAVER_COMMERCE_APP_EXPIRES_ON", _in(3))
    staffed.same("app_expiry:check_and_notify", DB, today=TODAY)
    row = session.get(SystemSetting, KEY)
    assert (row.setting_value, row.description) == ({"notified": [3]}, None)
    session.delete(row)
    session.flush()
    staffed.same("app_expiry:set_expiry_date", DB, TODAY)
    row = session.get(SystemSetting, KEY)
    assert row.setting_value == {"notified": [], "expires_on": "2031-03-10"}
    assert row.description == "네이버 커머스API 앱 인증 만료일 (NAVER-INGEST-01)"
