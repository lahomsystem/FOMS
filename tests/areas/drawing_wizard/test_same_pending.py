"""보내기 전 임시본을 보고 · 지우고 · 보내는 일을 옛 함수와 새 함수에 똑같이 시키고 겉으로 드러난 것을 견준다.

견주는 것: 답 · 새로 생긴 모든 줄(주문 문서 · 파일 삭제 예약 · 주문 기록 · 알림 · 감사 기록) · 저장소에 한 일과 커밋의 차례 · 남긴 기록.
두 쪽에 같은 꼴의 주문을 하나씩 준다. 줄 번호와 때는 다를 수밖에 없어, 번호는 몇 번째 줄인지로 바꿔 견준다.
"""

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
            patch.setattr(side.view, name, crash)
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


def _no_pending(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["pending"] = ["꼴이 틀림"]


def _odd_items(found: dict[str, Any], oid: int) -> None:
    """꼴이 틀린 임시본과 지문이 있는 임시본."""
    found["drawing_wizard"]["pending"].update({
        "bad": "글", "empty": {"key": "  "}, "bare": {"key": f"orders/{oid}/drawing_wizard/exports/bare.png"},
        "good-sig": _item(oid, "g", sig=" v1:ab.9 "), "bad-sig": _item(oid, "b", sig="엉터리")})
    found["drawing_current_files"] = ["글", {"key": "k"}, {"key": "k2", "sheet_id": "s-1", "sig": "v1:zz"},
                                      {"key": "k3", "sheet_id": "s-2"}]


def _foreign_key(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["pending"]["s-1"]["key"] = "orders/1/drawing_wizard/exports/x.png"


def _empty_key(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["pending"]["s-1"]["key"] = " "


def _attachment(value: Any) -> Any:
    def change(found: dict[str, Any], _oid: int) -> None:
        found["drawing_wizard"]["sheets"][0]["attachment_id"] = value
    return change


def _no_wizard(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"] = "글"


def _no_sheets(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["sheets"] = None


def _odd_versions(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["versions"] = "글"


def _pictures(found: dict[str, Any], _oid: int) -> None:
    found["drawing_wizard"]["versions"] = ["글", {"v": 7}, *[{"v": 1, "key": f"옛-{n}"} for n in range(29)]]


CHECKS = {
    "목록": ({"do": GET, "change": _odd_items}, 200),
    "글자로 든 문서": ({"do": GET, "as_text": True}, 200),
    "꼴이 틀린 임시본": ({"do": GET, "change": _no_pending}, 200),
    "마법사 자료 없음": ({"do": GET, "change": _no_wizard}, 200),
    "생산팀도 목록을 봄": ({"do": GET, "who": ("STAFF", "PRODUCTION")}, 200),
    "목록 - 없는 주문": ({"do": GET, "number": 12345}, 404),
    "지난 판 목록": ({"do": VERSIONS, "versions": 3}, 200),
    "지난 판이 없음": ({"do": VERSIONS}, 200),
    "지난 판 꼴이 틀림": ({"do": VERSIONS, "change": _odd_versions}, 200),
    "지난 판 - 마법사 자료 없음": ({"do": VERSIONS, "change": _no_wizard}, 200),
    "지난 판 - 없는 주문": ({"do": VERSIONS, "number": 12345}, 404),
}
_FOLDER = "?key=orders/{oid}/drawing_wizard/versions/"
CONTENTS = {
    "내용": ({"query": _FOLDER + "v1.json", "content": '{"id": "가"}'.encode()}, 200),
    "자리를 안 적음": ({}, 400),
    "위 폴더로 나감": ({"query": _FOLDER + "../x"}, 400),
    "맨 위부터 적음": ({"query": "?key=/orders/x"}, 400),
    "다른 주문": ({"query": "?key=orders/1/drawing_wizard/versions/v1.json"}, 400),
    "임시본 폴더": ({"query": "?key=orders/{oid}/drawing_wizard/exports/a.png"}, 400),
    "파일이 없음": ({"query": _FOLDER + "v1.json"}, 404),
    "읽을 수 없음": ({"query": _FOLDER + "v1.json", "content": b"\xff\xfe"}, 500),
    "json 이 아님": ({"query": _FOLDER + "v1.json", "content": b"{"}, 500),
    "지운 주문": ({"query": _FOLDER + "v1.json", "content": b"{}", "order": {"is_erp_order": False}}, 404),
}


@pytest.mark.parametrize(("case", "status"), CHECKS.values(), ids=CHECKS)
def test_lists_are_the_same(app, monkeypatch, caplog, case, status):
    """임시본 목록과 지난 판 목록의 답이 같고 아무것도 바꾸지 않는다."""
    seen = _same(app, monkeypatch, caplog, case)
    assert seen["answer"][0] == status
    assert "커밋" not in seen["events"]


@pytest.mark.parametrize(("case", "status"), CONTENTS.values(), ids=CONTENTS)
def test_version_content_is_the_same(app, monkeypatch, caplog, case, status):
    """지난 판 내용은 그 주문의 지난 판 폴더 안에서만 읽는다."""
    seen = _same(app, monkeypatch, caplog, {"do": CONTENT, **case})
    assert seen["answer"][0] == status
    assert (["읽음"] == [e[0] for e in seen["events"]]) == ("content" in case and status != 404 or "파일" in str(seen["answer"][1]) and status == 404)


@pytest.mark.parametrize("do", [GET, DELETE, SEND, VERSIONS, CONTENT])
def test_needs_login(app, monkeypatch, caplog, do):
    """로그인하지 않으면 다섯 주소 모두 아무 일도 하지 않는다."""
    seen = _same(app, monkeypatch, caplog, {"do": do, "logged_out": True, "query": _FOLDER + "a", "content": b"{}"})
    assert seen["answer"][0] in (302, 401)
    assert seen["events"] == []


REFUSED = {
    "없는 주문": ({"number": 12345}, 404),
    "ERP 주문이 아님": ({"order": {"is_erp_order": False}}, 404),
    "생산팀": ({"who": ("STAFF", "PRODUCTION")}, 403),
    "영업팀": ({"who": ("STAFF", "SALES")}, 403),
    "보기만 하는 사람": ({"who": ("VIEWER", None)}, 403),
}


@pytest.mark.parametrize("do", [DELETE, SEND])
@pytest.mark.parametrize(("case", "status"), REFUSED.values(), ids=REFUSED)
def test_refused_the_same(app, monkeypatch, caplog, do, case, status):
    """못 하는 사람과 없는 주문은 두 주소가 똑같이 거절하고 아무것도 남기지 않는다."""
    seen = _same(app, monkeypatch, caplog, {"do": do, "assigned": False, **case})
    assert seen["answer"][0] == status
    assert seen["events"][0] == "잠금" and "커밋" not in seen["events"]
    assert "domain_side_effect_outbox" not in seen["rows"]


DELETES = {
    "한 장": ({}, 1),
    "관리자": ({"who": ("ADMIN", None)}, 1),
    "맡은 사람": ({"who": ("STAFF", "SALES"), "assigned": True}, None),
    "이미 적힌 임시본": ({"row": "READY"}, 1),
    "격리한 임시본": ({"row": "QUARANTINED"}, 1),
    "이미 지우는 중": ({"row": "DELETE_PENDING"}, 0),
    "이미 지운 그림": ({"row": "DELETED"}, 0),
    "다른 주문의 파일": ({"change": _foreign_key}, 0),
    "파일 자리가 빔": ({"change": _empty_key}, 0),
    "첨부도 함께": ({"attached": {"key": "orders/7/도면.png"}}, 2),
    "파일 자리가 없는 첨부": ({"attached": {"key": " "}}, 1),
    "다른 주문의 첨부": ({"attached": {"key": "orders/7/도면.png", "other": True}}, 1),
    "없는 첨부": ({"change": _attachment(987654)}, 1),
    "첨부 번호가 글자": ({"change": _attachment("3")}, 1),
    "첨부 번호가 참": ({"change": _attachment(True)}, 1),
    "첨부 번호가 0": ({"change": _attachment(0)}, 1),
    "시트가 없는 임시본": ({"sheets": ["s-2"]}, 1),
    "시트 목록이 없음": ({"change": _no_sheets}, 1),
}


@pytest.mark.parametrize(("case", "booked"), DELETES.values(), ids=DELETES)
def test_delete_is_the_same(app, monkeypatch, caplog, case, booked):
    """임시본을 빼고 파일 삭제를 예약한다. 저장소에서 바로 지우지 않고, 저장한 뒤 감사 기록이 한 번 더 커밋한다."""
    seen = _same(app, monkeypatch, caplog, {"do": DELETE, **case})
    if booked is None:
        return
    assert seen["answer"][0] == 200
    assert list(_saved(seen)["drawing_wizard"]["pending"]) == ["s-2"]
    assert [e for e in seen["events"] if e != "되돌림"] == ["잠금", "커밋", "커밋"]
    lines = seen["rows"].get("domain_side_effect_outbox", [])
    assert len(lines) == booked
    assert {line["effect_type"] for line in lines} <= {"STORAGE_DELETE"}
    assert "security_logs" in seen["rows"]


def test_attachment_goes_with_its_file_booking(app, monkeypatch, caplog):
    """이어진 첨부는 줄을 지우고 파일 삭제를 예약하며 시트에서 번호를 뗀다."""
    seen = _same(app, monkeypatch, caplog, {"do": DELETE, "attached": {"key": " orders/7/도면.png "}})
    assert "order_attachments" not in seen["rows"]
    assert "attachment_id" not in _saved(seen)["drawing_wizard"]["sheets"][0]
    lines = seen["rows"]["domain_side_effect_outbox"]
    assert [line["source_domain"] for line in lines] == ["WIZARD_PENDING", "ORDER_EVENT"]
    assert lines[1]["payload"] == {"object_key": "orders/7/도면.png", "order_id": "<주문>"} or \
        lines[1]["payload"]["object_key"] == "orders/7/도면.png"


def test_true_is_not_attachment_one(app, monkeypatch, caplog):
    """첨부 번호 자리에 참이 들어 있어도 1번 첨부로 읽어 지우지 않는다."""
    db_session.add(OrderAttachment(id=1, order_id=900_000, filename="도면.png", file_type="image", category="drawing",
                                   storage_key="orders/900000/도면.png"))
    db_session.commit()

    def take_first(found: dict[str, Any], oid: int) -> None:
        found["drawing_wizard"]["sheets"][0]["attachment_id"] = True
        db_session.get(OrderAttachment, 1).order_id = oid

    seen = _same(app, monkeypatch, caplog, {"do": DELETE, "change": take_first})
    assert seen["answer"][0] == 200 and len(seen["rows"]["domain_side_effect_outbox"]) == 1
    assert db_session.get(OrderAttachment, 1) is not None


@pytest.mark.parametrize("case", [{"sheet": "없음"}, {"change": _no_pending}, {"change": _no_wizard}, {"pending": []},
                                  {"change": lambda found, _oid: found["drawing_wizard"]["pending"].update({"s-1": "글"})}],
                         ids=["없는 시트", "꼴이 틀린 임시본", "마법사 자료 없음", "임시본 없음", "글로 든 임시본"])
def test_nothing_to_delete(app, monkeypatch, caplog, case):
    """지울 것이 없으면 두 쪽 모두 저장하지 않는다."""
    seen = _same(app, monkeypatch, caplog, {"do": DELETE, **case})
    assert seen["answer"][0] == 404 and "커밋" not in seen["events"]


@pytest.mark.parametrize("do", [DELETE, SEND])
@pytest.mark.parametrize("more", [{}, {"no_rollback": True}], ids=["되돌림", "되돌리지도 못함"])
def test_crash_is_the_same(app, monkeypatch, caplog, do, more):
    """하다가 넘어지면 저장한 것을 모두 되돌리고 같은 글로 답한다."""
    seen = _same(app, monkeypatch, caplog, {"do": do, "crash": True, **more})
    assert seen["answer"][0] == 500 and "커밋" not in seen["events"]
    assert "domain_side_effect_outbox" not in seen["rows"]
    assert list(_saved(seen)["drawing_wizard"]["pending"]) == ["s-1", "s-2"]
    assert len(seen["logs"]) == 1 + len(more)


SENDS = {
    "모두": {},
    "메모와 함께": {"body": {"note": "문짝 치수 고침"}},
    "더하기": {"body": {"mode": "append"}, "current": ["s-1", "s-3"], "drawing_status": "TRANSFERRED"},
    "모두 바꾸기": {"body": {"mode": "REPLACE_ALL"}, "current": ["s-1", "s-3"], "drawing_status": "TRANSFERRED"},
    "방식이 엉터리": {"body": {"mode": "x"}, "current": ["s-1", "s-3"], "drawing_status": "TRANSFERRED"},
    "수정 요청 뒤": {"current": ["s-1", "s-3"], "drawing_status": "RETURNED"},
    "생산 단계": {"stage": "PRODUCTION", "current": ["s-1", "s-3"], "drawing_status": "CONFIRMED", "body": {"note": "고침"}},
    "생산 단계 메모 없음": {"stage": "PRODUCTION", "current": ["s-1"], "drawing_status": "CONFIRMED"},
    "생산 단계 확인함": {"stage": "PRODUCTION", "current": ["s-1", "s-3"], "drawing_status": "CONFIRMED",
                  "body": {"note": "고침", "ack_worked": ["sheet:s-1", "sheet:s-3"], "ack_order_made": 1}},
    "시공 단계에서 안 물어봄": {"stage": "CONSTRUCTION", "current": ["s-1"], "drawing_status": "CONFIRMED", "body": {"note": "고침"}},
    "시공 단계에서 물어봄": {"stage": "CONSTRUCTION", "current": ["s-1"], "drawing_status": "CONFIRMED",
                    "body": {"note": "고침", "ack_order_made": True}},
    "시공이 끝난 주문": {"stage": "COMPLETED"},
    "공장을 고름": {"stage": "PRODUCTION", "current": ["s-1"], "drawing_status": "CONFIRMED", "body": {
        "note": "고침", "sheet_factories": [{"sheet_id": "s-1", "factory": 2}], "ack_worked": ["sheet:s-1"]}},
    "빈 시트를 뺌": {"blank": ["s-2"]},
    "지운 시트는 안 보냄": {"sheets": ["s-1"]},
    "시트 목록이 없음": {"change": _no_sheets},
    "지난 판이 서른": {"versions": 30},
    "지난 판에 엉터리": {"change": _pictures},
    "옛 판을 못 지움": {"versions": 30, "delete_fails": True},
    "지난 판을 못 올림": {"upload_fails": True},
    "지난 판 꼴이 틀림": {"change": _odd_versions},
    "지문": {"change": _odd_items, "sheets": ["s-1", "s-2", "good-sig", "bad-sig", "bare"]},
    "몸통이 엉터리": {"raw": "{"},
    "몸통이 목록": {"body": ["x"]},
    "글자로 든 문서": {"as_text": True},
}


@pytest.mark.parametrize("case", SENDS.values(), ids=SENDS)
def test_send_is_the_same(app, monkeypatch, caplog, case):
    """보낸 도면 · 지난 판 · 남은 임시본 · 알림 · 파일 지우는 때가 같다."""
    seen = _same(app, monkeypatch, caplog, {"do": SEND, **case})
    refused = {"생산 단계 메모 없음": 400, "시공 단계에서 안 물어봄": 409, "시공이 끝난 주문": 400, "몸통이 목록": 500, "글자로 든 문서": 500}
    assert seen["answer"][0] == refused.get(next(name for name in SENDS if SENDS[name] is case), 200)
    if seen["answer"][0] != 200:
        assert "커밋" not in seen["events"]
        return
    kinds = [e if isinstance(e, str) else e[0] for e in seen["events"]]
    if "지움" in kinds:
        assert kinds.index("커밋") < kinds.index("지움")
    if "올림" in kinds:
        assert kinds.index("올림") < kinds.index("커밋")


def test_send_really_sends(app, monkeypatch, caplog):
    """빈 시트를 뺐으면 그 임시본은 남고, 안 뺐으면 임시본이 모두 빈다. 서른 개를 넘은 옛 판은 커밋한 뒤 지운다."""
    whole = _same(app, monkeypatch, caplog, {"do": SEND, "versions": 30})
    assert whole["answer"][1]["data"]["count"] == 2
    saved = _saved(whole)["drawing_wizard"]
    assert saved["pending"] == {} and saved["memo"] == "남겨 둘 값"
    assert [v["v"] for v in saved["versions"]] == list(range(3, 33))
    assert saved["versions"][-1]["by_name"].startswith("지어낸 직원")
    assert [e[1].rsplit("/", 1)[1] for e in whole["events"] if e[0] == "지움"] == ["v1_s-1.json", "v2_s-1.json"]
    part = _same(app, monkeypatch, caplog, {"do": SEND, "blank": ["s-2"]})
    assert part["answer"][1]["data"]["count"] == 1
    assert list(_saved(part)["drawing_wizard"]["pending"]) == ["s-2"]


@pytest.mark.parametrize(("case", "undone"), [({"pending": []}, 0), ({"sheets": ["s-3"]}, 0), ({"blank": ["s-1", "s-2"]}, 1)],
                         ids=["임시본 없음", "지운 시트뿐", "빈 시트뿐"])
def test_nothing_to_send(app, monkeypatch, caplog, case, undone):
    """보낼 것이 없으면 저장하지 않는다. 빈 시트뿐이면 잠금도 바로 푼다."""
    seen = _same(app, monkeypatch, caplog, {"do": SEND, **case})
    assert seen["answer"][0] == 400
    assert seen["events"].count("되돌림") == undone and "커밋" not in seen["events"]


SNAPSHOTS = {
    "모두": (None, {}, {}), "한 장": (["s-1"], {}, {}), "숫자 번호": ([1], {"sheets": ["1"], "pending": ["1", "s-2"]}, {}),
    "빈 목록": ([], {}, {}), "없는 번호": (["없음"], {}, {}),
    "임시본 꼴이 틀림": (["s-1"], {"change": _no_pending}, {}), "임시본 꼴이 틀림 - 모두": (None, {"change": _no_pending}, {}),
    "마법사 자료 없음": (None, {"change": _no_wizard}, {}), "시트 목록 없음": (None, {"change": _no_sheets}, {}),
    "시트 번호가 글자가 아님": (None, {"change": lambda found, _oid: found["drawing_wizard"]["sheets"].insert(0, {"id": 3})}, {}),
    "사람을 모름": (None, {}, {"nobody": True}), "바로 지움": (None, {"versions": 30}, {"now": True}),
    "못 지움": (None, {"versions": 30, "delete_fails": True}, {"now": True}),
}


@pytest.mark.parametrize(("sheet_ids", "case", "how"), SNAPSHOTS.values(), ids=SNAPSHOTS)
def test_snapshot_is_the_same(monkeypatch, app, sheet_ids, case, how):
    """지난 판을 남기는 함수가 문서 · 올린 파일 · 지울 자리를 같게 만든다."""
    who, seen = person(), []
    for side in (OLD, NEW):
        events: list[Any] = []
        monkeypatch.setattr(side.snapshot, "get_storage", lambda events=events: _Storage(events, case))
        document = _document(77, {"do": SEND, **case}, who)
        stale = None if how.get("now") else []
        count = side.snapshot.stage_pending_snapshot(document, 77, None if how.get("nobody") else who,
                                                     sheet_ids=sheet_ids, stale_keys=stale)
        seen.append(_shown([count, document, events, stale], 77, _last_ids()))
    assert seen[1] == seen[0]


@pytest.mark.parametrize(("keys", "given"), [(None, False), ([], False), (["a", "b"], False), (["a"], True)])
def test_old_files_are_removed_the_same(monkeypatch, app, keys, given):
    """지울 것이 없으면 저장소를 부르지 않고, 받은 저장소가 있으면 그것을 쓴다."""
    seen = []
    for side in (OLD, NEW):
        events: list[Any] = []
        monkeypatch.setattr(side.snapshot, "get_storage", lambda events=events: (events.append("부름"), _Storage(events, {}))[1])
        side.snapshot.delete_stale_version_files(keys, _Storage(events, {}) if given else None)
        seen.append(events)
    assert seen[1] == seen[0]
    assert ("부름" in seen[1]) == (bool(keys) and not given)


@pytest.mark.parametrize("entry", [{}, {"key": None}, {"key": " orders/{oid}/drawing_wizard/exports/a.png "},
                                   {"key": "orders/{oid}/drawing_wizard/exports/../a.png"}, {"key": "/a"},
                                   {"key": "orders/{oid}/drawing_wizard/versions/a.json"}])
def test_booking_one_file_is_the_same(app, entry):
    """임시본 폴더 밖의 파일은 예약하지 않는다. 같은 파일을 두 번 예약하지도 않는다."""
    seen = []
    for side in (OLD, NEW):
        before = _last_ids()
        oid = make_order({}, name="CLAUDE-TEST-손님")
        one = {k: v and v.format(oid=oid) for k, v in entry.items()}
        answers = [side.delete._enqueue_pending_export_delete(db_session, oid, one, None) for _ in range(2)]
        answers = [[key, number and number - before["drawing_wizard_pending"]] for key, number in answers]
        db_session.flush()
        seen.append(_shown([answers, _new_rows(before)], oid, before))
        db_session.rollback()
    assert seen[1] == seen[0]
