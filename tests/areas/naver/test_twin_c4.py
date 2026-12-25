"""취소 · 반품 알림, 한 집 다시 읽기, 모두 다시 읽기의 대상 고르기가 옛 코드와 같은지 견준다."""

from __future__ import annotations

import copy
import datetime as dt
import logging
from collections.abc import Callable
from typing import Any

import pytest

from db import db_session
from models import (
    ExternalOrderLink,
    Notification,
    NotificationUserState,
    Order,
    OrderAssignment,
    SecurityLog,
    User,
)
from tests.areas.naver.samples import link, order, runner, snapshot
from tests.support.naver_twin import CLIENT, DB, NOW, fresh, same_answer

HERE = NOW.replace(tzinfo=None)
STAMP = HERE.isoformat()
LOGGER = "foms.services.integrations.naver_commerce.claim_watch"
ASKED = "NAVER_INGEST_REFRESH_ALL_ENQUEUE"
CANCEL = {"status": "CANCEL_REQUEST", "label": "취소 요청", "reason": "INTENT_CHANGED", "type": "CANCEL", "blocking": True}


def _ago(seconds: float) -> dt.datetime:
    return HERE - dt.timedelta(seconds=seconds)


def _user(name: str, role: str = "STAFF", active: bool = True, session: Any = db_session) -> User:
    made = User(username=name, password="not-a-login", name=f"보기 {name}", role=role, is_active=active)
    session.add(made)
    session.flush()
    return made


def _assign(owner: Order, user: User, domain: str = "SALES", active: bool = True) -> None:
    db_session.add(OrderAssignment(order_id=owner.id, user_id=user.id, domain=domain, source="INITIAL_OWNER", active=active,
                                   assigned_by_user_id=user.id))
    db_session.flush()


def _owned(user: User | None, **more: Any) -> Order:
    made = order(**more)
    if user is not None:
        _assign(made, user)
    return made


def _shop(*details: Any) -> Callable[..., Any]:
    """물어본 상품주문의 상세만 주는 네이버."""
    def answer(_method: str, path: str, sent: Any) -> Any:
        if path.endswith("/oauth2/token"):
            return None
        text = repr(sent)
        return {"data": [copy.deepcopy(one) for one in details if repr(one["productOrder"]["productOrderId"]) in text]}
    return answer


def _raw(order_no: str, item: int, state: str | None, **more: Any) -> dict[str, Any]:
    return snapshot(state, order_no, f"P-{order_no}-{item}", **more)


def _changed(*rows: ExternalOrderLink) -> list[dict[str, Any]]:
    return [{"productOrderId": row.external_id} for row in rows]


def _sync(external_id: str) -> dict[str, Any]:
    db_session.expire_all()
    return db_session.query(ExternalOrderLink).filter_by(external_id=external_id).one().triage_state["claim_sync"]


def _notices() -> list[Notification]:
    db_session.expire_all()
    return db_session.query(Notification).order_by(Notification.id).all()


def _read(twin: Any, rows: list[ExternalOrderLink], *details: Any, **more: Any) -> dict[str, int]:
    """연결 줄을 다시 읽고 센 수를 돌려준다."""
    db_session.commit()
    return twin.same("claim_watch:refresh_claims", DB, client=CLIENT, changed=_changed(*rows), now=HERE,
                     wire=_shop(*details), **more).result


# ── 바뀐 번호 뽑기 ────────────────────────────────────────────────────────────

@pytest.mark.parametrize("entries", [
    None, [], [None, {}, {"productOrderId": None}, {"productOrderId": "  "}],
    [{"productOrderId": " B "}, {"productOrderId": "A"}, {"productOrderId": "B"}, {"productOrderId": 7}],
])
def test_changed_ids(entries):
    seen = same_answer("claim_watch:changed_external_ids", entries)
    assert seen.result == (["B", "A", "7"] if entries and len(entries) == 4 and entries[0] else [])


# ── 누구에게 알리나 ───────────────────────────────────────────────────────────

def _targets(twin: Any, row: ExternalOrderLink) -> tuple[list[int], list[int]]:
    db_session.commit()
    seen = twin.same("claim_watch:_notify_targets", DB, row)
    return seen.result


