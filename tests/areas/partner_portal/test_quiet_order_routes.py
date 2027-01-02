"""협력사 파일 올리기 · 고치기 거절 · 지우기 거절이 옛 코드와 새 코드에서 같은지 본다."""

from __future__ import annotations

import logging
from types import SimpleNamespace

import pytest
from sqlalchemy.exc import SQLAlchemyError

from foms.api import partner as old_api
from foms.api.partner import order_delete as old_delete
from foms.api.partner import statements as old_statements
from foms.areas.partner_portal.routes import order_delete as new_delete
from foms.areas.partner_portal.routes import orders as new_api
from foms.areas.partner_portal.routes import statement_api as new_statements
from foms.services.orders.revision import RevisionConflictError
from tests.areas.partner_portal.routes_kit import (
    boom,
    form_request,
    json_request,
    order_of,
    outside_for,
    status_of,
)
from tests.security.partner_fixtures import world  # noqa: F401

UPLOAD = (old_api.upload_file, new_api.upload_file)
ONE_MB = 1024 * 1024
UPLOADS = {
    "no_kind": ([], [("file", "a.jpg", b"x")], 400),
    "no_file": ([("kind", "photo")], [], 400),
    "bad_item": ([("kind", "photo"), ("item_index", "9")], [("file", "a.jpg", b"x")], 400),
    "heic": ([("kind", "photo")], [("file", "a.heic", b"not a picture")], 400),
    "extension": ([("kind", "photo")], [("file", "a.exe", b"x")], 400),
    "no_extension": ([("kind", "draft")], [("file", "abc", b"x")], 400),
    "too_big": ([("kind", "photo")], [("file", "a.jpg", b"x" * (ONE_MB + 1))], 400),
    "ok": ([("kind", "photo"), ("item_index", "0")], [("file", "a.jpg", b"x")], 200),
    "ok_draft": ([("kind", "draft")], [("file", "a.pdf", b"x")], 200),
}


@pytest.mark.parametrize("case", sorted(UPLOADS))
def test_upload(app, world, case):
    fields, files, status = UPLOADS[case]
    order_id = order_of(app, world)
    outside = outside_for(app)
    if case == "too_big":
        outside.twin.swap("foms.api.files.common:get_erp_media_max_size", lambda _name: ONE_MB)
    seen, _events = outside.same(UPLOAD, order_id, request=form_request(fields, files), user_id=world["partner_a"])
    assert status_of(seen) == status
    if case == "too_big":
        assert "최대 1MB" in seen.result.get_json()["error"]


@pytest.mark.parametrize("state, who, status", [("new", "partner_b", 404), ("sent", "partner_a", 409)])
def test_upload_refused_before_reading(app, world, state, who, status):
    order_id = order_of(app, world, state)
    outside = outside_for(app)
    request = form_request([("kind", "photo")], [("file", "a.jpg", b"x")])
    seen, events = outside.same(UPLOAD, order_id, request=request, user_id=world[who])
    assert status_of(seen) == status and events == []


@pytest.mark.parametrize("fail_at, status", [("storage", 502), ("row", 500)])
def test_upload_failures(app, world, fail_at, status, caplog):
    order_id = order_of(app, world)
    outside = outside_for(app)
    if fail_at == "storage":
        outside.storage.upload_answer = {"success": False}
    else:
        outside.twin.swap("foms.services.orders.item_identity:resolve_active_item_id", boom(RuntimeError("DB 끊김")))
    request = form_request([("kind", "photo")], [("file", "a.jpg", b"x")])
    caplog.set_level(logging.ERROR)
    caplog.clear()
    seen, _events = outside.same(UPLOAD, order_id, request=request, user_id=world["partner_a"])
    assert status_of(seen) == status
    said = [one.getMessage().split("\n")[0] for one in caplog.records]
    assert said[:len(said) // 2] == said[len(said) // 2:]


EDITS = {
    "items": ((old_api.update_items, new_api.update_items), "items_edit", "update_partner_items"),
    "info": ((old_api.update_info, new_api.update_info), "info_edit", "update_partner_info"),
}


@pytest.mark.parametrize("edit", sorted(EDITS))
def test_edit_when_someone_else_saved_first(app, world, edit):
    pair, module, name = EDITS[edit]
    order_id = order_of(app, world)
    outside = outside_for(app)
    for place in ("foms.services.partners", "foms.areas.partner_portal.service"):
        outside.twin.swap(f"{place}.{module}:{name}", boom(RevisionConflictError({order_id: 2})))
    seen, _events = outside.same(pair, order_id, request=json_request({}), user_id=world["partner_a"])
    assert status_of(seen) == 409


@pytest.mark.parametrize("edit", sorted(EDITS))
def test_edit_of_another_company(app, world, edit):
    pair = EDITS[edit][0]
    order_id = order_of(app, world)
    outside = outside_for(app)
    seen, _events = outside.same(pair, order_id, request=json_request({}), user_id=world["partner_b"])
    assert status_of(seen) in (400, 404)


def test_delete_when_someone_else_saved_first(app, world):
    order_id = order_of(app, world)
    outside = outside_for(app)
    for place in ("foms.services.partners", "foms.areas.partner_portal.service"):
        outside.twin.swap(f"{place}.order_delete:delete_partner_order", boom(RevisionConflictError({order_id: 2})))
    pair = (old_delete.delete_order, new_delete.delete_order)
    seen, _events = outside.same(pair, order_id, request=json_request({"reason": "잘못 넣음"}),
                                 user_id=world["partner_a"])
    assert status_of(seen) == 409


STATEMENT = ("foms.services.partners.statement_partner", "foms.areas.partner_bills.service.statement_partner")


@pytest.mark.parametrize("name, pair", [("ack", (old_statements.api_ack, new_statements.api_ack)),
                                        ("ask", (old_statements.api_ask, new_statements.api_ask))])
def test_statement_when_database_fails(app, world, name, pair):
    """새 코드는 여기서 오류 기록을 한 줄 더 남긴다. 답 · 저장한 줄 · 되돌리는 차례는 같다."""
    statement = SimpleNamespace(id=7, partner_org_id=world["org_a"], order_id=1, doc_no="2026-001")
    outside = outside_for(app)
    for place in STATEMENT:
        outside.twin.swap(f"{place}:visible_statement", lambda *_args: statement)
        outside.twin.swap(f"{place}:{name}", boom(SQLAlchemyError("DB 끊김")))
    seen, _events = outside.same(pair, 7, request=json_request({"text": "금액 확인"}), user_id=world["partner_a"])
    assert status_of(seen) == 500
