"""네이버 API 를 부르는 새 클라이언트가 옛것과 똑같이 부르는지 견준다.

나간 요청(주소 · 몸 · 머리글 · 차례)과 쉰 시간은 견줌 틀이 보고, 로그와 토큰 보관함은 여기서 함께 담아 견준다.
"""

from __future__ import annotations

import datetime as dt
import inspect
import logging
import os
from types import SimpleNamespace
from typing import Any
from unittest import mock

import pytest

from tests.support.naver_twin import CLIENT, fresh, same_answer
from tests.support.naver_twin_stage import pair

OK = {"data": {"successProductOrderIds": ["P1"]}}
START = dt.datetime(2031, 1, 2, 9, 0)
#: 다시 보내도 되는 호출과 되돌릴 수 없는 호출.
READ = ("get_product_orders", (["P1"],), {})
CLAIM = ("approve_cancel_product_order", ("P1",), {})
LOGGERS = [f"{home}.client{part}" for home in ("foms.services.integrations.naver_commerce", "foms.areas.naver.service")
           for part in ("", "_orders", "_dispatch", "_claims", "_settle", "_base")]


@pytest.fixture
def calls(caplog):
    """클라이언트 하나로 여러 번 부른 결과를 옛것과 새것에서 견준다. 오류도 글까지 견준다."""
    for name in LOGGERS:
        caplog.set_level(logging.DEBUG, logger=name)

    def compare(*steps: tuple[str, tuple, dict], wire: Any = None, prepare: Any = None) -> list[Any]:
        def run(client: Any) -> dict[str, Any]:
            caplog.clear()
            if prepare:
                prepare(client)
            answers = [_answer(client, *step) for step in steps]
            logs = [(one.levelname, one.getMessage()) for one in caplog.records]
            return {"답": answers, "로그": logs, "보관함": dict(getattr(client._cache, "_store", {}))}

        return same_answer((run, run), CLIENT, wire=wire).result["답"]

    return compare


def _answer(client: Any, name: str, args: tuple, options: dict) -> tuple:
    try:
        answer = getattr(client, name)(*args, **options)
    except Exception as error:  # noqa: BLE001 — 낸 오류도 견줄 거리다
        cause = type(error.__cause__).__name__
        return "오류", type(error).__name__, str(error), cause, getattr(error, "status_code", None), client.last_quota_limit_header
    return "답", answer, client.last_quota_limit_header


def _call(name: str, *args: Any, **options: Any) -> tuple[str, tuple, dict]:
    return name, args, options


def test_every_method_takes_the_same_arguments():
    old, new = pair("client:NaverCommerceClient")
    names = {name for name in dir(old) if callable(getattr(old, name)) and not name.startswith("__")} | {"__init__"}
    for name in names:
        before, after = (inspect.signature(getattr(one, name)) for one in (old, new))
        assert [(one.name, one.kind) for one in before.parameters.values()] == \
            [(one.name, one.kind) for one in after.parameters.values()], name
        assert [repr(one.default) for one in before.parameters.values() if name != "__init__"] == \
            [repr(one.default) for one in after.parameters.values() if name != "__init__"], name
    before, after = (inspect.signature(one.__init__).parameters for one in (old, new))
    for name in ("client_id", "client_secret", "base_url", "timeout", "max_retries", "sleep", "claim_spacer"):
        assert before[name].default == after[name].default, name


# --- 보내기 · 다시 보내기

CUT = ConnectionError("끊김")
SLOW = TimeoutError("시간 초과")