def test_holder_and_admins_are_both_told(twin):
    admin, holder = _user("boss", "ADMIN"), _user("sales")
    _user("gone", "ADMIN", active=False)
    ids = holder.id, admin.id
    assert _targets(twin, link(_owned(holder), "T1", 1)) == ([ids[0]], [ids[1]])


@pytest.mark.parametrize("name, role, active, domain, working", [
    ("naver_unassigned", "STAFF", True, "SALES", True), ("chief", "ADMIN", True, "SALES", True),
    ("left", "STAFF", False, "SALES", True), ("drawer", "STAFF", True, "DRAWING", True),
    ("former", "STAFF", True, "SALES", False),
], ids=["보류함", "관리자가 담당", "쉬는 계정", "도면 담당", "끝난 담당"])
def test_who_is_not_a_holder(twin, name, role, active, domain, working):
    _user("boss", "ADMIN")
    owner = order()
    _assign(owner, _user(name, role, active), domain, working)
    holders, admins = _targets(twin, link(owner, "T2", 1))
    assert holders == [] and len(admins) == (2 if role == "ADMIN" else 1)


def test_no_order_means_admins_only(twin):
    _user("boss", "ADMIN")
    assert _targets(twin, link(None, "T3", 1))[0] == []


# ── 알림 글 ───────────────────────────────────────────────────────────────────

def _written(twin: Any, rows: list[ExternalOrderLink], claim: dict[str, Any] = CANCEL) -> tuple[str, str]:
    db_session.commit()
    return twin.same("claim_watch:_compose", DB, rows, claim).result


def test_text_for_our_order(twin):
    owner = order()
    number = owner.id
    title, message = _written(twin, [link(owner, "M1", 1), link(owner, "M1", 2), link(owner, "M1", 3)])
    assert title == "네이버 취소 요청 — 김보기 · 실측일 없음"
    assert f"(FOMS 주문 #{number} · 보기 붙박이장 · 상품주문번호 P-M1-1 외 2건)" in message
    assert " · 사유 " in message


@pytest.mark.parametrize("done, label", [(True, "실측 후"), (False, "실측일 없음")])
def test_text_tells_whether_we_measured(twin, done, label):
    owner = order()
    owner.measurement_completed = done
    assert _written(twin, [link(owner, "M2", 1)])[0].endswith(f" · {label}")


def test_order_is_found_past_the_first_link(twin):
    owner = order()
    number = owner.id
    assert f"#{number} " in _written(twin, [link(None, "M3", 1), link(owner, "M3", 2)])[1]


@pytest.mark.parametrize("receiver, buyer, product, ending", [
    ("박받음", "김보기", "가" * 24, "(아직 주문으로 만들지 않은 수집분 · 박받음 · " + "가" * 24 + " · 상품주문번호 P-M4-1) "),
    ("", "김보기", "가" * 25, "· 김보기 · " + "가" * 24 + "… · "), ("", "", "", "수집분 · 상품주문번호 P-M4-1) "),
])
def test_text_without_an_order(twin, receiver, buyer, product, ending):
    row = link(None, "M4", 1)
    raw = copy.deepcopy(row.raw_snapshot)
    raw["productOrder"]["shippingAddress"]["name"], raw["order"]["ordererName"] = receiver, buyer
    raw["productOrder"]["productName"] = product
    row.raw_snapshot = raw
    title, message = _written(twin, [row], {**CANCEL, "reason": ""})
    assert ending in message and "사유" not in message and "실측" not in title + message
    assert title == ("네이버 취소 요청 — " + (receiver or buyer)).strip(" —")


def test_empty_snapshot_and_long_name(twin):
    bare = link(None, "M5", 1)
    bare.raw_snapshot = {}
    owner = order()
    owner.customer_name = "긴" * 230
    named = link(owner, "M6", 1)
    assert _written(twin, [bare])[0] == "네이버 취소 요청"
    assert len(_written(twin, [named])[0]) == 200


# ── 우리가 낸 취소 · 반품 ─────────────────────────────────────────────────────

