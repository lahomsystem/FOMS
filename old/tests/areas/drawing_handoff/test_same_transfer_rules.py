"""바뀐 도면을 세는 작은 함수와, 다른 구역에 넘기는 값이 옛것과 같은지 본다."""

from __future__ import annotations

import copy
import itertools
import json
import random
from types import SimpleNamespace
from typing import Any

import pytest
from flask import session

import foms.api.drawing.erp_orders_drawing as old
import foms.areas.drawing_handoff.routes.transfer as new_routes
import foms.areas.drawing_handoff.service.transfer_hotfix as new_hotfix
import foms.areas.drawing_handoff.service.transfer_job as new_job
import foms.areas.drawing_handoff.service.transfer_plan as new_plan
import foms.services.orders.drawing_transfer_plan as old_plan
from db import db_session
from foms.areas.drawing_handoff.queries.transfer import add_drawing_attachments
from foms.services.notifications import remake_notice
from foms.services.notifications.drawing_notice_target import ADMIN_HANDLED_MANAGER_KEYWORD
from models import OrderAttachment
from tests.areas.drawing_handoff.transfer_sides import crew, drawn_order, sheets, transfer  # noqa: F401 — 준비물
from tests.support.drawing_fix_transfer_seed import key, put_mark, seed_pending
from tests.support.drawing_new_names import in_code
from tests.support.short_ids import short


def _drawings(pick: random.Random, *, odd: bool) -> list[Any]:
    """열쇠와 시트가 가끔 겹치는 도면 목록. ``odd`` 면 망가진 항목도 섞는다."""
    out: list[Any] = [
        {"key": pick.choice("abcdefgh") * 2, **pick.choice([{}, {"sheet_id": pick.choice(["s0", "s1", "s2", ""])}])}
        for _ in range(pick.randint(0, 5))]
    if odd and pick.random() < .4:
        out.insert(pick.randint(0, len(out)), pick.choice([None, {}, "글자", {"key": None}, {"key": 7}, {"key": " aa "}]))
    return out


def _answer(function: Any, *args: Any) -> str:
    """답을 글로 적는다. 넘어지면 넘어진 까닭의 종류를 적는다."""
    try:
        got = function(*copy.deepcopy(args))
    except Exception as exc:  # noqa: BLE001 — 옛것과 똑같이 넘어지는지도 본다
        return type(exc).__name__
    return json.dumps(sorted(got) if isinstance(got, set) else got, ensure_ascii=False)


def test_counting_changed_drawings() -> None:
    pick = random.Random(7)
    seen = set()
    for _ in range(6000):
        was, now = _drawings(pick, odd=True), _drawings(pick, odd=True)
        pairs = {pick.choice("abcdefgh") * 2: pick.choice("abcdefgh") * 2 for _ in range(pick.randint(0, 3))}
        for name, args in (("changed_numbers", (was, now, pairs)), ("changed_old_entries", (was, now)),
                           ("touched_idents", (was, now)), ("is_manual_file", (pick.choice([None, "글자", *was]),))):
            got = _answer(getattr(new_plan, name), *args)
            assert got == _answer(getattr(old_plan, name), *args), (name, args)
            seen.add((name, got[:1]))
    assert {name for name, first in seen if first in "[{tf"} == {
        "changed_numbers", "changed_old_entries", "touched_idents", "is_manual_file"}


def test_pairs_of_same_sheets() -> None:
    pick = random.Random(8)
    for _ in range(3000):
        was, now = _drawings(pick, odd=True), _drawings(pick, odd=False)
        found = []
        for module in (old_plan, new_plan):
            plan = module.FilePlan([], "", False, False, [])
            module._pair_same_sheets(plan, copy.deepcopy(was), copy.deepcopy(now))
            found.append(plan.pairs)
        assert found[0] == found[1], (was, now)


NUMBERS = [None, [], [2], [3, 1], ["2", 4]]


def test_words_about_changes() -> None:
    for replaced, added, removed in itertools.product(NUMBERS, repeat=3):
        for changed in ({"replaced": replaced, "added": added, "removed": removed}, {"added": added}, {}, None):
            for name in ("changed_words", "changed_line"):
                assert _answer(getattr(new_plan, name), changed) == _answer(getattr(old_plan, name), changed)
            for note in (None, "", "  ", " 상판을 줄임 ", 7):
                assert _answer(new_plan.changed_detail, changed, note) == _answer(old_plan.changed_detail, changed, note)


def test_way_to_send_saved_sheets() -> None:
    for mode, status in itertools.product(("", None, "APPEND", "REPLACE"), ("", "PENDING", "TRANSFERRED", "CONFIRMED")):
        assert new_plan.pending_send_mode(mode, status) == old_plan.pending_send_mode(mode, status)
    files = [{"key": "a"}, None]
    assert vars(new_plan.keep_current_plan(files)) == vars(old_plan.keep_current_plan(files))


@pytest.mark.parametrize("cycle", [
    None, {}, {"no": None, "items": None}, {"no": "3", "items": [{"name": "붙박이장"}, {"name": None}, {}, "글자", {"name": 7}]}])
