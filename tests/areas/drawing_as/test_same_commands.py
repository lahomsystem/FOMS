"""AS 도면 명령을 옛 주소 함수와 새 주소 함수에 똑같이 시키고 겉으로 드러난 것을 모두 견준다.

견주는 것: 답 · 저장된 주문 · 버전 · 알림과 받는 사람 · 감사 기록 · 저장 영수증 · 저장소 · 커밋과 그 뒤에 한 일의 차례 · 오류 기록.
두 쪽에 같은 꼴의 주문을 하나씩 준다. 주문 번호 · 무작위 번호 · 때는 다를 수밖에 없어 자리 글로 바꿔 견준다.
"""

from __future__ import annotations

import copy
import datetime
import hashlib
import io
import json
import logging
import re
from types import SimpleNamespace
from typing import Any

import pytest
from flask import g
from sqlalchemy import event

import app as _app  # noqa: F401 — 새 주소 모듈을 혼자 불러오면 순환으로 넘어져 앱을 먼저 불러온다
import foms.api.drawing.as_drawing as old_routes
import foms.api.drawing.as_drawing_files as old_files
import foms.areas.drawing_as.routes.drawing as new_routes
import foms.areas.drawing_as.routes.drawing_files as new_files
from db import db_session
from foms.areas.drawing_as.service import drawing_files_steps, drawing_notify, drawing_run, drawing_steps
from foms.services.orders import as_drawing_notify
from models import Notification, NotificationUserState, Order, OrderMutationReceipt, SecurityLog
from tests.support.drawing_fix_transfer_seed import make_user, sd_of

OLD = SimpleNamespace(routes=old_routes, files=old_files, storage=old_files, cache=old_routes, sender=old_routes)
NEW = SimpleNamespace(routes=new_routes, files=new_files, storage=drawing_files_steps, cache=drawing_steps, sender=drawing_run)
COMMANDS = ("start", "request", "transfer", "confirm", "request-revision", "cancel", "files-add", "file-remove")
PNG = b"\x89PNG\r\n\x1a\n" + b"\0" * 32
CYCLE = {"current_cycle_id": "cyc-1", "cycles": [{
    "cycle_id": "cyc-1", "opened_at": "2026-12-01T00:00:00", "opened_by": 1, "classification": {},
    "transitions": [{"seq": 1, "command": "AS_REGISTER", "from": "NONE", "to": "RECEIVED", "payload": {}}]}]}


@pytest.fixture(autouse=True)
def _far_order_numbers(app: Any) -> None:
    """주문 번호를 멀리 띄운다. 1 · 2 번이면 차수 번호 · 버전과 섞여 자리 글로 바꿀 수 없다."""
    db_session.add(Order(id=900_000, customer_name="CLAUDE-TEST-자리", phone="", address="",
                         product="", received_date="2026-01-01"))
    db_session.commit()


@pytest.fixture
def people() -> SimpleNamespace:
    """도면팀 둘 · 영업 · CS · 관리자. 알림을 받는 사람이 갈리게 팀마다 둔다."""
    return SimpleNamespace(drawer=make_user("김도면", team="DRAWING"), other=make_user("오도면", team="DRAWING"),
                           sales=make_user("이영업", team="SALES"), sales2=make_user("박영업", team="SALES"),
                           cs=make_user("최씨에스", team="CS"), admin=make_user("한관리", team=None, role="ADMIN"))


def _order(case: dict[str, Any], people: SimpleNamespace) -> int:
    stage = case.get("stage", "COMPLETED")
    sd = {"parties": {"customer": {"name": "CLAUDE-TEST-손님"}, "manager": {"name": case.get("manager", "이영업")}},
          "workflow": {"stage": stage}, "shipment": {"as_content": "문이 안 닫혀요"},
          "assignments": {"drawing_assignee_user_ids": [getattr(people, n).id for n in case.get("assigned", ())]},
          "drawing_wizard": {"v": 1, "sheets": [{"id": "s-1", "name": "원래", "form": {}, "objects": []}]}}
    if case.get("cycle", True):
        sd["as_lifecycle"] = copy.deepcopy(CYCLE)
    if case.get("opened"):
        sd["as_drawing"] = {"current_round_id": "r-1", "rounds": [{"round_id": "r-1", "no": 1, "status": "WAITING"}]}
    order = Order(received_date="2026-12-01", customer_name="CLAUDE-TEST-손님", phone="", address="가짜시",
                  product="가짜장", status=case.get("status", stage), is_erp_order=case.get("erp", True),
                  erp_stage_code=stage, structured_data=sd, partner_org_id=case.get("partner"),
                  deleted_at=case.get("deleted_at"))
    db_session.add(order)
    db_session.commit()
    return order.id