def test_ours_only_when_the_same_kind_is_marked(twin):
    marks = [None, {}, "글자", {"fulfillment": {"canceled_at": STAMP}}, {"return": {"requested_at": STAMP}},
             {"fulfillment": "깨짐"}, {"fulfillment": {"canceled_at": None}}, {"return": {"canceled_at": STAMP}}]
    kinds = [("CANCEL", "CANCEL_REQUEST"), ("RETURN", "RETURN_REQUEST"), ("EXCHANGE", "EXCHANGE_REQUEST"),
             ("", "RETURN_DONE"), ("", "모르는 값")]
    rows = [link(None, f"U{number}", 1) for number, _mark in enumerate(marks)]
    for row, mark in zip(rows, marks, strict=True):
        row.triage_state = mark
    db_session.commit()
    ids = [row.id for row in rows]
    calls = [lambda run, db, i=i, kind=kind, state=state: run(
        db.get(ExternalOrderLink, i), {"type": kind, "status": state, "label": "", "reason": "", "blocking": True})
        for i in ids for kind, state in kinds]
    answers = twin.same(runner("claim_watch:_is_our_claim", calls), DB).result
    assert answers[15:17] == [True, False] and answers[20:22] == [False, True]
    assert not any(answers[25:])


# ── 이력 ──────────────────────────────────────────────────────────────────────

def _kept(sync: dict[str, Any], state: str | None, holdback: Any, fee: Any) -> list[Any] | None:
    """옛것과 새것이 남긴 이력이 같은지 보고, 새것이 남긴 이력을 돌려준다."""
    detail = snapshot(state, "H", "P-H-1", kind="RETURN")
    if state:
        detail["return"].update(holdbackStatus=holdback, claimDeliveryFeePayMethod=fee)
    mine: list[dict[str, Any]] = []

    def own(_side: Any) -> dict[str, Any]:
        mine.append(copy.deepcopy(sync))
        return mine[-1]

    same_answer("claim_watch:_append_history", fresh(own), {"status": state or "", "reason": "BROKEN"}, detail, stamp=HERE)
    return mine[-1].get("history")


def _past(status: str = "RETURN_REQUEST", holdback: Any = "HOLDBACK", fee: Any = "환불금에서 차감", at: Any = "옛날") -> dict[str, Any]:
    return {"at": at, "status": status, "holdback_status": holdback, "fee_pay_method": fee}


def test_history_starts_with_the_first_claim():
    assert _kept({}, None, None, None) is None
    assert _kept({"history": ["깨짐", None]}, None, None, None) == ["깨짐", None]
    first = _kept({}, "RETURN_REQUEST", "HOLDBACK", "환불금에서 차감")
    assert first == [{"at": STAMP, "status": "RETURN_REQUEST", "reason": "BROKEN", "holdback_status": "HOLDBACK",
                      "holdback_block": "return", "fee_pay_method": "환불금에서 차감", "fee_block": "return"}]
    assert list(first[0]) == ["at", "status", "reason", "holdback_status", "holdback_block", "fee_pay_method", "fee_block"]
    assert _kept({"last_status": ""}, "RETURN_REQUEST", None, None)[0]["backfilled"] is True


@pytest.mark.parametrize("last, more", [
    (_past(), 0), (_past(status="RETURN_DONE"), 1), (_past(holdback=None), 1), (_past(fee=None), 1),
])
def test_history_grows_only_on_change(last, more):
    rows = _kept({"last_status": "RETURN_REQUEST", "history": [last]}, "RETURN_REQUEST", "HOLDBACK", "환불금에서 차감")
    assert len(rows) == 1 + more and "backfilled" not in rows[-1]


def test_withdrawn_claim_is_kept():
    assert _kept({"history": [_past()]}, None, None, None)[-1]["status"] == ""


@pytest.mark.parametrize("count, kept", [(18, 19), (19, 20), (20, 20), (25, 20)])
def test_history_drops_the_second_oldest_first(count, kept):
    rows = _kept({"history": [_past("RETURN_DONE", at=number) for number in range(count)]}, "RETURN_REQUEST", None, None)
    assert len(rows) == kept and rows[0]["at"] == 0 and rows[-1]["at"] == STAMP
    assert rows[1]["at"] == max(1, count - 18)


# ── 다시 읽어 반영하기 ────────────────────────────────────────────────────────

