"""한 집 묶기 · 보내기 전에 막기 · 네이버 답 가르기 · 처리 상태 적기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from models import ExternalOrderLink
from tests.support.naver_twin import DB, NOW, pair, same_answer

OLD = "fulfillment:"
STAMP = NOW.replace(tzinfo=None)
HOME = {"tel1": "01011112222", "baseAddress": "서울시 강남구 테헤란로 152", "detailedAddress": "101동"}
ELSEWHERE = {**HOME, "baseAddress": "부산시 해운대구 센텀로 1"}
CANCELED = {"canceled_at": "2026-09-14T01:00:00"}
PARTIAL = {**CANCELED, "cancel_scope": "partial"}
WHOLE = {**CANCELED, "cancel_scope": "household"}
CANCEL_FAILED = {"last_error": "취소 거절", "last_error_at": "2026-09-14T01:00:00", "last_error_action": "cancel"}


def _snapshot(pid: str, order_no: str, *, claim: str = "", kind: str = "", home: dict | None = None,
              sent: str = "", goods: str | None = "본품") -> dict[str, Any]:
    product: dict[str, Any] = {"productOrderId": pid, "shippingAddress": home or HOME}
    if goods is not None:
        product["productClass"] = goods
    if claim:
        product.update(claimStatus=claim, claimType=kind or claim.split("_")[0])
    found: dict[str, Any] = {"order": {"orderId": order_no}, "productOrder": product}
    if sent:
        found["delivery"] = {"sendDate": sent}
    return found


def _link(pid: str, order_no: str = "N-1", *, state: Any = None, triage: Any = None, sync: str = "LINKED",
          place: str | None = None, raw: Any = None, channel: str = "NAVER", **snapshot: Any) -> ExternalOrderLink:
    row = ExternalOrderLink(
        channel=channel, external_id=pid, external_order_no=order_no, sync_status=sync, place_order_status=place,
        raw_snapshot=_snapshot(pid, order_no or "", **snapshot) if raw is None else raw,
        triage_state=triage if triage is not None else ({"fulfillment": state, "dock": {"a": 1}} if state else None))
    db_session.add(row)
    db_session.commit()
    return row


def _plain(value: Any) -> Any:
    """연결 줄을 번호로 바꾼다. 양쪽이 같은 줄을 골랐는지 차례까지 견주려는 것이다."""
    if isinstance(value, ExternalOrderLink):
        return value.external_id
    return [_plain(item) for item in value] if isinstance(value, list) else value


def _each(name: str) -> tuple[Callable, Callable]:
    """한 번에 여러 경우를 부르는 (옛것, 새것). 오류와, 막은 뒤 DB 에 아직 안 내려간 줄이 있는지도 적는다."""

    def many(function: Callable) -> Callable:
        def run(session: Any, cases: list[tuple[list, dict]]) -> list[Any]:
            seen = []
            for args, options in cases:
                try:
                    answer = _plain(function(*[session if arg is DB else arg for arg in args], **options))
                except Exception as error:  # noqa: BLE001 — 어떤 오류든 종류와 글을 양쪽이 견준다
                    answer = (type(error).__name__, str(error))
                seen.append((answer, len(session.dirty)))
            return seen
        return run

    old, new = pair(OLD + name)
    return many(old), many(new)


def _answers(twin: Any, name: str, cases: list[tuple[list, dict]]) -> list[Any]:
    return [answer for answer, _dirty in twin.same(_each(name), DB, cases).result]


def _failed(row: ExternalOrderLink) -> tuple[str, str]:
    state = (row.triage_state or {}).get("fulfillment") or {}
    return state.get("last_error", ""), state.get("last_error_action", "")


# ---- 보내기 전에 막기 ----


def test_클레임이_걸린_줄이_있으면_막는다(twin) -> None:
    clean = [_link("A1"), _link("A2", claim="EXCHANGE_DONE"), _link("A3", claim="CANCEL_REJECT")]
    asked = [_link("B1"), _link("B2", claim="CANCEL_REQUEST"), _link("B3", claim="RETURN_DONE")]
    scoped = [_link("C1"), _link("C2", claim="EXCHANGE_REQUEST"), _link("C3", claim="RETURN_DONE")]
    empty = _link("D1", raw={})
    options = {"action": "dispatch", "stamp": STAMP}

    answers = _answers(twin, "_claim_guard", [
        ([DB, clean], options), ([DB, asked], options), ([DB, [empty]], options), ([DB, []], options),
        ([DB, scoped], {**options, "scope": scoped[:1]}), ([DB, scoped], {**options, "scope": []}),
        ([DB, scoped], {"action": "return", "stamp": STAMP, "scope": scoped[1:]}),
    ])

    assert [answer is None for answer in answers] == [True, False, True, True, True, True, False]
    assert all(_failed(row) == (answers[1][1], "dispatch") for row in asked)
    assert [_failed(row)[1] for row in [*clean, *scoped]] == ["", "", "", "", "return", "return"]


def test_수집이_덜_된_줄이_있으면_막는다(twin) -> None:
    fine = [_link("A1", sync="COLLECTED"), _link("A2")]
    broken = [_link("B1"), _link("B2", sync="PENDING_REVIEW"), _link("B3", sync="FAILED"), _link("B4", sync="FAILED")]
    options = {"action": "confirm", "stamp": STAMP}

    answers = _answers(twin, "_broken_collection_guard", [([DB, fine], options), ([DB, broken], options)])

    assert answers[0] is None and "(FAILED, PENDING_REVIEW)" in answers[1][1]
    assert all(_failed(row) == (answers[1][1], "confirm") for row in broken)


def test_우리가_취소한_줄이_있을_때(twin) -> None:
    houses = {
        "없음": [None, {"last_error": "발송 거절", "last_error_action": "dispatch"}, {"last_error_action": "cancel"},
                 {"last_error": "  ", "last_error_action": "cancel"}],
        "일부": [None, PARTIAL, PARTIAL],
        "집": [None, WHOLE],
        "옛 표식": [CANCELED, PARTIAL, None],
        "실패": [None, CANCEL_FAILED, PARTIAL],
        "집과 실패": [WHOLE, CANCEL_FAILED, None],
    }
    links = {name: [_link(f"{name}-{at}", name, state=state) for at, state in enumerate(states)]
             for name, states in houses.items()}

    answers = dict(zip(houses, _answers(twin, "_cancel_guard", [
        ([DB, rows], {"action": "dispatch", "stamp": STAMP}) for rows in links.values()]), strict=True))

    assert answers["없음"] == [] and answers["일부"] == ["일부-1", "일부-2"]
    assert "1건" in answers["집"][1] and "2건" in answers["옛 표식"][1]
    assert "취소가 실패한" in answers["실패"][1] and "취소한 주문" in answers["집과 실패"][1]
    # 취소가 실패했다는 기록을 덮으면 다음에 누를 때 막을 근거가 없어진다.
    assert _failed(links["실패"][1]) == _failed(links["집과 실패"][1]) == ("취소 거절", "cancel")
    assert _failed(links["실패"][0])[1] == "dispatch"


def test_실패를_적는다(twin) -> None:
    rows = {"A1": _link("A1", state={"place_confirmed_at": "x", "last_error": "옛 글"}), "A2": _link("A2"),
            "A3": _link("A3", triage=["깨진 값"]), "A4": _link("A4", triage={"fulfillment": None, "return": {"b": 1}})}

    twin.same(OLD + "_mark_failures", rows, {"A1": "거절", "A3": "거절", "A4": "거절", "없는 번호": "거절"},
              action="cancel", stamp=STAMP)

    assert [_failed(row) for row in rows.values()] == [("거절", "cancel"), ("", ""), ("거절", "cancel"), ("거절", "cancel")]
    assert rows["A1"].triage_state["dock"] == {"a": 1} and rows["A4"].triage_state["return"] == {"b": 1}


# ---- 네이버 답 가르기 ----

LONG = "가" * 600
NAMELESS = {"message": "번호 없는 거절"}
REPLIES: dict[str, tuple[Any, list[str]]] = {
    "모두 받음": ({"data": {"successProductOrderIds": ["1", "2"], "failProductOrderInfos": []}}, []),
    "숫자 번호로 받음": ({"data": {"successProductOrderIds": [1, 2, None, 0]}}, []),
    "일부만 받음": ({"data": {"successProductOrderIds": ["2"], "failProductOrderInfos": [
        {"productOrderId": "1", "message": "거절", "failMessage": "둘째", "reason": "셋째"}]}}, ["1"]),
    "모두 거절": ({"data": {"successProductOrderIds": [], "failProductOrderInfos": [
        {"productOrderId": 2, "failMessage": "둘째", "reason": "셋째"}, {"productOrderId": " 1 ", "reason": "셋째"}]}},
        ["2", "1"]),
    "까닭 없는 거절": ({"failProductOrderInfos": [{"productOrderId": "1"}, "깨진 줄", None]}, ["1"]),
    "긴 까닭": ({"failProductOrderInfos": [{"productOrderId": "1", "message": LONG}]}, ["1"]),
    "보내지 않은 번호의 거절": ({"failProductOrderInfos": [{"productOrderId": "9", "message": "거절"}]}, ["9"]),
    "성공 목록에 없음": ({"data": {"successProductOrderIds": ["1"]}}, ["2"]),
    "빈 성공 목록": ({"data": {"successProductOrderIds": []}}, ["1", "2"]),
    "성공 목록에 없고 번호 없는 거절": ({"data": {"successProductOrderIds": ["1"], "failProductOrderInfos": [
        NAMELESS, {"productOrderId": " ", "message": LONG}]}}, ["2"]),
    "다른 이름의 성공 목록": ({"data": {"successProductOrderInfos": [{"productOrderId": "1"}, "깨진 줄", {}]}}, ["2"]),
    "성공 목록이 둘": ({"data": {"successProductOrderIds": ["1"], "successProductOrderInfos": [
        {"productOrderId": "2"}]}}, ["2"]),
    "성공 목록이 글자": ({"data": {"successProductOrderIds": "1"}}, []),
    "다른 이름의 성공 목록이 글자": ({"data": {"successProductOrderInfos": "1"}}, []),
    "번호 없는 거절만": ({"data": {"failProductOrderInfos": [NAMELESS, {"message": LONG}]}}, ["1", "2"]),
    "번호 있는 거절과 없는 거절": ({"data": {"failProductOrderInfos": [
        NAMELESS, {"productOrderId": "2", "message": "거절"}]}}, ["2", "1"]),
    "모르는 모양": ({"timestamp": "x", "data": {"z": 1, "a": 2, **{f"k{at:02}": at for at in range(25)}}}, []),
    "data 가 목록": ({"data": [1], "successProductOrderIds": ["1"]}, ["2"]),
    "빈 몸": ({}, []),
    "몸이 없음": (None, []),
    "몸이 목록": ([{"productOrderId": "1"}], []),
}


@pytest.mark.parametrize("name", REPLIES)
def test_네이버_답을_가른다(name, caplog) -> None:
    payload, refused = REPLIES[name]
    with caplog.at_level(logging.INFO):
        done, failures = same_answer(OLD + "_split_result", payload, ["1", "2"]).result

    assert list(failures) == refused and done == [pid for pid in ("1", "2") if pid not in refused]
    said = [record.getMessage() for record in caplog.records if record.name.startswith("foms.")]
    # 여러 건을 보냈는데 모르는 모양으로 답이 오면 양쪽이 같은 경고를 한 번씩 남긴다.
    assert len(said) == (0 if refused or name.startswith(("모두", "숫자")) else 2) and len(set(said)) <= 1


@pytest.mark.parametrize("name", REPLIES)
def test_아는_번호를_함께_주고_답을_가른다(name) -> None:
    for known in ({"1", "2"}, {"1", "2", "9"}):
        done, failures = same_answer(OLD + "_split_result", REPLIES[name][0], ["1", "2"], known=known).result
        assert set(failures) <= known and not set(done) & set(failures)


def test_모르는_번호의_거절은_번호_없는_거절처럼_센다() -> None:
    said = {"data": {"failProductOrderInfos": [{"productOrderId": "9", "message": "거절"}]}}
    done, failures = same_answer(OLD + "_split_result", said, ["1", "2"], known={"1", "2"}).result
    assert done == [] and list(failures) == ["1", "2"]
    assert all("우리 주문에 없는 번호입니다: 거절" in why for why in failures.values())


def test_한_건짜리_답은_모양을_몰라도_조용하다(caplog) -> None:
    ids = ["1"]
    assert same_answer(OLD + "_split_result", {"data": {}}, ids).result == (["1"], {})
    assert not [record for record in caplog.records if "모양 미상" in record.getMessage()]


# ---- 한 집 묶기 ----


def test_같은_집만_묶는다(twin) -> None:
    first = _link("A1")
    rows = [_link("A2", goods="추가구성상품"), _link("A3", home=ELSEWHERE), first,
            _link("A4", "N-2"), _link("A5", channel="OTHER"), _link("B1", ""), _link("B2", None),
            _link("C1", "N-3", raw={}), _link("C2", "N-3", raw={}), _link("D1", " N-1 ")]
    cases = [([DB, row.id], {}) for row in rows] + [([DB, 999999], {})]

    answers = _answers(twin, "_links_of_group", cases)

    assert answers[:6] == [["A1", "A2"], ["A3"], ["A1", "A2"], ["A4"], answers[4], ["B1"]]
    assert answers[4][0] == answers[-1][0] == "FulfillmentError" and "999999" in answers[-1][1]
    assert answers[6:9] == [["B2"], ["C1"], ["C2"]]
    assert _answers(twin, "links_of_group", cases) == answers


def test_집_열쇠를_만든다(twin, caplog) -> None:
    rows = [_link("A1"), _link("A2", home=ELSEWHERE), _link("A3", raw={}), _link("A4", raw=["깨진 값"])]
    half = _link("A5", home={"baseAddress": HOME["baseAddress"]})
    assert twin.same(OLD + "household_key", half).result[0] == "N-1", "열쇠의 한 칸이 비어도 집은 묶인다"
    keys = [twin.same(OLD + "household_key", row).result for row in rows]
    assert keys[0][0] == "N-1" and keys[0] != keys[1]
    assert keys[2] == ("__ungrouped__", str(rows[2].id), "") and keys[3][0] == "__ungrouped__"

    for error in (ValueError, TypeError, AttributeError, KeyError):
        def broken(_detail: Any, error: type[Exception] = error) -> None:
            raise error("깨짐")

        twin.swap("mapping:group_key", broken)
        assert twin.same(OLD + "household_key", rows[0]).result == ("__ungrouped__", str(rows[0].id), "")
    assert sum("집 키 계산 실패" in record.getMessage() for record in caplog.records) == 8


def test_줄마다_남은_일과_부를_차례가_같다(twin) -> None:
    sent = "2026-09-13T09:30:00.0+09:00"
    rows = [
        _link("A1", goods="추가구성상품"), _link("A2", place=" ok "), _link("A3", place="NOT_YET", goods=None),
        _link("A4", state={"place_confirmed_at": "x"}, goods=" "), _link("A5", state={"dispatched_at": "x"}),
        _link("A6", sent=sent, goods="추가구성상품"), _link("A7", sent="  "), _link("A8", raw={}),
        _link("A9", triage={"fulfillment": "깨진 값", "cancel": ["깨진 값"]}), _link("A10", triage={"cancel": {"a": 1}}),
    ]
    found = {name: _answers(twin, name, [([row], {}) for row in rows]) for name in (
        "is_place_pending", "is_dispatch_pending", "product_class_known", "_is_addon_link", "_naver_dispatched_at",
        "_state", "_cancel_axis_state")}

    assert found["is_place_pending"] == [True, False, True, False, True, True, True, True, True, True]
    assert found["is_dispatch_pending"] == [True] * 4 + [False] * 2 + [True] * 4
    assert found["product_class_known"] == [True, True, False, False, True, True, True, False, True, True]
    assert found["_naver_dispatched_at"][5:7] == [sent, ""] and found["_cancel_axis_state"][8:] == [{}, {"a": 1}]
    assert _answers(twin, "claim_call_order", [([rows[:7]], {})])[0][:2] == ["A1", "A6"]
    assert _answers(twin, "dispatch_call_order", [([rows[:7]], {})])[0] == ["A2", "A3", "A4", "A5", "A7", "A1", "A6"]


def test_진행_중인_교환이_있는지(twin) -> None:
    rows = [_link("A1"), _link("A2", claim="EXCHANGE_REQUEST"), _link("A3", claim="EXCHANGE_DONE"),
            _link("A4", claim="COLLECTING", kind="EXCHANGE"), _link("A5", claim="RETURN_REQUEST"),
            _link("A6", claim="EXCHANGE_REJECT")]
    houses = [[], *[[row] for row in rows], [rows[0], rows[4], rows[2], rows[1]]]

    assert _answers(twin, "household_exchange_in_flight", [([house], {}) for house in houses]) == [
        False, False, True, False, True, False, False, True]


def test_클레임과_처리_상태로_할_수_있는_일을_가른다(twin) -> None:
    claims = [{}, *[{"claim": f"{kind}_{state}"} for kind in ("CANCEL", "RETURN", "EXCHANGE")
                    for state in ("REQUEST", "DONE", "REJECT")], {"claim": "COLLECTING", "kind": "RETURN"}]
    marks = [None, {"fulfillment": CANCELED}, {"fulfillment": PARTIAL}, {"fulfillment": {"dispatched_at": "x"}},
             {"return": {"requested_at": "2026-09-14T01:00:00"}}]
    rows = [_link(f"A{one}-{two}", triage=mark, **claim)
            for one, claim in enumerate(claims) for two, mark in enumerate(marks)]
    rows.append(_link("SENT", sent="2026-09-13T09:30:00.0+09:00"))
    one_each = [([row], {}) for row in rows]

    for name in ("is_return_pending", "return_sendable", "cancel_sendable", "is_partial_canceled",
                 "is_purchase_decided"):
        answers = _answers(twin, name, one_each)
        assert name == "is_purchase_decided" or {True, False} == set(answers), name
    assert _answers(twin, "claim_blocked_rows", [([rows], {})])[0]
    inside = frozenset({"A0-0"})
    covered = _answers(twin, "addon_return_covered", [([row, inside], {}) for row in rows])
    assert covered[0] is True and covered[-1] is False


# ---- 처리 상태 적기 ----


@pytest.mark.parametrize("name", ["_write_state", "_write_cancel_axis_state"])
def test_다른_칸은_두고_제_칸만_고친다(twin, name) -> None:
    key = "fulfillment" if name == "_write_state" else "cancel"
    kept = {"dock": {"a": 1}}
    for at, triage in enumerate([None, kept, {**kept, key: None}, {key: {"old": 1, "new": 0}, **kept}]):
        row = _link(f"A{at}", triage=triage)
        twin.same(OLD + name, row, {"new": 2, "more": ""})
        assert row.triage_state[key]["new"] == 2 and ("dock" in row.triage_state) == (triage is not None)
    assert row.triage_state[key] == {"old": 1, "new": 2, "more": ""}


def test_발송_시각을_적는_모양() -> None:
    kst = dt.timezone(dt.timedelta(hours=9))
    for now, text in [(dt.datetime(2026, 9, 14, 15, 0, 1, 7999), "2026-09-15T00:00:01.007+09:00"),
                      (dt.datetime(2026, 9, 15, 0, 0, tzinfo=kst), "2026-09-15T00:00:00.000+09:00"),
                      (dt.datetime(2026, 9, 14, 15, 0, tzinfo=dt.timezone.utc), "2026-09-15T00:00:00.000+09:00")]:
        assert same_answer(OLD + "_dispatch_timestamp", now).result == text
    for value, text in [("2026-09-13T15:30:00.0Z", "2026-09-14 00:30"), ("읽지 못할 글", "읽지 못할 글"), ("", "")]:
        assert same_answer(OLD + "_naver_dispatched_text", value).result == text