@pytest.mark.parametrize("step", [READ, CLAIM], ids=["읽기", "클레임"])
@pytest.mark.parametrize("wire", [
    [OK],
    [(204, "{}")],
    [(299, OK)], [(300, "옮김")], [(199, "이상한 답")],
    [CUT, OK], [SLOW] * 6, [CUT, (503, "점검"), SLOW, (502, "문"), OK],
    [(500, "고장"), OK], [(500, "고장")] * 6, [(502, "문")] * 6, [(503, "점검")] * 6, [(504, "늦음")] * 6,
    [(429, "한도"), OK], [(429, "한도")] * 6, [(429, "한도"), (500, "고장"), OK], [(429, "한도"), CUT, OK],
    [(401, "토큰"), OK], [(401, "토큰"), (401, "토큰" * 200)], [(401, "토큰"), (429, "한도"), OK],
    [(429, "한도"), (401, "토큰"), (429, "한도"), OK], [(500, "고장"), (401, "토큰"), *[(500, "고장")] * 5],
    [(400, "잘못")], [(403, "막힘")], [(404, "")], [(408, "늦음"), OK], [(501, "없음")],
    ["깨진 답"], [["목록"]], ["null"],
], ids=lambda wire: "-".join(str(one[0]) if isinstance(one, tuple) else type(one).__name__ for one in wire))
def test_sending_again(calls, step, wire):
    calls(step, wire=[*wire, *[OK] * 3])


def test_claim_is_never_sent_twice_after_a_cut(calls):
    [answer] = calls(CLAIM, wire=[CUT])
    assert answer[:2] == ("오류", "NaverCommerceError")
    [answer] = calls(CLAIM, wire=[(500, "고장")])
    assert answer[:2] == ("오류", "NaverCommerceHTTPError")


def test_claims_keep_their_distance_and_reads_do_not(calls):
    calls(CLAIM, CLAIM, READ, CLAIM, READ, READ, wire=[OK, (401, "토큰"), OK, {"data": []}, (429, "한도"), OK, {}, {}])


@pytest.mark.parametrize("limit", [0, 1, 2])
def test_retry_count_can_be_set(calls, limit):
    calls(READ, READ, wire=[*[(500, "고장")] * (limit + 1), CUT, OK, OK, OK],
          prepare=lambda client: setattr(client, "_max_retries", limit))


@pytest.mark.parametrize("headers", [
    {"GNCP-GW-RateLimit-Remaining": "2", "GNCP-GW-RateLimit-Replenish-Rate": "2", "GNCP-GW-RateLimit-Burst-Capacity": "4"},
    {"gncp-gw-ratelimit-remaining": "1"}, {"GNCP-GW-RateLimit-Remaining": "0"}, {"GNCP-GW-RateLimit-Remaining": "글자"},
    {"GNCP-GW-RateLimit-Replenish-Rate": "3"}, {"GNCP-GW-RateLimit-Burst-Capacity": "5"},
    {"gncp-gw-quota-limit": "10"}, {"GNCP-GW-Quota-Limit": " "}, {}, None,
], ids=str)
def test_limit_headers(calls, headers):
    calls(READ, CLAIM, READ, wire=[(200, {}, headers), (429, "한도", headers), OK, {}])


class _Odd:
    """답의 한 군데가 망가진 전송."""

    def __init__(self, **parts: Any) -> None:
        self._parts = parts

    def request(self, _method: str, url: str, **_sent: Any) -> Any:
        if url.endswith("/oauth2/token"):
            return SimpleNamespace(status_code=200, headers={}, json=lambda: {"access_token": "토큰"})
        parts = self._parts

        class Answer:
            def __getattr__(self, name: str) -> Any:
                if isinstance(parts.get(name), Exception):
                    raise parts[name]
                if name in parts:
                    return parts[name]
                raise AttributeError(name)

        return Answer()


class _BadNumber:
    def __str__(self) -> str:
        raise RuntimeError("읽을 수 없는 머리글")


@pytest.mark.parametrize("parts", [
    {}, {"status_code": 400}, {"status_code": 400, "text": None}, {"status_code": 400, "text": RuntimeError("본문 없음")},
    {"status_code": "404", "text": "글자 상태"}, {"status_code": 200},
    {"status_code": 200, "json": lambda: {}, "headers": {"GNCP-GW-RateLimit-Remaining": _BadNumber()}},
], ids=["아무것도 없음", "본문 칸 없음", "본문이 빔", "본문을 못 읽음", "글자 상태", "읽을 수 없는 답", "한도를 못 읽음"])
def test_broken_answers(calls, parts):
    calls(READ, CLAIM, prepare=lambda client: setattr(client, "_transport", _Odd(**parts)))


