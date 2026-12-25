"""같은 임시본을 옛 함수와 새 함수에 하나씩 주고, 겉으로 드러난 것을 모아 견주는 도우미."""

from __future__ import annotations

import copy
import hashlib
import json
import logging
import re
from contextlib import ExitStack
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g, session
from sqlalchemy import event

import app as _app  # noqa: F401 — 앱을 먼저 불러와야 서로 물고 돌지 않는다
import foms.api.drawing.erp_orders_drawing as old_transfer
import foms.api.drawing.wizard as old
import foms.areas.drawing_handoff.service.transfer_after as new_transfer
import foms.areas.drawing_wizard.routes.pending as new
import foms.areas.drawing_wizard.service.common as new_common
import foms.areas.drawing_wizard.service.pending_versions as new_versions
from db import Base, db_session
from foms.areas.drawing_wizard.service import pending_delete as new_delete
from foms.services.datetime_kst import now_utc_naive
from foms.services.notifications import push_sender
from foms.services.orders import revision
from models import DrawingWizardPending, Order, OrderAttachment, User
from tests.areas.drawing_wizard.world import order as make_order
from tests.areas.drawing_wizard.world import person, text
from tests.support.drawing_new_names import name_in

OLD = SimpleNamespace(name="옛것", view=old, storage=[old], lock=old, transfer=old_transfer, snapshot=old, delete=old)
NEW = SimpleNamespace(name="새것", view=new, storage=[new, new_versions], lock=new_common, transfer=new_transfer,
                      snapshot=new_versions, delete=new_delete)
DRAWN = [{"id": "o1", "type": "line", "pts": [0, 0, 10, 10]}]
GET, DELETE, SEND = ("api_get_drawing_wizard_pending", "api_delete_drawing_wizard_pending",
                     "api_post_drawing_wizard_transfer_pending")
VERSIONS, CONTENT = "api_get_drawing_wizard_versions", "api_get_drawing_wizard_version_content"
#: 다른 표의 줄 번호가 든 칸과 그 표.
POINTS_TO = {"order_event_id": "order_events", "wizard_pending_id": "drawing_wizard_pending",
             "notification_id": "notifications", "notification_event_id": "notification_events",
             "attachment_id": "order_attachments"}


#: 저장할 때 뜬 지문과 그 전 글.
_HASHED: dict[str, str] = {}


@pytest.fixture(autouse=True)
def _remember_hashes(monkeypatch: Any) -> None:
    """저장할 때 지문을 뜨는 글을 기억해 둔다."""
    def sha256(raw: bytes) -> Any:
        found = hashlib.sha256(raw)
        _HASHED[found.hexdigest()] = raw.decode()
        return found
    monkeypatch.setattr(revision, "hashlib", SimpleNamespace(sha256=sha256))


@pytest.fixture(autouse=True)
def _far_order_numbers(app: Any) -> None:
    """주문 번호를 멀리 띄운다. 1 · 2 번이면 판 번호나 장수와 섞여 자리 글로 바꿀 수 없다."""
    db_session.add(Order(id=900_000, customer_name="CLAUDE-TEST-자리", phone="", address="",
                         product="", received_date="2026-01-01"))
    db_session.commit()


class _Storage:
    """올리기 · 지우기를 차례대로 적는 가짜 저장소."""

    def __init__(self, events: list[Any], case: dict[str, Any]) -> None:
        self.events, self.case = events, case

    def upload_file(self, file_obj: Any, filename: str, folder: str) -> dict[str, Any]:
        """올린 이름과 내용을 적는다."""
        self.events.append(["올림", folder, filename, file_obj.filename, file_obj.read().decode()])
        if self.case.get("upload_fails"):
            return {"success": False}
        return {"success": True, "key": f"{folder}/{filename}"}

    def delete_file(self, key: str) -> bool:
        """지운 자리를 적는다."""
        self.events.append(["지움", key])
        if self.case.get("delete_fails"):
            raise OSError("저장소가 답하지 않음")
        return True

    def read_file_bytes(self, key: str) -> bytes | None:
        """정해 둔 내용을 준다."""
        self.events.append(["읽음", key])
        return self.case.get("content")


class _NoRollback:
    """되돌리기만 넘어지는 세션."""

    def __getattr__(self, name: str) -> Any:
        return getattr(db_session, name)

    def rollback(self) -> None:
        """넘어진다."""
        raise OSError("되돌리지 못함")


def _item(oid: int, name: str, **more: Any) -> dict[str, Any]:
    return {"key": f"orders/{oid}/drawing_wizard/exports/{name}.png", "filename": f"{name}.png",
            "at": "2026-03-02 10:00", "sheet_name": f"{name} 이름", **more}