@pytest.mark.parametrize("breaks", [False, True])
def test_remake_notice(monkeypatch: pytest.MonkeyPatch, cycle: Any, breaks: bool) -> None:
    told: list[Any] = []

    def notify(*args: Any, **kwargs: Any) -> None:
        told.append((args, kwargs))
        if breaks:
            raise RuntimeError("지어낸 오류")

    monkeypatch.setattr(remake_notice, "notify", notify)
    order = SimpleNamespace(structured_data={})
    for module in (old, new_hotfix):
        monkeypatch.setattr(module.remake_state, "current_cycle", lambda _document: cycle)
        in_code(module, "_notify_remake_to_factory")("디비", order, 5)
    assert len(told) == 2 and told[0] == told[1]


def test_marks_of_direct_confirm() -> None:
    assert new_hotfix.DRAWING_HOTFIX_AUTO_CONFIRM == old.DRAWING_HOTFIX_AUTO_CONFIRM
    assert new_hotfix.DRAWING_HOTFIX_CONFIRM_NOTE == old.DRAWING_HOTFIX_CONFIRM_NOTE


@pytest.mark.parametrize("note", [{}, {"note": "AS 도면"}])
@pytest.mark.parametrize("headers", [{}, {"If-Match": '"3"', "Idempotency-Key": "b" * 40}])
def test_after_service_values(
        app: Any, crew: Any, monkeypatch: pytest.MonkeyPatch, note: dict[str, str], headers: dict[str, str]) -> None:
    """옛 함수는 요청 머리글을 스스로 읽었다. 새 함수는 받아서 쓰므로 빠뜨리지 않고 넘기는지 본다."""
    oid = drawn_order("CONFIRMED", crew.drawer, stage="COMPLETED")
    seed_pending(oid, "s0")
    given: list[Any] = []

    def spy(_db: Any, order: Any, user: Any, text: str, **kwargs: Any) -> Any:
        given.append((order.id, user.id, text, kwargs))
        return {"success": True}, 200

    monkeypatch.setattr(new_routes, "transfer_pending_as", spy)
    drawer_id = crew.drawer.id
    with app.test_request_context(
            f"/api/orders/{oid}/transfer-drawing", method="POST", json={"pending_sheet_ids": ["s0"], **note}, headers=headers):
        session["user_id"] = drawer_id
        new_routes.api_order_transfer_drawing.__wrapped__(oid)
    assert given == [(oid, drawer_id, note.get("note", ""), {
        "if_match": headers.get("If-Match"), "idempotency_key": headers.get("Idempotency-Key")})]


@pytest.mark.parametrize("raw,wanted", [
    (None, {}), ("", {}), (7, {}), ([], {}), ("{망가짐", {}), ('{"drawing_status": "PENDING"}', {"drawing_status": "PENDING"})])
def test_document_kept_as_text(raw: Any, wanted: dict[str, Any]) -> None:
    """옛 함수 한가운데 있던 갈래라 따로 부를 수 없어 답을 적어 두었다."""
    assert new_job.read_document(SimpleNamespace(structured_data=raw)) == wanted


@pytest.mark.parametrize("stage,status", [("DRAWING", "PENDING"), ("CONFIRM", "TRANSFERRED"), ("CONFIRM", "CONFIRMED")])
def test_factory_work_left_on_earlier_stage(transfer: Any, crew: Any, stage: str, status: str) -> None:
    """공장이 손댄 뒤 앞 단계로 돌아온 주문은 공장에 되묻지 않고 보낸다."""
    oid = drawn_order(status, crew.drawer, stage=stage, sheets=2)
    put_mark(oid, key(oid, "s0"), "edge", "DONE", name="김철수", sheet_id="s0")
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "mode": "APPEND", "sheet_factories": "글자"})
    assert seen["answer"][0][0] == 200, seen["answer"]


@pytest.mark.parametrize("filename", [None, "", "  ", " 도면.png ", "가" * 300 + ".png", "도면.pdf"], ids=short)
def test_drawings_become_attachments(transfer: Any, crew: Any, filename: str | None) -> None:
    oid = drawn_order("PENDING", crew.drawer)
    db_session.add(OrderAttachment(
        order_id=oid, filename="사진.png", file_type="image", category="photo", storage_key="둘/사진.png", file_size=3))
    db_session.commit()
    files = [{"key": " 하나/둘/셋.png ", "filename": filename}, {"key": "둘/사진.png"}, {"key": "하나/둘/셋.png", "filename": "또.png"}]

    def old_side() -> None:
        old._register_transfer_drawing_files(
            db_session, {}, oid, crew.drawer.id, new_files=files, old_files=[], updated_files=files, now_str="")
        db_session.commit()

    def new_side() -> None:
        add_drawing_attachments(db_session, oid, crew.drawer.id, files)
        db_session.commit()

    lines = transfer.compare(old_side, new_side)["tables"]["order_attachments"]
    assert [line["category"] for line in lines if line["order_id"] == oid] == ["drawing", "drawing"]


@pytest.mark.parametrize("stage", ["DRAWING", "PRODUCTION"])
def test_order_the_admins_handle(transfer: Any, crew: Any, stage: str) -> None:
    oid = drawn_order("CONFIRMED", crew.drawer, stage=stage, extra={"parties": {"manager": {"name": ADMIN_HANDLED_MANAGER_KEYWORD}}})
    seen = transfer.send(crew.drawer, oid, {"files": sheets(oid, "s0"), "note": "고침", "mode": "APPEND"})
    assert "ADMIN" in [n["target_role"] for n in seen["tables"]["notifications"]]