def _draw(oid: int) -> None:
    """마법사가 한 것처럼 지금 차수의 시트 하나와 대기함 그림을 넣는다."""
    order = db_session.get(Order, oid)
    sd = copy.deepcopy(order.structured_data)
    wizard = sd["drawing_wizard"]
    if not any(s["id"] == "a-1" for s in wizard["sheets"]):
        wizard["sheets"].append({"id": "a-1", "name": "AS", "as_round_id": sd["as_drawing"]["current_round_id"]})
    wizard["pending"] = {"a-1": {"key": f"orders/{oid}/drawing_wizard/exports/a.png", "sheet_name": "AS", "sig": "g1"}}
    order.structured_data = sd
    db_session.commit()


def _sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _known_hashes(oid: int, removed: list[str]) -> dict[str, str]:
    """주문 번호나 무작위 파일 번호가 들어가 두 쪽이 다를 수밖에 없는 지문. 셈이 맞는지는 여기서 확인된다."""
    known = {_sha(f"AS_DRAWING:{command}:{oid}"): f"<{command}>" for command in COMMANDS}
    known[_sha(f"AS_REGISTER:{oid}")] = "<register>"
    return known | {_sha(json.dumps({"file_id": f})): "<file-remove 요청>" for f in removed}


def _plain(value: Any, oid: int, known: dict[str, str]) -> Any:
    """주문 번호 · 무작위 번호 · 때를 자리 글로 바꾼다. 모르는 지문은 그대로 둬 다르면 드러난다."""
    if isinstance(value, dict):
        return {_plain(k, oid, known): _plain(v, oid, known) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v, oid, known) for v in value]
    if isinstance(value, str):
        if value in known:
            return known[value]
        text = re.sub(rf"(?<!\d){oid}(?!\d)", "<주문>", value)
        text = re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?([+-]\d\d:\d\d|Z)?", "<때>", text)
        return re.sub(r"\b[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}\b|(?<=as[df]_)[0-9a-f]{12}|(?<=al_)\d+_[0-9a-f]{4}",
                      "<무작위>", text)
    return "<주문>" if value == oid and not isinstance(value, bool) else value


class _Storage:
    """올리기 · 지우기를 차례대로 적는 가짜 저장소."""

    def __init__(self, events: list[Any], broken: bool) -> None:
        self.events, self.broken = events, broken

    def upload_file(self, _file: Any, filename: str, folder: str) -> dict[str, Any]:
        """올린 이름을 적는다."""
        self.events.append(["upload", filename, folder])
        return {"success": not self.broken, "key": f"{folder}/{len(self.events)}-{filename}"}

    def delete_file(self, key: str) -> bool:
        """지운 key 를 적는다."""
        self.events.append(["delete", key])
        return True


def _call(app: Any, side: SimpleNamespace, oid: int, who: Any, step: dict[str, Any],
          removed: list[str]) -> list[Any]:
    """명령 하나를 부르고 상태와 답을 돌려준다. 넘어지면 오류 이름을 돌려준다."""
    command = step["do"]
    name = "api_as_drawing_" + {"request-revision": "request_revision", "files-add": "files_add",
                                "file-remove": "file_remove"}.get(command, command)
    headers = {k: v.format(oid=oid) for k, v in step.get("headers", {}).items()}
    sent = {"data": {"file": [(io.BytesIO(PNG), "가짜.png")]}} if command == "files-add" else {"json": step.get("body")}
    args = [step.get("order", oid)]
    if command == "file-remove":
        drafts = sd_of(oid)["as_drawing"]["rounds"][-1].get("drafts") or [{"id": "없는것"}]
        args.append(drafts[0]["id"])
        removed.append(drafts[0]["id"])
    with app.test_request_context(f"/api/orders/{oid}/drawing/as", method="POST", headers=headers, **sent):
        g.current_user = who
        try:
            answer = getattr(side.files if "file" in command else side.routes, name)(*args)
        except ValueError as exc:
            return [type(exc).__name__]
    response, status = answer if isinstance(answer, tuple) else (answer, 200)
    return [status, response.get_json()]