def _document(oid: int, case: dict[str, Any], who: Any) -> Any:
    """주문 문서. ``pending`` 은 임시본이 있는 시트 이름들, ``blank`` 는 그림이 없는 시트들이다."""
    names = case.get("sheets", ["s-1", "s-2", "s-3"])
    pending = {name: _item(oid, name) for name in case.get("pending", ["s-1", "s-2"])}
    sheets = [{"id": name, "name": f"{name} 시트", "objects": [] if name in case.get("blank", ()) else DRAWN}
              for name in names]
    found = {
        "parties": {"customer": {"name": "CLAUDE-TEST-손님"}, "manager": {"name": "홍길동"}},
        "workflow": {"stage": case.get("stage", "DRAWING")},
        "assignments": {"drawing_assignee_user_ids": [who.id] if case.get("assigned", case["do"] == SEND) else []},
        "drawing_status": case.get("drawing_status", "IN_PROGRESS"),
        "drawing_wizard": {"v": 1, "sheets": sheets, "pending": pending, "memo": "남겨 둘 값"},
    }
    if "current" in case:
        found["drawing_current_files"] = [_item(oid, f"{name}-old", sheet_id=name, sig="v1:aa") for name in case["current"]]
    if "versions" in case:
        folder = f"orders/{oid}/drawing_wizard/versions"
        found["drawing_wizard"]["versions"] = [
            {"v": n, "sheet_id": "s-1", "key": f"{folder}/v{n}_s-1.json"} for n in range(1, case["versions"] + 1)]
    if "change" in case:
        found = case["change"](found, oid) or found
    return json.dumps(found, ensure_ascii=False) if case.get("as_text") else found


def _seed(case: dict[str, Any], who: Any) -> int:
    stage = case.get("stage", "DRAWING")
    oid = make_order({}, name="CLAUDE-TEST-손님", status=stage, erp_stage_code=stage, **case.get("order", {}))
    row = db_session.get(Order, oid)
    row.structured_data = _document(oid, case, who)
    if "attached" in case:
        other = make_order({}, name="CLAUDE-TEST-다른손님") if case["attached"].get("other") else oid
        found = OrderAttachment(order_id=other, filename="도면.png", file_type="image", category="drawing",
                                storage_key=case["attached"]["key"])
        db_session.add(found)
        db_session.flush()
        changed = copy.deepcopy(row.structured_data)
        changed["drawing_wizard"]["sheets"][0]["attachment_id"] = found.id
        row.structured_data = changed
    if "row" in case:
        db_session.add(DrawingWizardPending(order_id=oid, object_key=_item(oid, "s-1")["key"], state=case["row"],
                                            row_version=4, expires_at=now_utc_naive()))
    db_session.commit()
    return oid


def _last_ids() -> dict[str, int]:
    """표마다 지금 마지막 줄 번호."""
    return {table.name: max((i for (i,) in db_session.execute(table.select().with_only_columns(table.c.id))), default=0)
            for table in Base.metadata.sorted_tables if "id" in table.c and str(table.c.id.type) in ("INTEGER", "BIGINT")}


def _new_rows(before: dict[str, int]) -> dict[str, Any]:
    """그 뒤에 생긴 모든 줄. 줄 번호는 몇 번째 새 줄인지로 바꾼다."""
    found = {}
    for table in Base.metadata.sorted_tables:
        if table.name not in before:
            continue
        rows = [dict(r) for r in db_session.execute(
            table.select().where(table.c.id > before[table.name]).order_by(table.c.id)).mappings()]
        for row in rows:
            for column in row:
                pointed = table.name if column == "id" else POINTS_TO.get(column)
                if pointed and isinstance(row[column], int):
                    row[column] = f"<{pointed} {row[column] - before[pointed]}>"
        if rows:
            found[table.name] = rows
    return found


def _plain(value: Any, oid: int, before: dict[str, int], name: str = "") -> Any:
    """주문 · 임시본 · 첨부 번호와 때를 자리 글로 바꾼다. 글자와 숫자는 서로 다른 자리 글이 된다."""
    if isinstance(value, dict):
        return {_plain(key, oid, before): _plain(one, oid, before, key) for key, one in value.items()}
    if isinstance(value, list):
        return [_plain(one, oid, before, name) for one in value]
    table = {"pending_id": "drawing_wizard_pending", "attachment_id": "order_attachments"}.get(name)
    if type(value) is int:
        if value == oid:
            return "<주문 번호>"
        if name == "order_id" and value == oid + 1:
            return "<다른 주문 번호>"
        return f"<{table} {value - before[table]}>" if table else value
    if not isinstance(value, str):
        return value
    if value in _HASHED:  # 주문 번호가 섞인 지문이라 지문을 뜨기 전 글로 견준다
        return ["지문", _plain(_HASHED[value], oid, before)]
    if re.fullmatch(r"[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}", value):
        return "<아무 번호>"
    out = re.sub(rf"(?<!\d){oid}(?!\d)", "<주문>", value)
    out = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?([+-]\d\d:\d\d|Z)?", "<때>", out)
    return re.sub(r"(?<=wizdel:)\d+", lambda m: f"<{int(m[0]) - before['drawing_wizard_pending']}>", out)