def test_session_is_made_once_when_no_transport_is_given(calls):
    made = []

    def session() -> _Odd:
        made.append(1)
        return _Odd(status_code=200, json=lambda: {"data": []})

    with mock.patch("requests.Session", session):
        calls(READ, READ, prepare=lambda client: setattr(client, "_transport", None))
    assert len(made) == 2  # 옛것과 새것이 하나씩


# --- 토큰

@pytest.mark.parametrize("answer", [
    {"access_token": "가", "expires_in": 10800}, {"access_token": "가"}, {"access_token": 7, "expires_in": "900"},
    {"access_token": "가", "expires_in": 10}, {"access_token": "가", "expires_in": 0}, {"access_token": ""},
    {"message": "거절" * 200}, (401, "서명"), (400, "잘못"), (500, "고장"), (429, "한도"),
], ids=str)
def test_token(calls, answer):
    def wire(_method: str, path: str, _sent: dict) -> Any:
        return answer if path.endswith("/oauth2/token") else {"data": []}

    calls(_call("get_access_token"), _call("get_access_token"), _call("get_access_token", force_refresh=True), READ, wire=wire)


@pytest.mark.parametrize("lifetime", [100, 1000, 10800])
def test_token_is_asked_again_after_it_expires(calls, lifetime):
    def wire(_method: str, path: str, sent: dict) -> Any:
        if path.endswith("/oauth2/token"):
            return {"access_token": f"{sent['data']['timestamp']} 에 받은 것", "expires_in": lifetime}
        return {"data": []}

    waits = [_call("_sleep", seconds) for seconds in (59, 2, 700, 10000)]
    calls(READ, *[step for wait in waits for step in (wait, READ)], wire=wire)


@pytest.mark.parametrize("ids", [{}, {"client_id": "직접", "client_secret": "$2b$04$" + "." * 22},
                                 {"client_id": ""}, {"client_secret": ""}, {"base_url": "https://example.test//"}], ids=str)
@pytest.mark.parametrize("env", ["그대로", "없음", "빈칸"])
def test_new_client_reads_its_settings(ids, env):
    def run(make: Any) -> Any:
        for name in ("NAVER_COMMERCE_CLIENT_ID", "NAVER_COMMERCE_CLIENT_SECRET"):
            if env == "없음":
                os.environ.pop(name)
            elif env == "빈칸":
                os.environ[name] = f" {os.environ[name]} "
        client = make(**ids)
        return (client.client_id, client._client_secret, client.base_url, client._cache_key, type(client._cache).__name__,
                client._timeout, client._max_retries, client.last_quota_limit_header,
                _answer(client, "get_product_orders", (["P1"],), {}))

    same_answer((run, run), fresh(lambda side: side.of("client:NaverCommerceClient")), wire=[{}])


def test_given_parts_are_used():
    def run(make: Any) -> Any:
        spacer = SimpleNamespace(reserve=lambda: 1.5)
        cache = SimpleNamespace(get=lambda key: f"보관 {key}", set=None)
        client = make("가", "나", token_cache=cache, timeout=3, max_retries=0, claim_spacer=spacer)
        return [_answer(client, *step) for step in (CLAIM, READ)]

    same_answer((run, run), fresh(lambda side: side.of("client:NaverCommerceClient")), wire=[OK, CUT])


# --- 주문 읽기 · 발주와 발송

def _page(count: int, more: Any = None) -> dict:
    return {"data": {"lastChangeStatuses": [{"productOrderId": f"P{n}"} for n in range(count)], "more": more}}