def _rows(oid: int, before: tuple[int, int]) -> dict[str, Any]:
    """이 주문에 남은 알림 · 받는 사람 · 감사 기록 · 저장 영수증."""
    notices = [[n.notification_type, n.target_type, n.target_team, n.target_manager_name, n.target_role,
                n.target_user_id, n.title, n.message, n.created_by_user_id, n.created_by_name, n.is_read,
                sorted((s.user_id, s.recipient_source) for s in db_session.query(NotificationUserState)
                       .filter_by(notification_id=n.id))]
               for n in db_session.query(Notification).filter_by(order_id=oid).order_by(Notification.id)]
    logs = [[x.user_id, x.action, x.message, x.target_type, x.target_id, x.detail]
            for x in db_session.query(SecurityLog).filter(SecurityLog.id > before[0]).order_by(SecurityLog.id)]
    receipts = [[r.actor_user_id, r.policy_id, r.idempotency_key, r.scope_hash, r.request_hash, r.response_body]
                for r in db_session.query(OrderMutationReceipt).filter(OrderMutationReceipt.id > before[1])
                .order_by(OrderMutationReceipt.id)]
    return {"notices": notices, "logs": logs, "receipts": receipts}


def _last_ids() -> tuple[int, int]:
    return tuple(max((i for (i,) in db_session.query(m.id)), default=0) for m in (SecurityLog, OrderMutationReceipt))


def _patch(patch: Any, side: SimpleNamespace, case: dict[str, Any], events: list[Any]) -> None:
    """바깥으로 나가는 일을 적기만 하게 바꾸고, 정했으면 그 자리에서 넘어지게 한다."""
    for module in (as_drawing_notify, drawing_notify):
        patch.setattr(module, "enqueue_push_for_notification", lambda nid, db: events.append(
            ["push", db_session.get(Notification, nid).notification_type]))
    patch.setattr(side.cache, "invalidate_dashboard_families", lambda *names: events.append(["cache", *names]))
    patch.setattr(side.routes, "_invalidate_shipment_asrec_caches", lambda *a, **k: events.append(["as", a, k]))
    patch.setattr(side.storage, "get_storage", lambda: _Storage(events, case.get("storage_broken", False)))
    find_target = side.sender.drawing_notice_target
    patch.setattr(side.sender, "drawing_notice_target", lambda _db, *a, **k: (
        events.append(["target", a, k]), find_target(_db, *a, **k))[1])
    if "register" in case:
        patch.setattr(side.routes, "register_as_from_payload", lambda *a, **k: (
            events.append(["register", a, k]), case["register"])[1])
    if case.get("cycle_closes"):
        seen = iter(["cyc-1"])
        patch.setattr(side.routes, "open_as_cycle_id", lambda _sd: next(seen, None))
    if case.get("crash"):
        def crash(*_a: Any, **_k: Any) -> None:
            raise RuntimeError("적다가 넘어짐")
        patch.setattr(side.routes, "append_client_log", crash)


def _run(app: Any, monkeypatch: Any, caplog: Any, side: SimpleNamespace, people: Any, case: dict[str, Any]) -> dict:
    """한쪽 함수들로 차례대로 하고 겉으로 드러난 것을 모두 모은다."""
    oid, before, events, answers = _order(case, people), _last_ids(), [], []
    removed: list[str] = []
    caplog.clear()

    def committed(_session: Any) -> None:
        events.append("commit")

    def undone(_session: Any) -> None:
        events.append("rollback")

    with monkeypatch.context() as patch, caplog.at_level(logging.WARNING):
        _patch(patch, side, case, events)
        for step in case["steps"]:
            if step["do"] == "draw":
                _draw(oid)
                continue
            who = getattr(people, step["who"]) if step["who"] else None
            session = db_session()
            event.listen(session, "after_commit", committed)
            event.listen(session, "after_rollback", undone)
            answers.append(_call(app, side, oid, who, step, removed))
            event.remove(session, "after_commit", committed)
            event.remove(session, "after_rollback", undone)
            db_session.rollback()
    problems = [[r.levelname, r.getMessage(), bool(r.exc_info)] for r in caplog.records if "AS_DRAWING" in r.getMessage()]
    seen = {"answers": answers, "events": events, "saved": sd_of(oid), "problems": problems,
            "version": db_session.get(Order, oid).mutation_version, **_rows(oid, before)}
    return _plain(seen, oid, _known_hashes(oid, removed))


