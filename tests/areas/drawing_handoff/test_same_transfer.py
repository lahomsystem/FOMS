"""도면 단계의 전달을 옛 주소와 새 주소에 똑같이 시키고, 겉으로 드러난 것을 견준다."""

from __future__ import annotations

from typing import Any

import pytest

from db import db_session
from models import OrderAttachment, User
from tests.areas.drawing_confirm.revision_sides import asked, row, steps
from tests.areas.drawing_fix.both_sides import change_order, names_in
from tests.areas.drawing_handoff.transfer_sides import PHONE, crew, drawn_order, sheets, transfer, upload  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import key, make_user, manual_key


def _status(seen: dict[str, Any], at: int = -1) -> int:
    return seen["answer"][at][0]


def _body(seen: dict[str, Any], at: int = -1) -> dict[str, Any]:
    return seen["answer"][at][1]


def _keys(document: dict[str, Any]) -> list[str]:
    return [f["filename"] for f in document["drawing_current_files"]]


def test_first_transfer(transfer: Any, crew: Any) -> None:
    oid = drawn_order(None, crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s1", "s0"), "note": "처음 보냅니다"})
    assert _status(seen) == 200, _body(seen)
    document = row(seen, oid)
    assert document["drawing_status"] == "TRANSFERRED" and _keys(document) == ["s0-v2.png", "s1-v2.png"]
    names = names_in(seen)
    assert names.index("commit") < min(names.index(name) for name in PHONE if name in names)
    assert {"enqueue_push_for_notification", "emit_erp_notification_to_users", "schedule_part_thumbs"} <= set(names)
    assert len(seen["tables"]["order_attachments"]) == 2 and "log" not in names


def test_attachment_rows_are_kept_and_moved_to_drawing(transfer: Any, crew: Any) -> None:
    oid = drawn_order(None, crew.drawer)
    db_session.add(OrderAttachment(order_id=oid, filename="도면.pdf", file_type="file", category="photo",
                                   storage_key=manual_key(oid, "a")))
    db_session.commit()
    twice = [upload(oid, "a"), upload(oid, "b"), {**upload(oid, "b"), "filename": " "}, {"key": f" {manual_key(oid, 'c')} "}]
    seen = transfer.send(crew.drawer, oid, {"files": [*twice, {"key": "orders/1/other/x.pdf"}, "글자", {"key": ""}]})
    assert _status(seen) == 200
    assert {r["category"] for r in seen["tables"]["order_attachments"]} == {"drawing"}


@pytest.mark.parametrize("body", [
    {}, {"mode": "append"}, {"mode": "REPLACE_ALL"}, {"is_retransfer": True}, {"replace_target_key": "up1"},
    {"mode": "REPLACE", "replace_target_key": "up1"}, {"mode": "REPLACE", "replace_target_keys": ["up0", "up1", "", "up0"]},
    {"mode": "REPLACE", "replace_target_keys": ["없는 도면"]}, {"mode": "REPLACE_ALL", "replace_target_key": "up1"},
])
@pytest.mark.parametrize("count", [1, 3])
def test_sending_again(transfer: Any, crew: Any, body: dict[str, Any], count: int) -> None:
    files = [{"key": f"orders/0/drawing/up{n}.pdf", "filename": f"up{n}.pdf"} for n in range(count)]
    oid = drawn_order("TRANSFERRED", crew.drawer, sheets=0, extra={"drawing_current_files": files})
    body = {k: [f"orders/0/drawing/{x}.pdf" if x else x for x in v] if isinstance(v, list)
            else f"orders/0/drawing/{v}.pdf" if k == "replace_target_key" else v for k, v in body.items()}
    transfer.send(crew.drawer, oid, {"files": [upload(oid, "a"), upload(oid, "b")], "note": "고침", **body})


@pytest.mark.parametrize("status", ["TRANSFERRED", "RETURNED", "CONFIRMED", "PENDING", None])
@pytest.mark.parametrize("names", [("s1",), ("s0", "s2"), ("새 시트",)])
def test_sheets_take_their_old_place(transfer: Any, crew: Any, status: str | None, names: tuple[str, ...]) -> None:
    oid = drawn_order(status or "PENDING", crew.drawer, sheets=3)
    transfer.send(crew.drawer, oid, {"files": sheets(oid, *names), "mode": "APPEND"}, {"files": sheets(oid, *names, version="v3")})


@pytest.mark.parametrize("body", [{}, {"files": []}, {"files": None, "is_retransfer": True}, {"note": None, "mode": None}])
@pytest.mark.parametrize("status", [None, "TRANSFERRED", "RETURNED"])
def test_sending_nothing(transfer: Any, crew: Any, status: str | None, body: dict[str, Any]) -> None:
    transfer.send(crew.drawer, drawn_order(status, crew.drawer), body)


@pytest.mark.parametrize("send", [{"json": []}, {"json": ["글"]}, {"data": "{", "content_type": "application/json"}, {"data": "a"},
                                  {"json": {"files": 3}}, {"json": {"files": [], "mode": 3}}])
def test_broken_body(transfer: Any, crew: Any, send: dict[str, Any]) -> None:
    transfer.send(crew.drawer, drawn_order("PENDING", crew.drawer), **send)


@pytest.mark.parametrize("name", ["sales", "other", "chief", "drawer", "admin", "viewer"])
@pytest.mark.parametrize("override", [{}, {"emergency_override": True, "override_reason": "급함"},
                                      {"emergency_override": True, "override_reason": "  "}, {"override_reason": "급함"}])
def test_who_may_send(transfer: Any, crew: Any, name: str, override: dict[str, Any]) -> None:
    owner = make_user("홍길동", team="DRAWING")
    oid = drawn_order("PENDING", owner)
    seen = transfer.send(getattr(crew, name), oid, {"files": sheets(oid, "s0"), **override})
    allowed = name == "admin" or (name == "chief" and override == {"emergency_override": True, "override_reason": "급함"})
    assert _status(seen) == (200 if allowed else 403), _body(seen)
    if name == "chief" and not allowed:
        assert "오버라이드" in _body(seen)["message"]


def test_nobody_assigned_or_not_logged_in(transfer: Any, crew: Any) -> None:
    empty, owned = drawn_order("PENDING"), drawn_order("PENDING", crew.drawer)
    for name in ("drawer", "admin", "chief"):
        assert _status(transfer.send(getattr(crew, name), empty, {"files": sheets(empty, "s0")})) == 400
    transfer.send(None, owned, {"files": []})


def test_sender_left_while_sending(transfer: Any, crew: Any) -> None:
    for module_name in ("foms.api.drawing.erp_orders_drawing", "foms.areas.drawing_handoff.routes.transfer"):
        transfer.patch.setattr(f"{module_name}.get_user_by_id", lambda _id: None)
    oid = drawn_order("PENDING", crew.drawer)
    assert _status(transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")})) == 401
    done = drawn_order("CONFIRMED", stage="PRODUCTION")
    transfer.send(crew.drawer, done, {"files": sheets(done, "s0")})


def test_missing_and_deleted_orders(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    assert _status(transfer.send(crew.drawer, oid + 77, {})) == 404
    change_order(oid, status="DELETED")
    transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")})


@pytest.mark.parametrize("done", [None, True])
@pytest.mark.parametrize("name", ["drawer", "chief"])
def test_open_revision_request(transfer: Any, crew: Any, done: bool | None, name: str) -> None:
    oid = drawn_order("RETURNED", crew.drawer, crew.chief, requests=[asked(crew.sales.id, **({"review_check": {"checked": True}} if done else {}))])
    body = {"files": sheets(oid, "s0"), "note": "고쳤습니다"}
    seen = transfer.send(getattr(crew, name), oid, body, {**body, "emergency_override": True, "override_reason": "급함"})
    assert _status(seen, 0) == (200 if done else 400)


@pytest.mark.parametrize("stage", ["RECEIVED", "MEASURE", "CONFIRM", "COMPLETED", "AS", "없는 단계"])
def test_other_stages(transfer: Any, crew: Any, stage: str) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage=stage)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")}, {"files": [upload(oid, "a")]})
    if stage == "COMPLETED":
        assert _body(seen, 0)["error"] == "USE_AS_TRANSFER"


def test_same_body_and_old_version_number_twice(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    body = {"files": sheets(oid, "s0"), "note": "두 번 누름"}
    headers = {"Idempotency-Key": "CLAUDE-TEST-열쇠-1".encode().hex(), "If-Match": '"999"'}
    transfer.send(crew.drawer, oid, body, body, headers=headers)


@pytest.mark.parametrize("extra", [
    {"source": "PARTNER"}, {"parties": {}}, {"parties": {"customer": None, "manager": {"name": ""}}},
    {"parties": {"customer": {"name": " 홍길동 "}, "manager": {"name": "이영희"}}},
    {"drawing_current_files": None}, {"drawing_status": None},
])
@pytest.mark.parametrize("note", ["", "메모입니다"])
def test_notice_words(transfer: Any, crew: Any, extra: dict[str, Any], note: str) -> None:
    oid = drawn_order("TRANSFERRED", crew.drawer, extra=extra)
    transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "note": note, "mode": "APPEND"})


def test_partner_order_names(transfer: Any, crew: Any) -> None:
    oid = drawn_order("RETURNED", crew.drawer, stage="DRAWING", extra={"source": "PARTNER"})
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "note": "협력사 주문"})
    assert any("협력사에 보냈습니다" in (n["message"] or "") for n in seen["tables"]["notifications"])