def test_claim_is_stored_and_told_once(twin):
    admins, holder = [_user("boss", "ADMIN"), _user("boss2", "ADMIN")], _user("sales")
    owner = _owned(holder)
    rows = [link(owner, "R1", 1), link(owner, "R1", 2), link(owner, "R1", 3)]
    rows[0].triage_state = {"낯선 칸": 1, "claim_sync": {"낯선 칸": 2}}
    numbers, holder_id, admin_ids = [row.id for row in rows], holder.id, {row.id for row in admins}
    details = [_raw("R1", 1, "CANCEL_REQUEST"), _raw("R1", 2, "CANCEL_REQUEST"), _raw("R1", 3, None)]
    details[0]["productOrder"]["placeOrderStatus"] = "OK"
    assert _read(twin, rows, *details) == {"refreshed": 3, "claimed": 2, "notified": 3, "self_claimed": 0}
    told = _notices()
    assert [(row.target_type, row.target_user_id, row.target_role) for row in told] == [
        ("USER", holder_id, None), ("ROLE", None, "ADMIN")]
    assert all(row.is_urgent and row.notification_type == "NAVER_ORDER_CLAIMED" and row.created_at == HERE for row in told)
    assert all(str(numbers[1]) in repr(row.facts) and " 외 1건" in row.message for row in told)
    assert {row.user_id for row in db_session.query(NotificationUserState)} == {holder_id, *admin_ids}
    db_session.expire_all()
    first = db_session.get(ExternalOrderLink, numbers[0])
    assert first.raw_snapshot == details[0] and first.place_order_status == "OK" and first.triage_state["낯선 칸"] == 1
    sync = _sync("P-R1-1")
    assert (sync["last_status"], sync["refreshed_at"], sync["notified_status"], sync["낯선 칸"]) == (
        "CANCEL_REQUEST", STAMP, "CANCEL_REQUEST", 2)
    assert "notified_status" not in _sync("P-R1-3") and "history" not in _sync("P-R1-3")

    assert _read(twin, rows, *details)["notified"] == 0
    assert _read(twin, rows, *[_raw("R1", item, "CANCEL_DONE") for item in (1, 2, 3)])["notified"] == 3
    assert len(_notices()) == 4 and len(_sync("P-R1-1")["history"]) == 2


def test_our_own_claim_is_not_told(twin):
    _user("boss", "ADMIN")
    ours, theirs = link(None, "R2", 1), link(None, "R3", 1)
    ours.triage_state = {"fulfillment": {"canceled_at": STAMP}}
    theirs.triage_state = {"return": {"requested_at": STAMP}}
    result = _read(twin, [ours, theirs], _raw("R2", 1, "CANCEL_DONE"), _raw("R3", 1, "CANCEL_DONE"))
    assert result == {"refreshed": 2, "claimed": 2, "notified": 1, "self_claimed": 1}
    assert _sync("P-R2-1")["notified_status"] == "CANCEL_DONE" and "P-R3-1" in _notices()[0].message


def test_households_status_and_holder_split_notices(twin):
    _user("boss", "ADMIN")
    one, two = _owned(_user("s1")), _owned(_user("s2"))
    rows = [link(one, "R4", 1), link(one, "R4", 2), link(two, "R4", 3), link(one, "R4", 4), link(None, "R5", 1)]
    details = [_raw("R4", 1, "CANCEL_REQUEST"), _raw("R4", 2, "CANCEL_DONE"), _raw("R4", 3, "CANCEL_REQUEST"),
               _raw("R4", 4, "CANCEL_REQUEST"), _raw("R5", 1, "CANCEL_REQUEST")]
    assert _read(twin, rows, *details)["notified"] == 7
    assert [row.target_type for row in _notices()] == ["USER", "ROLE"] * 3 + ["ROLE"]


def test_holder_without_admin_and_nobody_at_all(twin):
    rows = [link(_owned(_user("s1")), "R6", 1), link(None, "R7", 1)]
    result = _read(twin, rows, _raw("R6", 1, "RETURN_REQUEST", kind="RETURN"), _raw("R7", 1, "CANCEL_REQUEST"))
    assert result["claimed"] == 2 and result["notified"] == 1
    assert [row.target_type for row in _notices()] == ["USER"]
    assert "notified_status" not in _sync("P-R7-1")


