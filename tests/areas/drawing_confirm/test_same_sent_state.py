"""고객에게 보낸 상태를 읽고 셈하는 일을 옛 규칙과 견준다."""

from __future__ import annotations

import datetime
from typing import Any

import pytest

import foms.areas.drawing_confirm.service.customer_send_view as new_view
import foms.areas.drawing_confirm.service.customer_sent_state as new
import foms.services.orders.drawing_customer_send_view as old_view
import foms.services.orders.drawing_customer_sent_state as old
from db import db_session
from foms.areas.drawing_confirm.service.customer_send import drawing_round_info
from tests.areas.drawing_confirm.customer_send_sides import (
    START,
    TODAY,
    at,
    fix,
    link_row,
    moved,
    queries,
    same,
    sent_row,
)
from tests.areas.drawing_confirm.revision_sides import order_with

FIRST = [moved(0)]
MORE = [moved(0), moved(20)]
SECOND = [moved(0), fix(10), moved(20)]


def _ids(records: dict[int, Any]) -> dict[int, tuple[list[int], list[int]]]:
    return {oid: ([e.id for e in events], [t.id for t in tokens]) for oid, (events, tokens) in records.items()}


def _read(order_ids: list[Any]) -> dict[int, Any]:
    """두 쪽이 같은 줄을 같은 차례로, 같은 문장으로 읽는지 보고 새 답을 돌려준다."""
    with queries() as before:
        was = old.load_send_records(db_session, order_ids)
    with queries() as after:
        now = new.load_send_records(db_session, order_ids)
    assert _ids(now) == _ids(was) and list(now) == list(was)
    assert after == before
    assert len(after) == (2 if order_ids else 0)
    return now


def _state(history: list[Any], order_id: int, **named: Any) -> Any:
    """DB 에 있는 기록으로 두 쪽의 상태를 셈해 견준다."""
    sd = {"drawing_transfer_history": history}
    records = new.load_send_records(db_session, [order_id])[order_id]
    info = drawing_round_info(sd)
    was = old.read_sent_state(sd, info, *records, **named)
    now = new.read_sent_state(sd, info, *records, **named)
    assert now == was and now._fields == was._fields
    assert [s._fields for s in now.sends] == [s._fields for s in was.sends]
    return now


