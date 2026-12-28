"""다른 구역이 바로 부르는 ``perform_drawing_transfer`` 의 인자와 답이 옛것과 같은지 본다."""

from __future__ import annotations

import inspect
from types import SimpleNamespace
from typing import Any

import pytest

import foms.api.drawing.erp_orders_drawing as old
import foms.areas.drawing_handoff.service.transfer as new
import foms.areas.drawing_handoff.service.transfer_after as new_after
from db import db_session
from foms.services.notifications import push_sender
from models import Order, User
from tests.areas.drawing_confirm.revision_sides import row
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer, upload  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import key


def _perform(module: Any, who: Any, order_id: int, **more: Any) -> list[Any]:
    """주소를 거치지 않고 바로 부른다."""
    order, user = db_session.get(Order, order_id), who and db_session.get(User, who.id)
    return list(module.perform_drawing_transfer(db_session, order, order_id, user, who and who.id, **more))


def _both(transfer: Any, who: Any, order_id: int, **more: Any) -> dict[str, Any]:
    def run(module: Any) -> list[Any]:
        """요청 안에서 부른다."""
        with transfer.app.test_request_context("/"):
            return _perform(module, who, order_id, **more)

    return transfer.compare(lambda: run(old), lambda: run(new))


def test_arguments_and_defaults() -> None:
    def shape(module: Any) -> list[Any]:
        found = inspect.signature(module.perform_drawing_transfer).parameters.values()
        return [(one.name, one.kind, one.default) for one in found]

    assert shape(new) == shape(old) and new.DRAWING_TRANSFER_POLICY_ID == old.DRAWING_TRANSFER_POLICY_ID


@pytest.mark.parametrize("more", [
    {}, {"note": None, "mode": None, "files": None, "replace_target_keys": None, "replace_target_key": None},
    {"emergency_override": True, "override_reason": None}, {"ack_worked": "글자", "sheet_factories": None}])
@pytest.mark.parametrize("stage", ["DRAWING", "CONFIRM", "PRODUCTION"])
def test_called_with_little(transfer: Any, crew: Any, more: dict[str, Any], stage: str) -> None:
    _both(transfer, crew.drawer, drawn_order("CONFIRMED", crew.drawer, stage=stage), **more)
    _both(transfer, None, drawn_order("PENDING", crew.drawer, stage=stage), **more)


def test_caller_adds_to_the_document(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    seen = _both(transfer, crew.drawer, oid, files=sheets(oid, "s0"), prepare_structured=lambda doc: doc.update(더한_칸="값"))
    assert row(seen, oid)["더한_칸"] == "값"
    oid = drawn_order("PENDING", crew.drawer)
    seen = _both(transfer, crew.sales, oid, files=sheets(oid, "s0"), prepare_structured=lambda doc: doc.update(더한_칸="값"))
    assert "더한_칸" not in row(seen, oid)


@pytest.mark.parametrize("number", ["글자", None])
def test_sender_without_number(transfer: Any, crew: Any, number: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    who = SimpleNamespace(id=number, name="홍길동", role="ADMIN", team=None)

    def run(module: Any) -> list[Any]:
        """번호가 숫자가 아닌 사람으로 보낸다."""
        with transfer.app.test_request_context("/"):
            return list(module.perform_drawing_transfer(
                db_session, db_session.get(Order, oid), oid, who, crew.admin.id, files=sheets(oid, "s0")))

    transfer.compare(lambda: run(old), lambda: run(new))


def test_phone_notice_uses_the_same_session(transfer: Any, crew: Any) -> None:
    for module in (push_sender, new_after):
        transfer.patch.setattr(module, "enqueue_push_for_notification",
                               lambda number, db=None: transfer.trace.append(["폰", number, db is db_session]))
    oid = drawn_order("PENDING", crew.drawer)
    seen = _both(transfer, crew.drawer, oid, files=sheets(oid, "s0"))
    assert ["폰", seen["tables"]["notifications"][0]["id"], True] in seen["trace"]


@pytest.mark.parametrize("more", [
    {"mode": "replace_all", "replace_target_key": "s1"}, {"mode": "replace", "replace_target_key": " s1 "},
    {"mode": None, "replace_target_key": "s1"}, {"mode": "REPLACE", "replace_target_key": "s1", "replace_target_keys": ["s1", "s0"]},
    {"mode": "REPLACE", "replace_target_key": "s1", "replace_target_keys": ["s0"]}])
def test_drawings_to_replace(transfer: Any, crew: Any, more: dict[str, Any]) -> None:
    oid = drawn_order("TRANSFERRED", crew.drawer, sheets=3)
    more = {**more, "replace_target_key": more["replace_target_key"].replace("s1", key(oid, "s1")),
            "replace_target_keys": [key(oid, name) for name in more.get("replace_target_keys", [])]}
    _both(transfer, crew.drawer, oid, files=[upload(oid, "a")], **more)


def test_manager_without_a_reason(transfer: Any, crew: Any) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    seen = _both(transfer, crew.chief, oid, files=sheets(oid, "s0"), emergency_override=True, override_reason=None)
    assert seen["answer"][1] == 403


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_sender_and_login_are_different_people(transfer: Any, crew: Any, stage: str) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage=stage)

    def run(module: Any) -> list[Any]:
        """권한을 보는 사람과 기록에 남을 사람의 번호를 다르게 준다."""
        with transfer.app.test_request_context("/"):
            return list(module.perform_drawing_transfer(
                db_session, db_session.get(Order, oid), oid, db_session.get(User, crew.drawer.id), crew.admin.id,
                files=sheets(oid, "s0"), note="고침"))

    transfer.compare(lambda: run(old), lambda: run(new))