def test_quiet_read_stores_but_does_not_tell(twin):
    _user("boss", "ADMIN")
    row = link(None, "R8", 1)
    assert _read(twin, [row], _raw("R8", 1, "CANCEL_DONE"), notify=False)["notified"] == 0
    assert not _notices() and _sync("P-R8-1")["last_status"] == "CANCEL_DONE"
    assert "notified_status" not in _sync("P-R8-1")


def test_only_collected_naver_orders_are_asked(twin):
    row, other = link(None, "R9", 1), link(None, "R9", 2)
    other.channel = "OTHER"
    db_session.commit()
    run = "claim_watch:refresh_claims"
    for changed in ([], [{"productOrderId": "낯선 번호"}], _changed(other)):
        seen = twin.same(run, DB, client=CLIENT, changed=changed, now=HERE)
        assert not seen.wire and seen.result["refreshed"] == 0
    stranger = _raw("R9", 1, None)
    stranger["productOrder"]["productOrderId"] = "낯선 번호"
    for answer in ({"data": [stranger]}, {"data": []}, {}):
        seen = twin.same(run, DB, client=CLIENT, changed=_changed(row, other), now=HERE, wire=[answer])
        assert "P-R9-2" not in repr(seen.wire) and seen.result["refreshed"] == 0
    seen = twin.same(run, DB, client=CLIENT, changed=_changed(row), wire=_shop(_raw("R9", 1, None)))
    assert seen.result["refreshed"] == 1


def test_missing_values_keep_or_clear_the_columns(twin):
    row = link(None, "S1", 1)
    row.place_order_status, row.group_key, row.triage_state = "OK", "옛 열쇠", "깨짐"
    bare = {"productOrder": {"productOrderId": "P-S1-1"}}
    number = row.id
    _read(twin, [row], bare)
    db_session.expire_all()
    after = db_session.get(ExternalOrderLink, number)
    assert after.place_order_status is None and after.group_key == "옛 열쇠" and list(after.triage_state) == ["claim_sync"]
    long = _raw("S1", 1, None)
    long["productOrder"]["placeOrderStatus"] = "가" * 25
    _read(twin, [after], long)
    db_session.expire_all()
    after = db_session.get(ExternalOrderLink, number)
    assert after.place_order_status == "가" * 20 and after.group_key.startswith("S1")


def test_naver_failure_changes_nothing(twin):
    row = link(None, "S2", 1)
    db_session.commit()
    seen = twin.both("claim_watch:refresh_claims", DB, client=CLIENT, changed=_changed(row), now=HERE,
                     wire=lambda _m, path, _s: None if path.endswith("/oauth2/token") else (400, {"message": "거절"}))
    assert seen[0].text == seen[1].text and seen[1].error is not None and not seen[1].db


def test_logs_are_the_same(twin, caplog):
    owner = order()
    told, ours, nobody = link(owner, "L1", 1), link(None, "L2", 1), link(None, "L3", 1)
    _assign(owner, _user("s1"))
    ours.triage_state = {"fulfillment": {"canceled_at": STAMP}}
    with caplog.at_level(logging.INFO, logger=LOGGER):
        details = [_raw(name, 1, "CANCEL_REQUEST") for name in ("L1", "L2", "L3")]
        _read(twin, [told, ours, nobody], *details, notify=False)
        _read(twin, [told, ours, nobody], *details)
    said: dict[bool, list[Any]] = {True: [], False: []}
    for row in caplog.records:
        if row.name == LOGGER:
            said[row.filename == "claim_watch.py"].append((row.levelname, row.getMessage()))
    assert said[True] == said[False]
    assert [level for level, _text in said[False]] == ["INFO", "INFO", "INFO", "WARNING", "WARNING"]


# ── 한 집 다시 읽기 ───────────────────────────────────────────────────────────