def test_records(app: Any, staff: Any) -> None:
    """주문이 없거나 하나거나 여럿이거나 같은 줄을 읽고, 조회는 두 번을 넘지 않는다."""
    full, few, none = (order_with("TRANSFERRED") for _ in range(3))
    for n in range(33):
        sent_row(full, n // 2, way=("SHARE_SMS", "SHARE_ALIMTALK")[n % 2])
    for n in range(53):
        link_row(full, n // 2, by=staff.sales.id, kind=("drawing", "bundle")[n % 2])
    sent_row(few, 1)
    sent_row(few, 2, way="STAGE_CHANGED")
    link_row(few, 1, kind="estimate")
    link_row(few, 2)
    db_session.expire_all()
    assert _read([]) == {}
    for ids in ([full], [few], [none], [few, few], [str(full)], [full, few, none], [none, few, full, few]):
        got = _read(ids)
        for oid, sizes in ((full, (30, 50)), (few, (1, 1)), (none, (0, 0))):
            if oid in got:
                assert tuple(map(len, got[oid])) == sizes


@pytest.mark.parametrize("history", [FIRST, MORE, SECOND], ids=["1차", "추가 전달", "2차"])
@pytest.mark.parametrize("result", [
    {}, {"status": "failed", "error": "auth"}, {"status": "failed", "error": "network"}, {"status": "in_flight"},
    {"status": None}])
def test_which_round(app: Any, history: list[Any], result: dict[str, Any]) -> None:
    """회차 표지가 있으면 표지로, 없으면 시각으로 이번 회차를 가린다."""
    for tags in ({}, {"round_at": at(0), "round": 1}, {"round_at": at(20), "round": "2"}, {"round_at": None, "round": "x"}):
        for minutes in (-5, 0, 5, 20, 25):
            order_id = order_with("TRANSFERRED")
            sent_row(order_id, minutes, **{**tags, **result})
            state = _state(history, order_id)
            last = 0 if history is FIRST else 20
            this_round = tags["round_at"] == at(last) if tags else minutes >= last
            assert state.sends[0].this_round is this_round
            assert (state.sent is not None) is (this_round and not result)


def test_latest_and_earlier(app: Any) -> None:
    """마지막 시도 · 마지막 성공 · 앞 전달분에 보낸 것을 옛것과 같이 고른다."""
    order_id = order_with("TRANSFERRED")
    sent_row(order_id, 2, round_at=at(0), round=1)
    sent_row(order_id, 5, way="SHARE_SMS")
    sent_row(order_id, 6, status="failed", error="auth")
    state = _state(MORE, order_id)
    assert (state.sent, state.latest_attempt, state.earlier.channel) == (None, None, "회사 문자")
    assert _state(SECOND, order_id).earlier is None
    sent_row(order_id, 22, round_at=at(20), round=1, source="consult_fallback")
    sent_row(order_id, 23, round_at=at(20), round=1, status="failed", error="network")
    state = _state(MORE, order_id)
    assert (state.sent.channel, state.attempt_state, state.earlier) == ("카톡 실패 → 문자", "unsure", None)
    sent_row(order_id, 24, kind="estimate")
    assert len(_state(MORE, order_id).sends) == 5


def test_tagged_earlier(app: Any) -> None:
    """표지가 앞 회차 것이면 시각이 맞아도 앞 전달분으로 치지 않는다."""
    order_id = order_with("TRANSFERRED")
    sent_row(order_id, 5, round_at=at(-60), round=1)
    assert _state(MORE, order_id).earlier is None
    sent_row(order_id, -90, round_at=at(0), round=1)
    assert _state(MORE, order_id).earlier is not None


def test_links(app: Any, staff: Any) -> None:
    """짝이 있는 링크 · 회수한 링크 · 앞 회차 링크를 옛것과 같이 거르고 열람 수를 센다."""
    order_id, by = order_with("TRANSFERRED"), staff.sales.id
    link_row(order_id, 1, by=by, views=1, seen=2)
    link_row(order_id, 26, by=by, views=2, revoked=True)
    link_row(order_id, 27, views=4)
    state = _state(SECOND, order_id)
    assert (state.link_only_at, state.views, state.last_viewed) == (None, 0, None)
    link_row(order_id, 28, by=by, views=8, seen=30)
    paired = [link_row(order_id, 29, by=by, views=16), link_row(order_id, 29, by=by, views=32)]
    sent_row(order_id, 29, share_id=str(paired[0]), drawing_share_id=paired[1], round_at=at(20), round=2)
    state = _state(SECOND, order_id)
    assert state.views == 56
    assert state.link_only_at.minute == 28 and state.last_viewed.minute == 30
    failed = link_row(order_id, 31, by=by, views=64)
    sent_row(order_id, 31, share_id=failed, status="failed", round_at=at(20), round=2)
    assert _state(SECOND, order_id).views == 56


@pytest.mark.parametrize("gap", [0, 9, 10, 11, -10, -11])
@pytest.mark.parametrize("payload", [
    {"kind": "bundle"}, {"kind": "drawing"}, {"kind": "bundle", "drawing_share_id": None},
    {"kind": "bundle", "round_at": at(0)}])
def test_old_pairs(app: Any, staff: Any, gap: int, payload: dict[str, Any]) -> None:
    """표지 없는 옛 묶음 알림톡은 10초 안의, 만든 사람 없는 도면 링크하고만 짝이 된다."""
    order_id = order_with("TRANSFERRED")
    link = link_row(order_id, 5 + gap / 60, views=3)
    link_row(order_id, 5, by=staff.sales.id, views=5)
    link_row(order_id, 5, kind="bundle", views=7)
    sent_row(order_id, 5, **payload)
    state = _state(FIRST, order_id)
    assert (state.sends[0].link_ids == {link}) is (payload == {"kind": "bundle"} and abs(gap) <= 10)
    order_id = order_with("TRANSFERRED")
    link_row(order_id, 5)
    sent_row(order_id, 5, way="SHARE_SMS", kind="bundle")
    assert not _state(FIRST, order_id).sends[0].link_ids


@pytest.mark.parametrize("history", [[], [{"action": "TRANSFER"}], [{"action": "TRANSFER", "at": "글"}], FIRST])
@pytest.mark.parametrize("whole", [True, False])
def test_whole_history(app: Any, staff: Any, history: list[Any], whole: bool) -> None:
    """전달 이력이 없는 옛 주문은 물을 때만 모든 기록을 이번 회차로 친다."""
    order_id = order_with("TRANSFERRED")
    link_row(order_id, -9, by=staff.sales.id, views=2, seen=-5)
    sent_row(order_id, -8, round_at=at(-10), round=0)
    state = _state(history, order_id, whole_history=whole)
    assert (state.sent is not None) is (whole and not history)
    assert (state.last_viewed is not None) is (whole and not history)


def test_strange_history(app: Any) -> None:
    """이력에 다른 값이 섞이거나 문서가 비어 있어도 답이 같다."""
    order_id = order_with("TRANSFERRED")
    sent_row(order_id, 25)
    state = _state(["x", None, moved(0), fix(1), moved(20, final_upload=True), {"action": "TRANSFER", "at": at(21)}],
                   order_id)
    assert state.round_times == {1: [at(0)], 2: [at(20), at(21)]}
    records = new.load_send_records(db_session, [order_id])[order_id]
    info = drawing_round_info({"drawing_transfer_history": FIRST})
    for sd in (None, "글", {}):
        assert new.read_sent_state(sd, info, *records) == old.read_sent_state(sd, info, *records)


def test_window_and_failed_text(monkeypatch: pytest.MonkeyPatch) -> None:
    """시각 구간의 양 끝과, 보내지 못했을 때의 글이 같다."""
    for module in (old_view, new_view):
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY)
    noon = START.replace(tzinfo=datetime.timezone.utc)
    later = noon + datetime.timedelta(minutes=5)
    answers = [same(old.in_window, new.in_window, when, low, high)
               for when in (None, noon, later) for low in ("", "글", at(0), at(3)) for high in (None, noon, later)]
    assert answers.count(True) == 1
    texts = set()
    for status in ("sent", "failed", "in_flight", ""):
        for error in ("", "network", "invalid_phone", "auth", "balance", "template_mismatch", "length_exceeded",
                      "unknown", "새 오류"):
            for when in (noon, noon - datetime.timedelta(days=1), None):
                attempt = new.Send("알림톡", status, error, when, True, 1, at(0), frozenset())
                texts.add(same(old_view.failed_text, new_view.failed_text, attempt))
                texts.add(same(old_view.failed_text, new_view.failed_text, attempt, "방금"))
                texts.add(same(old_view.failed_text, new_view.failed_text, attempt, when=""))
    assert same(old_view.failed_text, new_view.failed_text, None) == ""
    assert {"12:00 알림톡 실패 · 번호 오류", "09-19 12:00 알림톡 결과 확인 안 됨", "방금 알림톡 실패 · 사유 모름"} <= texts
    assert new.FALLBACK_SMS_LABEL == old.FALLBACK_SMS_LABEL