def _shown(value: Any, oid: int, before: dict[str, int]) -> str:
    """키 차례까지 견주려고 글자로 만든다."""
    return json.dumps(_plain(json.loads(text(value)), oid, before), ensure_ascii=False)


def _patch(patch: Any, side: SimpleNamespace, case: dict[str, Any], events: list[Any]) -> None:
    """저장소와 바깥 알림을 적기만 하게 바꾸고, 정했으면 그 자리에서 넘어지게 한다."""
    for module in side.storage:
        patch.setattr(module, "get_storage", lambda: _Storage(events, case))
    for name in ("enqueue_push_for_notification", "emit_erp_notification_to_users"):
        for module in (side.transfer, push_sender):
            if hasattr(module, name):
                patch.setattr(module, name, lambda *_a, name=name, **_k: events.append(name))
    lock = side.lock.lock_order_row
    patch.setattr(side.lock, "lock_order_row", lambda *a: (events.append("잠금"), lock(*a))[1])
    if case.get("crash"):
        def crash(*_a: Any, **_k: Any) -> None:
            raise RuntimeError("하다가 넘어짐")
        for name in ("_audit_wizard", "_alive_pending_list"):
            patch.setattr(side.view, name_in(side.view, name), crash)
    if case.get("no_rollback"):
        patch.setattr(side.view, "get_db", _NoRollback)


def _call(app: Any, side: SimpleNamespace, oid: int, who: Any, case: dict[str, Any]) -> list[Any]:
    """주소 함수를 부르고 상태 번호와 답을 준다."""
    path = f"/api/orders/{oid}/x" + case.get("query", "").format(oid=oid)
    sent = {"data": case["raw"], "content_type": "application/json"} if "raw" in case else {"json": case.get("body", {})}
    args = [case.get("sheet", "s-1")] if case["do"] == DELETE else []
    with app.test_request_context(path, method="POST", **sent):
        if who is not None and not case.get("logged_out"):
            g.current_user = db_session.get(User, who.id)
            session["user_id"] = who.id
        answer = app.make_response(getattr(side.view, case["do"])(case.get("number", oid), *args))
    return [answer.status_code, answer.get_json(silent=True) or answer.get_data(as_text=True)]


def _run(app: Any, monkeypatch: Any, caplog: Any, side: SimpleNamespace, case: dict[str, Any]) -> dict[str, str]:
    """한쪽으로 하고 겉으로 드러난 것을 모두 모은다."""
    who = case["user"]
    before = _last_ids()
    oid = _seed(case, who)
    events: list[Any] = []
    caplog.clear()

    def committed(_session: Any) -> None:
        events.append("커밋")

    def undone(_session: Any) -> None:
        events.append("되돌림")

    with monkeypatch.context() as patch, caplog.at_level(logging.WARNING), ExitStack() as after:
        _patch(patch, side, case, events)
        now = db_session()
        for name, listen in (("after_commit", committed), ("after_rollback", undone)):
            event.listen(now, name, listen)
            after.callback(event.remove, now, name, listen)
        answer = _call(app, side, oid, who, case)
    db_session.rollback()
    db_session.expire_all()
    logs = [[r.levelname, r.getMessage()] for r in caplog.records if r.name.startswith("foms")]
    # 새 코드는 넘어진 까닭을 모두 자세히 남긴다.
    if side is NEW:
        assert all(r.exc_info for r in caplog.records if " failed" in r.getMessage() and "drawing_wizard" in r.name)
    seen = {"answer": answer, "events": events, "rows": _new_rows(before), "logs": logs}
    return {name: _shown(value, oid, before) for name, value in seen.items()}


def _same(app: Any, monkeypatch: Any, caplog: Any, case: dict[str, Any]) -> dict[str, Any]:
    """옛것과 새것이 같은지 보고, 새것의 결과를 풀어서 준다."""
    case = {**case, "user": person(*case.get("who", ("STAFF", "DRAWING")))}
    seen = [_run(app, monkeypatch, caplog, side, case) for side in (OLD, NEW)]
    assert seen[1] == seen[0]
    return {name: json.loads(value) for name, value in seen[1].items()}


def _saved(seen: dict[str, Any]) -> Any:
    return seen["rows"]["orders"][0]["structured_data"]