@pytest.mark.parametrize("wire", [
    [_page(2)], [{}], [{"data": None}], [_page(0, {"moreFrom": "다음"})], [_page(1, {"moreSequence": "3"})],
    [_page(2, {"moreFrom": "둘째", "moreSequence": 7}), _page(1, {"moreFrom": "셋째"}), _page(1)],
    [_page(1, {"moreFrom": "계속", "moreSequence": "0"})] * 200,
], ids=["한 쪽", "빈 답", "빈 자료", "항목 없이 이어받기", "차례만", "이어받기", "끝없음"])
def test_changed_orders(calls, wire):
    calls(_call("get_last_changed_statuses", START, START + dt.timedelta(minutes=5)), wire=wire)


def test_changed_orders_over_several_windows(calls):
    wire = [_page(1, {"moreFrom": "이어서"}), _page(2), _page(3), _page(0)]
    calls(_call("get_last_changed_statuses", START, START + dt.timedelta(days=2, hours=3)), wire=[*wire, *[_page(1)] * 3])


@pytest.mark.parametrize("ids", [[], [None, ""], [1, "P2", None], [f"P{n}" for n in range(701)]], ids=len)
def test_order_details_and_place_orders(calls, ids):
    calls(_call("get_product_orders", ids), _call("confirm_place_orders", ids),
          wire=lambda _method, path, _sent: {"data": [{"길": path}]} if path.endswith("query") else {"data": None}
          if not path.endswith("token") else None)


@pytest.mark.parametrize("rows", [
    None, [], ["글자"], [{}], [{"productOrderId": " "}], [{"productOrderId": "P1"}], [{"productOrderId": "P1", "deliveryMethod": " "}],
    [{"productOrderId": "P1", "deliveryMethod": "DIRECT_DELIVERY", "dispatchDate": "2031-01-02T00:00:00.000+09:00"}, None],
    [{"productOrderId": "P1", "deliveryMethod": "DIRECT_DELIVERY"}, {"deliveryMethod": "DIRECT_DELIVERY"}],
], ids=str)
def test_dispatch(calls, rows):
    calls(_call("dispatch_product_orders", rows), wire=[OK])


# --- 취소와 반품

ORDER_IDS = [None, "", "  ", " P1 ", 12]
TEXTS = [None, "", "  ", " 사유 "]


@pytest.mark.parametrize("order_id", ORDER_IDS)
def test_claims(calls, order_id):
    steps = [_call("approve_cancel_product_order", order_id), _call("approve_return_product_order", order_id)]
    for text in TEXTS:
        steps.append(_call("reject_return_product_order", order_id, reason=text))
        steps.append(_call("request_cancel_product_order", order_id, reason=text))
        steps += [_call("request_return_product_order", order_id, reason=text, collect_method=way) for way in TEXTS]
    calls(*steps, wire=[OK] * len(steps))


@pytest.mark.parametrize("name, options", [
    ("request_cancel_product_order", {"reason": " SOLD_OUT "}),
    ("request_return_product_order", {"reason": " BROKEN ", "collect_method": " RETURN_INDIVIDUAL "}),
], ids=["취소", "반품"])
def test_claim_details(calls, name, options):
    more = [{"detail": detail, "quantity": quantity} for detail in (None, "", " 자세히 ", "긴" * 501, 5)
            for quantity in (None, 0, 1, "2", "둘")]
    calls(*[_call(name, "P1", **options, **one) for one in more], wire=[OK] * len(more))


# --- 정산

DAY = dt.date(2031, 1, 2)


@pytest.mark.parametrize("name", ["get_settle_daily", "get_vat_daily", "get_vat_cases"])
def test_settle_periods(calls, name):
    pairs = [(DAY, DAY), (START, DAY), (DAY, "2031-01-02"), (None, DAY)]
    calls(*[_call(name, *days) for days in pairs],
          *[_call(name, DAY, DAY, page=page, page_size=size) for page, size in ((0, 1), (2, 1000), (1, 0), (1, 1001), ("3", "5"))],
          wire=[OK] * 9)


@pytest.mark.parametrize("name", ["get_settle_cases", "get_settle_commission_details"])
def test_settle_cases_with_defaults(calls, name):
    calls(_call(name, DAY), _call(name, START, page=3, page_size=7), _call(name, "글자"), _call(name, DAY, page=0), wire=[OK] * 4)