def test_commit_fails(transfer: Any, crew: Any) -> None:
    transfer.fail_commit = True
    oid = drawn_order("PENDING", crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")})
    assert _status(seen) == 500 and not steps(seen, *PHONE) and "rollback" in names_in(seen)


@pytest.mark.parametrize("name", [
    "emit_erp_notification_to_users", "enqueue_push_for_notification", "invalidate_badge_cache_for_user_ids",
    "invalidate_dashboard_families", "schedule_list_thumbs", "schedule_part_thumbs", "finalize_production_change_alert",
    "apply_production_change_alert", "make_facts", "fan_out_new_notification", "notify_partner_drawing_ready",
    "execute_single_order_write", "resolve_notification_recipient_user_ids"])
@pytest.mark.parametrize("error", [RuntimeError("넘어짐"), ValueError("값이 틀림")])
@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_something_breaks(transfer: Any, crew: Any, name: str, error: Exception, stage: str) -> None:
    transfer.broken(name, error)
    oid = drawn_order("CONFIRMED", crew.drawer, stage=stage)
    transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "note": "고침"})


def test_rollback_breaks_too(transfer: Any, crew: Any) -> None:
    class Broken:
        """되감기가 막힌 세션."""

        def __getattr__(self, name: str) -> Any:
            return getattr(db_session, name)

        def rollback(self) -> None:
            """넘어진다."""
            raise OSError("되감지 못함")

    transfer.everywhere("get_db", Broken)
    transfer.broken("execute_single_order_write", RuntimeError("넘어짐"))
    oid = drawn_order("PENDING", crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0")})
    assert _status(seen) == 500 and steps(seen, "log")


def test_database_cannot_be_reached(transfer: Any, crew: Any) -> None:
    transfer.broken("get_db", RuntimeError("DB 에 닿지 못함"))
    transfer.send(crew.drawer, drawn_order("PENDING", crew.drawer), {})


def test_no_part_thumbs_when_worker_is_off(transfer: Any, crew: Any) -> None:
    transfer.everywhere("part_thumb_worker_enabled", lambda: False)
    oid = drawn_order("PENDING", crew.drawer)
    seen = transfer.send(crew.drawer, oid, {"files": [*sheets(oid, "s0"), upload(oid, "a")]})
    assert steps(seen, "schedule_list_thumbs") and not steps(seen, "schedule_part_thumbs")
    assert db_session.get(User, crew.drawer.id) and key(oid, "s0-v2") in _keys_of(seen)


def _keys_of(seen: dict[str, Any]) -> list[str]:
    return steps(seen, "schedule_list_thumbs")[0][1][0]