def test_whole_household_is_read_from_one_link(twin):
    _user("boss", "ADMIN")
    first, _second, other = link(None, "K1", 1), link(None, "K1", 2), link(None, "K2", 1)
    db_session.commit()
    seen = twin.same("claim_watch:refresh_household", DB, client=CLIENT, link_id=first.id, now=HERE,
                     wire=_shop(_raw("K1", 1, "CANCEL_REQUEST"), _raw("K1", 2, "CANCEL_REQUEST")))
    assert seen.result == {"refreshed": 2, "claimed": 2, "notified": 1, "self_claimed": 0, "targets": 2}
    assert other.external_id not in repr(seen.wire)


def test_household_without_numbers_or_link(twin):
    row = link(None, "K3", 1)
    row.external_id = "  "
    db_session.commit()
    seen = twin.same("claim_watch:refresh_household", DB, client=CLIENT, link_id=row.id)
    assert seen.result["targets"] == 0 and not seen.wire
    twin.same("claim_watch:refresh_household", DB, client=CLIENT, link_id=987654, error="FulfillmentError")


# ── 모두 다시 읽기 ────────────────────────────────────────────────────────────

def test_time_text():
    said = {count: same_answer("claim_watch:refresh_all_eta_text", count).result
            for count in (-1, 0, 1, 29, 30, 31, 60, 61, 90, 120, 200)}
    assert said[0] == "" and said[29] == "약 1분 안" and said[30] == "약 1분" and said[31] == "약 1~2분" and said[200] == "약 4~7분"


def test_time_marks():
    marks = [None, "", "깨짐", 3, STAMP, _ago(1).isoformat(), "2026-09-15T12:00:00+09:00", "2026-09-15T11:59:59+09:00"]
    for name in ("_is_recent_refresh", "_refreshed_since"):
        assert [same_answer(f"claim_watch:{name}", mark, HERE).result for mark in marks] == [
            False, False, False, False, True, False, True, False]


def test_finished_statuses():
    pairs = [(claim, state) for claim in (None, "", " cancel_done ", "RETURN_DONE", "CANCEL_REQUEST", "CANCEL_REJECT", "모름")
             for state in (None, "", " canceled ", "RETURNED", "PURCHASE_DECIDED", "DELIVERING", "모름")]
    said = {pair: same_answer("claim_watch:_is_terminal_link", *pair).result for pair in pairs}
    assert said[(None, " canceled ")] and said[(" cancel_done ", None)] and not said[("CANCEL_REQUEST", "DELIVERING")]


def _house(order_no: str, *items: tuple[Any, Any, Any], days: float = 1, session: Any = db_session) -> list[ExternalOrderLink]:
    """상품주문마다 ``(주문 상태, 클레임 상태, 몇 초 전에 읽었나)`` 를 정한 집. 주문 상태가 ``None`` 이면 원본에만 적는다."""
    rows = []
    for number, (state, claim, seconds) in enumerate(items, 1):
        raw = snapshot(None, order_no, f"P-{order_no}-{number}")
        raw["productOrder"]["productOrderStatus"] = "PURCHASE_DECIDED"
        row = ExternalOrderLink(channel="NAVER", external_id=f"P-{order_no}-{number}", external_order_no=order_no,
                                sync_status="COLLECTED", raw_snapshot=raw, product_order_status=state,
                                created_at=HERE - dt.timedelta(days=days))
        if seconds is not None:
            row.triage_state = {"claim_sync": {"last_status": claim, "refreshed_at": _ago(seconds).isoformat()}}
        session.add(row)
        rows.append(row)
    session.flush()
    return rows


def _fill(session: Any) -> dict[str, int]:
    """모두 다시 읽기의 갈래마다 집 하나씩."""
    houses = {
        "new": _house("A1", ("PAYED", None, None), ("PAYED", None, None), days=1, session=session),
        "half": _house("A2", ("PURCHASE_DECIDED", None, None), ("DELIVERING", None, 5), ("PAYED", None, 9000), days=3, session=session),
        "edge": _house("A3", ("PAYED", None, 601), days=2, session=session),
        "blank": _house("A4", ("", None, None), days=4, session=session),
        "decided": _house("D1", ("PURCHASE_DECIDED", None, None), ("CANCELED", None, 5), session=session),
        "claimed": _house("D2", ("PAYED", "CANCEL_DONE", 9000), session=session),
        "raw": _house("D3", (None, None, None), session=session),
        "recent": _house("C1", ("PAYED", "CANCEL_REQUEST", 600), ("PAYED", None, 0), session=session),
        "flat": _house("D4", (None, None, None), session=session),
        "unknown": _house("A5", (None, None, None), days=5, session=session),
        "other": _house("X1", ("PAYED", None, None), session=session),
        "lost": _house("X2", ("PAYED", None, None), session=session),
    }
    houses["flat"][0].raw_snapshot = {"productOrderStatus": "RETURNED"}
    houses["unknown"][0].raw_snapshot = {}
    houses["other"][0].channel = "OTHER"
    houses["lost"][0].external_order_no = None
    session.commit()
    return {name: min(row.id for row in rows) for name, rows in houses.items()}


