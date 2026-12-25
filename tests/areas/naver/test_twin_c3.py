"""네이버 주문 모으기 · 지난 기간 다시 훑기 · 어디까지 모았는지 적기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
import datetime as dt
from collections.abc import Callable
from typing import Any

import pytest
import requests

from db import db_session
from models import ExternalOrderLink, SystemSetting, User
from tests.areas.naver.samples import link, order, runner, snapshot
from tests.support.naver_twin import CLIENT, DB, NOW, fresh, pair, same_answer

KST = dt.timezone(dt.timedelta(hours=9))
HERE = NOW.astimezone(KST)
YESTERDAY = HERE - dt.timedelta(days=1)
MARK = "naver_sync_watermark"
PAST = "naver_backfill_state"
CUT = requests.ConnectionError("끊김")
FEED, TOKEN = "last-changed-statuses", "/oauth2/token"


def _ago(hours: float) -> str:
    return (HERE - dt.timedelta(hours=hours)).isoformat()


def _setting(key: str) -> SystemSetting | None:
    db_session.expire_all()
    return db_session.get(SystemSetting, key)


def _save(key: str, value: Any, version: int = 3) -> None:
    db_session.add(SystemSetting(setting_key=key, setting_value=value, version=version))
    db_session.commit()


def _rows() -> dict[str, ExternalOrderLink]:
    db_session.expire_all()
    return {row.external_id: row for row in db_session.query(ExternalOrderLink)}


def _full(item: str, state: str | None = None, status: str = "PAYED", **more: Any) -> dict[str, Any]:
    """주문으로 옮길 수 있게 칸을 채운 상세."""
    raw = snapshot(state, f"N-{item}", item)
    raw["order"].update(orderDate="2026-09-14T10:00:00.000+09:00", paymentDate="2026-09-14T10:05:00.000+09:00")
    raw["productOrder"].update(quantity=1, placeOrderStatus="OK", productOrderStatus=status, **more)
    return raw


def _lacking(item: str) -> dict[str, Any]:
    """주소가 없어 주문으로 옮길 수 없는 상세."""
    raw = _full(item)
    raw["productOrder"]["shippingAddress"].pop("baseAddress")
    return raw


def _event(item: Any, status: Any = "PAYED") -> dict[str, Any]:
    return {"productOrderId": item, "productOrderStatus": status}


def _shop(pages: list[Any], details: dict[str, Any] | Exception | None = None) -> Callable[..., Any]:
    """네이버 노릇. 바뀐 목록은 부를 때마다 다음 쪽을, 상세는 물어본 번호만 준다. 쪽이 떨어지면 빈 답을 준다."""
    asked: list[Any] = []

    def answer(_method: str, path: str, sent: Any) -> Any:
        if path.endswith(TOKEN):
            return None
        if FEED in path:
            # 옛것과 새것이 이 함수를 함께 쓴다. 보낸 구간으로 몇 번째 쪽인지 가린다.
            key = repr(sent)
            if key in asked:
                asked[:] = []
            asked.append(key)
            page = pages[len(asked) - 1] if len(asked) <= len(pages) else []
            return {"data": {"lastChangeStatuses": page}} if isinstance(page, list) else page
        if isinstance(details, Exception):
            return details
        text = repr(sent)
        return {"data": [copy.deepcopy(one) for item, one in (details or {}).items() if f"'{item}'" in text]}
    return answer


# ── 한 바퀴 모으기 ────────────────────────────────────────────────────────────

def test_first_run_looks_back_one_day(twin):
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE,
                     wire=_shop([[_event("A1"), _event("A2")]], {"A1": _full("A1"), "A2": _full("A2")}))
    assert seen.result["collected"] == 2 and len(seen.result["link_ids"]) == 2
    assert seen.result["window"] == {"from": _ago(24), "to": _ago(1 / 60)}
    state = _setting(MARK)
    assert state.setting_value["last_success_to"] == _ago(1 / 60)
    assert state.setting_value["last_run_at"] == HERE.isoformat()
    assert state.description and state.version == 1
    made = _rows()["A1"]
    assert (made.sync_status, made.external_order_no, made.reviewed_at) == ("COLLECTED", "N-A1", None)
    assert made.raw_snapshot == _full("A1") and made.place_order_status == "OK"
    assert made.recipient_phone_digits and made.orderer_phone_digits and made.recipient_name and made.group_key


def test_run_starts_from_the_watermark(twin):
    _save(MARK, {"last_success_to": _ago(3), "last_error": "지난 오류", "낯선 칸": 1})
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop([[]]))
    assert seen.result["window"]["from"] == _ago(3) and seen.result["changed"] == 0
    state = _setting(MARK)
    assert state.setting_value["last_success_to"] == _ago(1 / 60) and state.version == 4
    assert state.setting_value["last_error"] is None and state.setting_value["낯선 칸"] == 1
    assert state.setting_value["last_summary"]["created"] == 0


@pytest.mark.parametrize("hours", [0, 1 / 60, -5])
def test_nothing_to_look_at(twin, hours):
    _save(MARK, {"last_success_to": _ago(hours)})
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE)
    assert seen.result["note"] and not seen.wire
    assert _setting(MARK).version == 3


def test_new_known_and_changed_orders_together(twin):
    ours = order()
    link(None, "K1", 1)
    link(None, "K2", 1)
    link(ours, "K3", 1)
    db_session.commit()
    feed = [_event("P-K1-1"), _event("P-K2-1", "DELIVERING"), _event("P-K3-1", "CANCELED"), _event("P-K2-1", "delivering"),
            _event("B1"), _event("B2", "DELIVERED"), _event("B3", None), _event("B4", "CANCELED"), _event("B4"),
            _event("B4", "CANCELED"), _event(""), _event(None)]
    details = {name: _full(name) for name in ["B1", "B4"]}
    details |= {"B2": _full("B2", status="DELIVERED"), "B3": _full("B3"), "P-K1-1": _full("P-K1-1"),
                "P-K2-1": _full("P-K2-1", status="DELIVERING"), "P-K3-1": _full("P-K3-1", "CANCEL_DONE", "CANCELED")}
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop([feed], details))
    result = seen.result
    assert (result["collected"], result["quiet_collected"], result["skipped"]) == (4, 2, 1)
    assert result["dropped_by_status"] == {"DELIVERING": 1, "CANCELED": 1}
    assert result["claims_refreshed"] == 3 and result["claims_flagged"] == 1
    rows = _rows()
    assert rows["B1"].reviewed_at is None and rows["B4"].reviewed_at is None and rows["B1"].triage_state is None
    assert rows["B2"].reviewed_at and "sweep_unknown" in rows["B2"].triage_state
    assert rows["P-K3-1"].raw_snapshot["productOrder"]["claimStatus"] == "CANCEL_DONE"


def test_one_bad_detail_does_not_stop_the_rest(twin):
    nameless = _full("C2")
    nameless["productOrder"]["productOrderId"] = ""
    twice = _full("C1")
    details = {"C1": _full("C1"), "C2": nameless, "C3": _lacking("C3"), "C4": twice, "C5": _full("C5")}
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop([[_event(name) for name in details]], details))
    result = seen.result
    assert (result["collected"], result["pending_review"], result["skipped"], len(result["errors"])) == (2, 1, 1, 1)
    rows = _rows()
    assert set(rows) == {"C1", "C3", "C5"}
    assert rows["C3"].sync_status == "PENDING_REVIEW" and "address" in rows["C3"].failure_reason
    assert rows["C3"].group_key and rows["C3"].recipient_phone_digits and rows["C3"].external_order_no == "N-C3"
    assert _setting(MARK).setting_value["last_success_to"] == _ago(1 / 60)


@pytest.mark.parametrize(("pages", "details", "error"), [
    ([(400, "잘못")], None, "NaverCommerceHTTPError"),
    ([(200, "깨진 답")], None, "NaverCommerceError"),
    ([CUT], None, "NaverCommerceError"),
    ([[_event("D1")]], CUT, "NaverCommerceError"),
], ids=["거절", "깨진 답", "목록에서 끊김", "상세에서 끊김"])
@pytest.mark.parametrize("before", [None, {"last_success_to": "2026-09-15T09:00:00+09:00", "last_summary": {"changed": 7}}],
                         ids=["처음", "모은 적 있음"])
def test_failure_keeps_the_watermark(twin, pages, details, error, before):
    if before:
        _save(MARK, before)
    twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop(pages * 9, details), error=error)
    state = _setting(MARK).setting_value
    assert state.get("last_success_to") == (before or {}).get("last_success_to")
    assert state["last_error"] and state["last_run_at"] == HERE.isoformat() and not _rows()


def test_failure_midway_undoes_what_was_changed(twin):
    link(None, "E1", 1)
    db_session.commit()
    _save(MARK, {"last_success_to": _ago(3)})
    calls: list[int] = []

    def answer(_method: str, path: str, sent: Any) -> Any:
        if path.endswith(TOKEN):
            return None
        if FEED in path:
            return {"data": {"lastChangeStatuses": [_event("P-E1-1", "CANCELED"), _event("E2")]}}
        calls.append(1)
        if "'E2'" in repr(sent):
            return 400, "잘못"
        return {"data": [_full("P-E1-1", "CANCEL_DONE", "CANCELED")]}
    twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=answer, error="NaverCommerceHTTPError")
    assert len(calls) == 4
    rows = _rows()
    assert set(rows) == {"P-E1-1"} and rows["P-E1-1"].raw_snapshot["productOrder"].get("claimStatus") is None
    assert _setting(MARK).setting_value["last_success_to"] == _ago(3)


def test_many_pages_and_days(twin):
    _save(MARK, {"last_success_to": _ago(50)})
    pages = [
        {"data": {"lastChangeStatuses": [_event("F1")], "more": {"moreFrom": "2026-09-13T12:00:00.000+09:00", "moreSequence": "7"}}},
        [_event("F2")], [_event("F3")], [_event("F1", "DELIVERING")]]
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE,
                     wire=_shop(pages, {name: _full(name) for name in ["F1", "F2", "F3"]}))
    assert seen.result["changed"] == 4 and seen.result["collected"] == 3
    assert set(_rows()) == {"F1", "F2", "F3"}


@pytest.mark.parametrize("feed", [[], [_event("G1")]])
def test_dry_run_leaves_nothing(twin, feed):
    link(None, "G2", 1)
    db_session.commit()
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, dry_run=True,
                     wire=_shop([feed + [_event("P-G2-1", "CANCELED")]], {"G1": _full("G1")}))
    assert seen.result["dry_run"] is True and seen.result["fetched"] == len(feed)
    assert _setting(MARK) is None and set(_rows()) == {"P-G2-1"}


def test_run_without_client_or_time(twin):
    seen = twin.same("ingest:run_sweep", DB, wire=_shop([[_event("H1")]], {"H1": _full("H1")}))
    assert seen.result["collected"] == 1


def test_expiry_alert_answer_is_reported(twin):
    db_session.add(User(username="bogi", password="x", name="보기관리", role="ADMIN", is_active=True))
    db_session.commit()
    twin.watch("app_expiry:check_and_notify", 7)
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop([[_event("I1")]], {"I1": _full("I1")}))
    assert seen.result["expiry_alert"] == 7


def test_broken_expiry_alert_keeps_the_orders(twin):
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("알림 고장")
    twin.swap("app_expiry:check_and_notify", broken)
    seen = twin.same("ingest:run_sweep", DB, client=CLIENT, now=HERE, wire=_shop([[_event("I1")]], {"I1": _full("I1")}))
    assert seen.result["expiry_alert"] is None and set(_rows()) == {"I1"}
    assert _setting(MARK).setting_value["last_success_to"] == _ago(1 / 60)


@pytest.mark.parametrize("options", [
    {}, {"collect_all": True}, {"mark_reviewed": True}, {"collect_all": True, "mark_reviewed": True, "notify_claims": False},
    {"notify_claims": False}, {"dry_run": True}, {"now": NOW.replace(tzinfo=None)},
], ids=str)
def test_one_window(twin, options):
    db_session.add(User(username="bogi", password="x", name="보기관리", role="ADMIN", is_active=True))
    link(order(), "J1", 1)
    db_session.commit()
    feed = [_event("P-J1-1", "CANCELED"), _event("J2"), _event("J3", "DELIVERED"), _event("J4")]
    details = {"P-J1-1": _full("P-J1-1", "CANCEL_REQUEST"), "J2": _full("J2"), "J3": _full("J3"), "J4": _lacking("J4")}
    seen = twin.same("ingest:sync_naver_orders", DB, client=CLIENT, start=HERE - dt.timedelta(hours=5), end=HERE,
                     wire=_shop([feed], details), **options)
    if options.get("dry_run"):
        assert seen.result.fetched == 3 and len(_rows()) == 1
        return
    everything = bool(options.get("collect_all"))
    assert seen.result.collected == 2 and seen.result.quiet_collected == (0 if everything else 1)
    assert seen.result.skipped == (1 if everything else 0) and seen.result.pending_review == 1
    assert bool(seen.result.claims_notified) is (options.get("notify_claims") is not False)
    assert bool(_rows()["J2"].reviewed_at) is bool(options.get("mark_reviewed"))


# ── 한 건 보관 ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("options", [{}, {"reviewed": True}, {"reviewed": True, "reviewed_reason": "sweep_unknown"},
                                     {"reviewed_reason": "sweep_unknown"}], ids=str)
@pytest.mark.parametrize(("detail", "answer"), [(_full("L1"), "collected"), (_lacking("L1"), "pending_review"),
                                                (_full("P-L0-1"), "skipped")], ids=["보관", "보류", "이미 있음"])
def test_one_detail(twin, detail, answer, options):
    link(None, "L0", 1)
    db_session.commit()
    seen = twin.same("ingest:ingest_detail", DB, detail, today="2026-09-15", **options)
    assert seen.result == answer
    if answer == "collected":
        assert bool(_rows()["L1"].reviewed_at) is bool(options.get("reviewed"))


@pytest.mark.parametrize("detail", [{}, {"productOrder": {}}, {"productOrder": {"productOrderId": " "}}])
def test_detail_without_number(twin, detail):
    twin.same("ingest:ingest_detail", DB, detail, today="2026-09-15", error="NaverMappingError")


def _long() -> dict[str, Any]:
    raw = _full("M1")
    raw["productOrder"]["placeOrderStatus"] = "가" * 30
    raw["productOrder"]["shippingAddress"].update(name="나" * 100, tel1="0" * 30)
    raw["order"].update(ordererTel="1" * 30)
    return raw


def test_columns_copied_from_the_original():
    raws: list[Any] = [None, "글자", [], {}, {"order": {}}, {"productOrder": None}, {"productOrder": "깨짐"}, _full("M1"),
                       _lacking("M1"), _long(), {"order": [1], "productOrder": {"productOrderId": "9"}},
                       _full("M1", shippingAddress=None), _full("M1", shippingAddress="깨짐"), _full("M1", totalPaymentAmount=None)]
    for name in ["_place_status_value", "_match_key_values", "_group_key_value", "_safe_unwrap"]:
        old_new = runner(f"ingest:{name}", [lambda function, _none, raw=raw: function(copy.deepcopy(raw)) for raw in raws])
        same_answer(old_new, None)


def test_long_values_are_cut(twin):
    twin.same("ingest:ingest_detail", DB, _long(), today="2026-09-15")
    made = _rows()["M1"]
    assert (len(made.place_order_status), len(made.recipient_name)) == (20, 80)
    assert len(made.recipient_phone_digits) == 20 and len(made.orderer_phone_digits) == 20


def test_pending_reason_is_cut(twin):
    twin.same("ingest:_record_pending", DB, external_id="M2", detail={"깨짐": 1}, reason="가" * 3000)
    made = _rows()["M2"]
    assert len(made.failure_reason) == 2000 and made.external_order_no is None and made.sync_status == "PENDING_REVIEW"


def test_pending_row_is_readable_before_the_commit(twin):
    def keep(function: Callable, session: Any) -> int:
        function(session, external_id="M3", detail=_lacking("M3"), reason="주소 없음")
        return session.query(ExternalOrderLink).filter_by(external_id="M3").count()
    assert twin.same(runner("ingest:_record_pending", [keep]), DB).result == [1]


def test_sorting_the_changed_list():
    feeds: list[Any] = [None, [], ["깨진 줄", None, 3, {}], [_event("A", "payed"), _event("A", "CANCELED")],
                        [_event("A", "CANCELED"), _event("A", "PAYED"), _event("B", ""), _event(7, None), _event("C", "CANCELED")]]
    same_answer(runner("ingest:_feed_status_map", [lambda function, _none, feed=feed: function(feed) for feed in feeds]), None)
    folded = {"A": "PAYED", "B": "CANCELED", "C": "UNKNOWN", "D": "CANCELED", "E": "PAYED"}
    seen = same_answer(runner("ingest:_partition_feed", [
        lambda function, _none, everything=everything: [sorted(part) if isinstance(part, set) else part for part in
                                                        function(folded, {"A", "B", "D"}, collect_all=everything)]
        for everything in (False, True)]), None)
    assert seen.result[0] == [["A", "C", "E"], ["C"], {"CANCELED": 2}]


def test_known_numbers(twin):
    link(None, "O1", 1)
    other = link(None, "O2", 1)
    other.channel = "OTHER"
    db_session.commit()
    seen = twin.same(runner("ingest:existing_external_ids", [
        lambda function, session: sorted(function(session, [])),
        lambda function, session: sorted(function(session, ["P-O1-1", "P-O2-1", "없음"]))]), DB)
    assert seen.result == [[], ["P-O1-1"]]


# ── 지난 기간 다시 훑기 ───────────────────────────────────────────────────────

def _days(count: float) -> dict[str, Any]:
    return {"start": HERE - dt.timedelta(days=count), "end": HERE}


def test_backfill_goes_window_by_window(twin):
    link(order(), "Q0", 1)
    _save(MARK, {"last_success_to": _ago(3)})
    details = {"Q1": _full("Q1", status="PURCHASE_DECIDED"), "Q2": _lacking("Q2"), "Q3": _full("Q3"),
               "P-Q0-1": _full("P-Q0-1", "CANCEL_DONE", "CANCELED")}
    nameless = _full("Q4")
    nameless["productOrder"]["productOrderId"] = ""
    details["Q4"] = nameless
    seen = twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, sleep=fresh(lambda side: lambda seconds: side.seen.order.append(f"쉼 {seconds}")),
                     **_days(2.5), wire=_shop([[_event("Q1", "PURCHASE_DECIDED"), _event("P-Q0-1", "CANCELED")],
                                               [_event("Q2"), _event("Q4"), _event("Q1")], [_event("Q3")]], details))
    result = seen.result
    assert (result["windows"], result["changed"], result["candidates"], result["fetched"]) == (3, 6, 6, 4)
    assert (result["collected"], result["skipped"], result["pending_review"], len(result["errors"])) == (2, 2, 1, 1)
    assert (result["claims_refreshed"], result["claims_flagged"]) == (2, 1)
    assert result["done_through"] == HERE.isoformat() and "failed" not in result
    assert seen.order.count("쉼 0.5") == 2
    state = _setting(PAST)
    assert state.setting_value["running"] is False and state.setting_value["rev"] == 5 and state.version == 5
    assert state.setting_value["finished_at"] == HERE.isoformat() and state.description
    assert _setting(MARK).setting_value == {"last_success_to": _ago(3)} and _setting(MARK).version == 3
    assert "backfill" in _rows()["Q1"].triage_state


@pytest.mark.parametrize("broken", [0, 1, 2])
def test_backfill_stops_at_the_broken_window(twin, broken):
    _save(PAST, {"rev": 4, "last_error": "지난 오류", "finished_at": "지난번", "낯선 칸": 1})
    pages: list[Any] = [[_event("R0")], [_event("R1")], [_event("R2")]]
    pages[broken] = (400, "잘못" * 1500)
    seen = twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, sleep=lambda _seconds: None, **_days(3),
                     wire=_shop(pages, {name: _full(name) for name in ["R0", "R1", "R2"]}))
    assert seen.result["failed"] and seen.result["windows"] == broken and len(seen.result["errors"]) == 1
    assert set(_rows()) == {f"R{number}" for number in range(broken)}
    state = _setting(PAST).setting_value
    assert state["last_error"] and state["running"] is False and state["낯선 칸"] == 1 and state["rev"] == 6 + broken
    assert (state["done_through"] is None) is (broken == 0)


def test_backfill_failure_text_is_cut(twin):
    def broken(*_args: Any, **_kwargs: Any) -> None:
        raise RuntimeError("가" * 3000)
    twin.swap("ingest:sync_naver_orders", broken)
    seen = twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, **_days(1))
    assert len(seen.result["failed"]) == 3000 and len(_setting(PAST).setting_value["last_error"]) == 2000


def test_backfill_shows_it_is_running_between_windows(twin):
    states: list[Any] = []

    def look(_seconds: float) -> None:
        states.append(copy.deepcopy(_setting(PAST).setting_value))
    twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, sleep=look, **_days(2), wire=_shop([[], []]))
    assert len(states) == 4 and states[:2] == states[2:]
    assert states[0]["running"] is True and states[0]["done_through"] == _ago(24 + 1 / 60) and "finished_at" not in states[0]


def test_backfill_notes_a_rehearsal_before_it_starts(twin):
    notes: list[bool] = []

    def look(*_args: Any, **_kwargs: Any) -> None:
        notes.append(_setting(PAST).setting_value["dry_run"])
        raise RuntimeError("고장")
    twin.swap("ingest:sync_naver_orders", look)
    twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, dry_run=True, **_days(1))
    assert notes == [True, True]


@pytest.mark.parametrize("options", [{"dry_run": True}, {"now": None, "client": None}, {"now": HERE.replace(tzinfo=None)},
                                     {"now": HERE + dt.timedelta(days=1)}], ids=str)
def test_backfill_options(twin, options):
    given = {"client": CLIENT, "now": HERE, **options}
    seen = twin.same("backfill:run_backfill", DB, start=(HERE - dt.timedelta(hours=9)).replace(tzinfo=None),
                     end=HERE - dt.timedelta(hours=1), wire=_shop([[_event("S1")]], {"S1": _full("S1")}), **given)
    assert seen.result["fetched"] == 1 and _setting(PAST).setting_value["dry_run"] is bool(options.get("dry_run"))
    assert bool(_rows()) is not bool(options.get("dry_run"))


@pytest.mark.parametrize(("start", "end"), [(0, 0), (1, 2), (3, -1), (90.01, 0)])
def test_backfill_refuses_a_wrong_range(twin, start, end):
    seen = twin.same("backfill:run_backfill", DB, client=CLIENT, now=HERE, start=HERE - dt.timedelta(days=start),
                     end=HERE - dt.timedelta(days=end), error="BackfillRangeError")
    assert not seen.wire and _setting(PAST) is None


def test_longest_range_is_allowed():
    seen = same_answer("backfill:validate_range", HERE - dt.timedelta(days=90), HERE, now=HERE)
    assert seen.result == (HERE - dt.timedelta(days=90), HERE)


@pytest.mark.parametrize("value", [None, {}, {"requested_from": "2026-09-01"}, {"requested_from": None}, [], "글자"], ids=str)
def test_where_the_last_backfill_started(twin, value):
    if value is not None:
        _save(PAST, value)
    twin.same(runner("backfill:read_window_start", [lambda function, session: function(session)]), DB)
    twin.same(runner("backfill:read_state", [lambda function, session: function(session)]), DB)


# ── 어디까지 모았는지 ─────────────────────────────────────────────────────────

VALUES = [None, {}, [], "글자", {"last_success_to": None}, {"last_success_to": ""}, {"last_success_to": "깨진 값"},
          {"last_success_to": 7}, {"last_success_to": "2026-09-15T09:00:00"}, {"last_success_to": "2026-09-15T00:00:00+00:00"},
          {"last_success_to": "2026-09-15T09:00:00+09:00", "last_summary": {"changed": 1}, "last_error": "지난 오류"}]


@pytest.mark.parametrize("value", VALUES, ids=str)
def test_window_from_every_saved_value(twin, value):
    if value is not None:
        _save(MARK, value)
    for name in ["read_state", "read_watermark"]:
        twin.same(runner(f"watermark:{name}", [lambda function, session: function(session)]), DB)
    seen = twin.same(runner("watermark:resolve_window", [
        lambda function, session: function(session, now=HERE),
        lambda function, session: function(session, now=HERE.replace(tzinfo=None)),
        lambda function, session: function(session, now=NOW, lookback=dt.timedelta(hours=2))]), DB)
    assert seen.result[0][1] == HERE - dt.timedelta(minutes=1)


@pytest.mark.parametrize("value", VALUES, ids=str)
@pytest.mark.parametrize("options", [
    {"success_to": HERE}, {"success_to": HERE.replace(tzinfo=None), "summary": {"changed": 2}, "now": HERE},
    {"success_to": dt.datetime(2026, 9, 15, 9, tzinfo=KST), "summary": {}},
    {"success_to": dt.datetime(2026, 9, 15, 8, 59, tzinfo=KST), "now": HERE},
    {"success_to": dt.datetime(2026, 9, 15, 9, 0, 1, tzinfo=KST), "now": YESTERDAY},
    {"success_to": NOW}, {"success_to": dt.datetime(2026, 9, 14, 23, 59, tzinfo=dt.UTC)},
], ids=["지금", "시간대 없음", "같은 때", "뒤로", "조금 앞", "다른 시간대", "다른 시간대로 뒤"])
def test_watermark_only_moves_forward(twin, value, options):
    if value is not None:
        _save(MARK, value)
    twin.same("watermark:advance", DB, **options)
    before = value.get("last_success_to") if isinstance(value, dict) else None
    known = str(before).startswith("2026")
    until = options["success_to"] if options["success_to"].tzinfo else options["success_to"].replace(tzinfo=KST)
    moved = not known or until > dt.datetime(2026, 9, 15, 9, tzinfo=KST)
    row = _setting(MARK)
    assert row.version == (1 if value is None else 4 if moved else 3)
    if moved:
        assert row.setting_value["last_success_to"] == until.isoformat()
        assert row.setting_value["last_run_at"] == options.get("now", HERE).isoformat()


@pytest.mark.parametrize("value", VALUES, ids=str)
@pytest.mark.parametrize("options", [{"error": "고장", "now": YESTERDAY}, {"error": "가" * 3000}], ids=["짧음", "긺"])
def test_failure_note(twin, value, options):
    if value is not None:
        _save(MARK, value)
    twin.same(runner("watermark:record_failure", [lambda function, session: function(session, **options)]), DB)
    state = _setting(MARK).setting_value
    assert state["last_error"] == options["error"][:2000]
    assert state["last_run_at"] == options.get("now", HERE).isoformat()
    assert state.get("last_success_to") == (value.get("last_success_to") if isinstance(value, dict) else None)


def test_two_notes_before_one_commit(twin):
    def both_notes(fail: Callable, forward: Callable) -> Callable:
        def run(session: Any) -> None:
            fail(session, error="고장", now=HERE)
            forward(session, success_to=HERE, now=HERE)
        return run
    fails, forwards = pair("watermark:record_failure"), pair("watermark:advance")
    twin.same((both_notes(fails[0], forwards[0]), both_notes(fails[1], forwards[1])), DB)
    row = _setting(MARK)
    assert row.version == 2 and row.setting_value["last_error"] is None