def _step(do: str, who: str | None = None, body: Any = None, **more: Any) -> dict[str, Any]:
    default = "sales" if do in ("request", "confirm", "request-revision") else "drawer"
    return {"do": do, "who": who or default, "body": body, **more}


DRAW = {"do": "draw"}
START = _step("start", body={"memo": " 문짝 치수 "})
ASK = _step("request", body={"memo": "문짝\n두 장"})
SEND = _step("transfer", body={"note": "보냅니다"})
FIX = _step("request-revision", body={"reason": " 폭을 줄여 주세요 "})
OPEN_WITH_AS = _step("start", body={"memo": "", "as_register": {"content": "CLAUDE-TEST- 문이 뒤틀림"}})
LONG = "가나다라마" * 500
KEY = {"Idempotency-Key": " k-{oid} "}


def _ask(**more: Any) -> dict[str, Any]:
    return {**ASK, **more}


CASES: dict[str, tuple[dict[str, Any], int | str]] = {
    "시작": ({"steps": [START, _step("get")]}, 200),
    "시작하며 AS 접수까지": ({"cycle": False, "steps": [OPEN_WITH_AS]}, 200),
    "메모를 따로 적고 접수까지": ({"cycle": False, "steps": [{**OPEN_WITH_AS, "body": {
        **OPEN_WITH_AS["body"], "memo": "따로"}}]}, 200),
    "접수 내용 없이 시작": ({"cycle": False, "steps": [START]}, 400),
    "접수 칸이 틀린 꼴": ({"cycle": False, "steps": [_step("start", body={"as_register": "글"})]}, 400),
    "접수가 거절됨": ({"cycle": False, "register": ({"success": False, "message": "안 돼요"}, 422),
                 "steps": [OPEN_WITH_AS]}, 422),
    "접수가 까닭 없이 안 됨": ({"cycle": False, "register": ({"success": False}, 200), "steps": [OPEN_WITH_AS]}, 409),
    "접수만 되고 도면은 못 엶": ({"cycle": False, "register": ({"success": True, "as_drawing": "already_open"}, 200),
                       "steps": [OPEN_WITH_AS]}, 409),
    "접수가 성공이라면서 오류 번호": ({"cycle": False, "register": ({"success": True, "as_drawing": "opened"}, 400),
                         "steps": [OPEN_WITH_AS]}, 400),
    "긴 접수 내용으로 시작": ({"cycle": False, "steps": [_step("start", body={"as_register": {"content": LONG}})]}, 200),
    "긴 메모로 시작": ({"steps": [_step("start", body={"memo": LONG})]}, 200),
    "없는 주문에서 시작": ({"steps": [{**START, "order": 99_999_999}]}, 404),
    "시작 버전이 다름": ({"steps": [{**START, "headers": {"If-Match": "77"}}]}, 409),
    "접수가 닫혔지만 도면은 열린 주문에서 시작": ({"cycle": False, "opened": True, "steps": [OPEN_WITH_AS]}, 409),
    "두 번 시작": ({"steps": [START, START]}, 409),
    "시공 전 주문에서 시작": ({"stage": "DRAWING", "steps": [START]}, 409),
    "영업이 시작": ({"steps": [{**START, "who": "sales"}]}, 403),
    "로그인 안 함": ({"steps": [{**START, "who": None}]}, 401),
    "긴 메모로 부탁": ({"steps": [_ask(body={"memo": LONG})]}, 200),
    "없는 주문에 부탁": ({"steps": [_ask(order=99_999_999)]}, 404),
    "부탁 · 담당 있음": ({"assigned": ("drawer", "other"), "steps": [ASK]}, 200),
    "부탁 · 담당 없음": ({"steps": [ASK, _step("get", "cs")]}, 200),
    "메모 없는 부탁": ({"steps": [_ask(body=None)]}, 200),
    "이미 그리는데 부탁": ({"steps": [START, ASK]}, 409),
    "접수 없이 부탁": ({"cycle": False, "steps": [ASK]}, 409),
    "시공 전 주문에서 부탁": ({"stage": "DRAWING", "steps": [ASK]}, 409),
    "잠그는 사이 접수가 닫힘": ({"cycle_closes": True, "steps": [ASK]}, 409),
    "도면팀이 부탁": ({"steps": [_ask(who="drawer")]}, 403),
    "저장하다 넘어짐": ({"crash": True, "steps": [ASK]}, 500),
    "버전이 맞음": ({"steps": [_ask(headers={"If-Match": ' "1" '})]}, 200),
    "버전이 다름": ({"steps": [_ask(headers={"If-Match": '"77"'})]}, 409),
    "버전이 글자": ({"steps": [_ask(headers={"If-Match": "abc"})]}, 200),
    "숫자처럼 보이는 버전": ({"steps": [_ask(headers={"If-Match": "\u00b2"})]}, "ValueError"),
    "보내기": ({"steps": [START, DRAW, SEND]}, 200),
    "협력 상표 담당에게 보내기": ({"manager": "", "steps": [START, DRAW, SEND]}, 200),
    "같은 보내기를 두 번 누름": ({"steps": [START, DRAW, {**SEND, "headers": KEY}, {**SEND, "headers": KEY}]}, 200),
    "같은 열쇠로 다른 보내기": ({"steps": [START, DRAW, {**SEND, "headers": KEY},
                             {**SEND, "headers": KEY, "body": {"note": "다름"}}]}, 409),
    "긴 글을 붙여 보내기": ({"steps": [START, DRAW, {**SEND, "body": {"note": LONG}}]}, 200),
    "보내기 버전이 다름": ({"steps": [START, DRAW, {**SEND, "headers": {"If-Match": "77"}}]}, 409),
    "보낼 것 없음": ({"steps": [START, SEND]}, 400),
    "영업이 보내기": ({"steps": [START, DRAW, {**SEND, "who": "sales"}]}, 403),
    "없는 주문에 보내기": ({"steps": [{**SEND, "order": 99_999_999}]}, 404),
    "확인": ({"steps": [START, DRAW, SEND, _step("confirm")]}, 200),
    "도면팀이 확인": ({"steps": [START, DRAW, SEND, _step("confirm", "drawer")]}, 403),
    "없는 주문 확인": ({"steps": [_step("confirm", order=99_999_999)]}, 404),
    "오지 않은 도면 확인": ({"steps": [START, _step("confirm")]}, 409),
    "고쳐 달라기": ({"assigned": ("other",), "steps": [START, DRAW, SEND, FIX, DRAW, SEND]}, 200),
    "긴 까닭으로 고쳐 달라기": ({"steps": [START, DRAW, SEND, {**FIX, "body": {"reason": LONG}}]}, 200),
    "까닭 없이 고쳐 달라기": ({"steps": [START, DRAW, SEND, _step("request-revision")]}, 400),
    "도면팀이 고쳐 달라기": ({"steps": [START, DRAW, SEND, {**FIX, "who": "drawer"}]}, 403),
    "지운 주문을 고쳐 달라기": ({"status": "DELETED", "steps": [FIX]}, 404),
    "지운 때만 적힌 주문": ({"deleted_at": datetime.datetime(2026, 12, 2), "steps": [FIX]}, 404),
    "그만두기": ({"steps": [START, _step("cancel", body={"reason": " 필요 없음 "}), START]}, 200),
    "보낸 뒤 그만두기": ({"steps": [START, DRAW, SEND, FIX, _step("cancel")]}, 409),
    "영업이 그만두기": ({"steps": [START, _step("cancel", "sales")]}, 403),
    "ERP 주문이 아닌데 그만두기": ({"erp": False, "steps": [_step("cancel")]}, 404),
    "협력사 주문 그만두기": ({"partner": 1, "steps": [_step("cancel")]}, 409),
    "파일을 올려 보내기": ({"steps": [START, _step("files-add"), SEND]}, 200),
    "올린 파일 빼기": ({"steps": [START, _step("files-add"), _step("file-remove")]}, 200),
    "저장소에 못 올림": ({"storage_broken": True, "steps": [START, _step("files-add")]}, 502),
    "올린 뒤 버전이 다름": ({"steps": [START, _step("files-add", headers={"If-Match": "77"})]}, 409),
}


@pytest.mark.parametrize(("case", "status"), CASES.values(), ids=CASES)
def test_commands_are_the_same(app, monkeypatch, caplog, people, case, status):
    """옛 함수와 새 함수의 답 · 저장 · 알림 · 기록 · 차례가 같다."""
    old, new = (_run(app, monkeypatch, caplog, side, people, case) for side in (OLD, NEW))
    assert old["answers"][-1][0] == status
    assert new == old