def _check_targets(twin: Any, session: Any) -> None:
    ids = _fill(session)
    run = "claim_watch:refreshable_household_link_ids"
    chosen = [ids[name] for name in ("new", "edge", "half", "blank", "unknown")]
    assert twin.same(run, DB, now=HERE).result == (chosen, 5, {"done": 4, "recent": 1})
    assert twin.same(run, DB, limit=2, now=HERE).result == (chosen[:2], 5, {"done": 4, "recent": 1})
    twin.same(run, DB)
    count = "claim_watch:refreshed_household_counts"
    assert twin.same(count, DB, _ago(700)).result == (2, 10)
    assert twin.same(count, DB, _ago(700), order_nos=["A3", "A2", "없는 집"]).result == (1, 2)
    assert twin.same(count, DB, _ago(700), order_nos=[]).result == (0, 0)


def test_which_households_to_read(twin):
    _check_targets(twin, db_session)


def test_which_households_to_read_on_postgres(pg_twin):
    _check_targets(pg_twin, pg_twin.session)


def test_nothing_to_read(twin):
    assert twin.same("claim_watch:refreshable_household_link_ids", DB, now=HERE).result == ([], 0, {"done": 0, "recent": 0})


def test_newest_piece_decides_the_place_of_a_household(twin):
    old = _house("B1", ("PAYED", None, None), ("PAYED", None, None), days=9)
    old[1].created_at = _ago(60)
    middle = _house("B2", ("PAYED", None, None), days=1)
    db_session.commit()
    expected = [old[0].id, middle[0].id]
    assert twin.same("claim_watch:refreshable_household_link_ids", DB, now=HERE).result[0] == expected


def _ask(seconds: float, queued: Any, user: User | None = None, action: str = ASKED) -> None:
    detail = queued if not isinstance(queued, int) else {"queued": queued}
    db_session.add(SecurityLog(timestamp=_ago(seconds), user_id=user.id if user else None, message="보기", action=action, detail=detail))
    db_session.flush()


def _running(twin: Any) -> Any:
    db_session.commit()
    return twin.same("claim_watch:running_refresh_all", DB, now=HERE).result


def test_running_request_is_shown(twin):
    _house("A1", ("PAYED", None, 10))
    _house("A2", ("PAYED", None, 200))
    _ask(200, 9)
    _ask(100, 3, _user("boss", "ADMIN"))
    _ask(20, 5, action="다른 일")
    _ask(-30, 7)
    assert _running(twin) == {"actor": "보기 boss", "started_at": _ago(100).isoformat(), "elapsed_seconds": 100,
                              "total": 3, "done": 1, "pending": 2, "eta": "약 1분 안"}


@pytest.mark.parametrize("seconds, queued, shown", [
    (300, 3, True), (301, 3, False), (100, 1, False), (100, 2, True), (100, 0, False), (100, -4, False),
    (100, {"queued": "글자"}, False), (100, {"queued": "4"}, True), (100, {}, False), (100, ["깨짐"], False), (100, None, False),
])
def test_when_a_request_counts_as_running(twin, seconds, queued, shown):
    _house("A1", ("PAYED", None, 10))
    _ask(seconds, queued)
    result = _running(twin)
    assert (result is not None) is shown and (not shown or result["actor"] == "")


def test_no_request_and_unknown_actor(twin):
    assert _running(twin) is None
    assert twin.same("claim_watch:_actor_name", DB, None).result == ""
    assert twin.same("claim_watch:_actor_name", DB, 987654).result == ""
