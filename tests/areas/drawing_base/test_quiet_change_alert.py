"""도면 바뀜 알림 글과 지난 도면 셈의 가장자리 값에서 옛 코드와 새 코드가 같은지 본다."""

from __future__ import annotations

from typing import Any

import pytest

import app as _app  # noqa: F401  (순환 import 를 앱이 먼저 푼다)
from db import db_session
from foms.areas.drawing_base.service import confirm_cleanup as new_cleanup
from foms.areas.drawing_base.service import order_change_alert as new_alert
from foms.areas.drawing_base.service import order_change_diff as new_diff
from foms.areas.drawing_base.service import order_change_text as new_text
from foms.services import drawing_confirm_cleanup as old_cleanup
from foms.services.notifications import drawing_order_change as old_change
from models import Order, OrderAttachment


def _run(fn: Any, *args: Any, **kwargs: Any) -> tuple[str, Any]:
    try:
        return "ok", fn(*args, **kwargs)
    except Exception as exc:  # noqa: BLE001  (예외 종류도 견준다)
        return "raise", type(exc).__name__


def _same(old: Any, new: Any, *args: Any, **kwargs: Any) -> Any:
    expected = _run(old, *args, **kwargs)
    assert _run(new, *args, **kwargs) == expected
    return expected


def _order(**kw: Any) -> Order:
    row = Order(**{"received_date": "2026-01-05", "customer_name": "홍길동", "phone": "010-0000-0000",
                   "address": "서울", "product": "장", "status": "DRAWING", "is_erp_order": True,
                   "structured_data": {}, **kw})
    db_session.add(row)
    db_session.flush()
    return row


def test_discount_keeps_what_is_left_and_drop_without_drawings(app: Any) -> None:
    oid = _order().id
    old_key, new_key = f"orders/{oid}/drawing/old.png", f"orders/{oid}/drawing/new.png"
    docs = {oid: {"drawing_current_files": [{"key": new_key}],
                  "drawing_transfer_history": [{"action": "TRANSFER", "files": [{"key": old_key}]}]}}
    for name, category in ((old_key, "drawing"), (new_key, "drawing"), (old_key + ".jpg", "photo")):
        db_session.add(OrderAttachment(order_id=oid, filename="a.png", file_type="image", category=category,
                                       storage_key=name))
    db_session.commit()
    for start in ({oid: 3}, {oid: 1}, {oid: 0}, {}):
        left = _same(old_cleanup.discount_superseded_drawing_rows, new_cleanup.discount_superseded_drawing_rows,
                     db_session, dict(start), docs)
        assert left[0] == "ok"
    assert new_cleanup.discount_superseded_drawing_rows(db_session, {oid: 3}, docs) == {oid: 2}
    photos = db_session.query(OrderAttachment).filter(OrderAttachment.category == "photo").all()
    for rows in (photos, []):
        for picked in (docs, None):
            dropped = _same(old_cleanup.drop_superseded_drawing_rows, new_cleanup.drop_superseded_drawing_rows,
                            db_session, rows, structured_data_by_order=picked)
            assert dropped == ("ok", rows)


@pytest.mark.parametrize("sd", [
    {}, None, {"drawing_status": "TRANSFERRED"}, {"drawing_status": "IN_PROGRESS"},
    {"drawing_status": "CONFIRMED"}, {"drawing_status": "없는 값"},
    {"drawing_assignee_user_ids": [1]}, {"drawing_assignees": [{"id": 2, "name": "김철수"}]},
    {"workflow": {"stage": "DRAWING"}}, {"workflow": {"stage": "DRAWING"}, "drawing_status": "TRANSFERRED"},
    {"drawing_current_files": [{"key": "k"}]},
])
def test_who_gets_alerted(app: Any, sd: Any) -> None:
    order = _order(structured_data=sd or {})
    for status in ("DRAWING", "RECEIVED"):
        order.status = status
        _same(old_change.should_alert_drawing_team, new_alert.should_alert_drawing_team, order, sd)


def test_assignee_lookup_error_reads_as_none(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    def _boom(*_a: Any, **_k: Any) -> Any:
        raise RuntimeError("담당 읽기 실패")

    for module in (old_change, new_alert):
        monkeypatch.setattr(module, "get_assignee_ids", _boom)
    order = _order()
    for sd in ({}, {"drawing_status": "TRANSFERRED"}, {"workflow": {"stage": "DRAWING"}}):
        _same(old_change.should_alert_drawing_team, new_alert.should_alert_drawing_team, order, sd)


def test_broken_facts_leave_only_the_summary(app: Any, monkeypatch: pytest.MonkeyPatch,
                                             caplog: pytest.LogCaptureFixture) -> None:
    def _boom(*_a: Any, **_k: Any) -> Any:
        raise ValueError("사실 만들기 실패")

    for module in (old_change, new_alert):
        monkeypatch.setattr(module, "make_facts", _boom)
    answers, logs = [], []
    for fn in (old_change._alert_facts, new_alert._alert_facts):
        caplog.clear()
        answers.append(_run(fn, [{"path": "spec_rows"}]))
        logs.append([record.levelname for record in caplog.records])
    assert answers[0] == answers[1] == ("ok", None)
    assert logs[0] == logs[1] == ["WARNING"]


@pytest.mark.parametrize("item", [None, "글", 3, ["a"], {}, {"name": "장", "spec": " 100 "}])
def test_item_snapshot(item: Any) -> None:
    _same(old_change._item_snapshot, new_diff._item_snapshot, item)


@pytest.mark.parametrize("value", [
    None, "", "  ", "{깨짐", "[깨짐", "{}", "[]", '{"a": 1}', "[1, 2]", "글", 0, 3.5, True, False, {"a": 1}, [1],
])
def test_change_display_value(value: Any) -> None:
    for path in ("", "items.0.spec", "payment", "schedule.measurement.date", "parties.manager.name"):
        for label in ("", "규격"):
            answer = _same(old_change.humanize_change_display_value, new_text.humanize_change_display_value,
                           label, path, value)
            assert answer[0] == "ok"


@pytest.mark.parametrize("rows", [
    [], None,
    [{"path": "payment", "from": "a", "to": "변경됨"}],
    [{"path": "payment", "from": "", "to": "100"}],
    [{"path": "items.0.spec", "label": "규격", "from": "{깨짐", "to": None}],
    [{"path": "parties.manager.name", "from": "김철수", "to": "이영희"}],
    ["글", {"path": "", "from": 1, "to": 2}],
])
def test_change_rows(rows: Any) -> None:
    _same(old_change.humanize_order_change_changes, new_text.humanize_order_change_changes, rows)


@pytest.mark.parametrize("sd", [
    {}, {"parties": None}, {"parties": {"manager": "김철수"}}, {"parties": {"manager": None}},
    {"parties": {"manager": {"name": " 이영희 "}}}, {"parties": "글"},
])
def test_party_name(sd: Any) -> None:
    _same(old_change._party_name, new_text.party_name, sd, "manager", "name")


@pytest.mark.parametrize("parts", [0, 1, 2, 3, 6])
@pytest.mark.parametrize("max_len", [5, 20, 42, 43, 44, 200])
def test_summary_length(parts: int, max_len: int) -> None:
    changes = [{"path": f"items.{n}.spec", "label": f"규격{n}", "from": "가" * 12, "to": "나" * 12}
               for n in range(parts)]
    got = _same(old_change.summarize_changes, new_text.summarize_changes, changes, max_len=max_len)
    assert got[0] == "ok"
    _same(old_change.summarize_changes, new_text.summarize_changes, changes)
