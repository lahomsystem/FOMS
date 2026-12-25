"""펜 최종 저장을 옛 함수와 새 함수에 똑같이 시키고 답 · 저장된 주문 · 저장소에 한 일 · 전달에 넘긴 값을 견준다.

두 함수에 같은 꼴의 주문을 하나씩 준다. 주문 번호와 올린 때는 다를 수밖에 없어 자리 글로 바꿔 견준다.
"""

from __future__ import annotations

import io
import json
import re
from typing import Any, Callable

import pytest
from flask import g
from PIL import Image
from werkzeug.exceptions import HTTPException

import foms.api.drawing.final_pen as old_routes
import foms.areas.drawing_pen.routes.final_pen as new_routes
from db import db_session
from foms.areas.drawing_pen.service import final_pen_save as new_save
from foms.services.orders import final_pen_save as old_save
from models import Order
from tests.support.drawing_fix_transfer_seed import (  # noqa: F401 — quiet · team 은 준비물
    CapturingStorage,
    key,
    make_order,
    manual_key,
    quiet,
    sd_of,
    team,
)
from tests.support.drawing_new_names import name_in

SIDES = [(old_routes, old_save), (new_routes, new_save)]
OBJECTS = [{"type": "pen", "points": [10, 10, 200, 10], "stroke": "#e11d1d", "strokeWidth": 3}]


def _png(color: tuple[int, ...]) -> bytes:
    out = io.BytesIO()
    Image.new("RGBA", (200, 140), color).save(out, "PNG")
    return out.getvalue()


class _Storage(CapturingStorage):
    """올리기 · 지우기를 차례대로 적는 가짜 저장소. ``fail_at`` 번째 올리기는 실패한다."""

    def __init__(self, events: list[Any], fail_at: int = 0) -> None:
        super().__init__()
        self.events, self.fail_at, self.count = events, fail_at, 0

    def upload_file(self, file_obj: Any, filename: str, folder: str) -> dict[str, Any]:
        """올린 이름을 적고, 정한 차례면 실패로 답한다."""
        self.count += 1
        self.events.append(["upload", filename, folder])
        if self.count == self.fail_at:
            return {"success": False}
        return super().upload_file(file_obj, filename, folder)

    def delete_file(self, k: str) -> Any:
        """지운 key 를 적는다."""
        self.events.append(["delete", k])
        return super().delete_file(k)


def _plain(value: Any, oid: int) -> Any:
    """주문 번호와 때를 자리 글로 바꾼다."""
    if isinstance(value, dict):
        return {_plain(k, oid): _plain(v, oid) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [_plain(v, oid) for v in value]
    if isinstance(value, str):
        text = re.sub(rf"(?<!\d){oid}(?!\d)", "<주문>", value)
        return re.sub(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?([+-]\d\d:\d\d|Z)?", "<때>", text)
    return "<주문>" if value == oid else value


@pytest.fixture(autouse=True)
def _far_order_numbers(app: Any) -> None:
    """주문 번호를 멀리 띄운다. 1 · 2 번이면 도면 번호와 섞여 자리 글로 바꿀 수 없다."""
    db_session.add(Order(id=900_000, customer_name="자리", phone="", address="",
                         product="", received_date="2026-01-01"))
    db_session.commit()


def _body(oid: int, case: dict[str, Any]) -> dict[str, Any]:
    sheet = case.get("sheet", lambda n: key(n, "s0"))(oid)
    body = {"key": sheet, "seen_key": case.get("seen_as", lambda name: case.get("seen", name))(sheet), **case.get("body", {})}
    data = {"payload": case.get("raw", json.dumps(body))}
    if "raw_file" in case:
        data["payload"] = (io.BytesIO(case["raw_file"]), "payload.json")
    if case.get("ink", True):
        data["ink"] = (io.BytesIO(case.get("ink_bytes") or _png((225, 29, 29, 90))), "ink.png")
    return data


def _transfer(real: Callable[..., Any], how: str, events: list[Any]) -> Callable[..., Any]:
    """전달 길에 넘어간 값을 적고, 정한 대로 거절하거나 넘어진다."""
    def run(db: Any, order: Any, order_id: int, user: Any, user_id: int, **kw: Any) -> Any:
        """넘어온 값을 적은 뒤 정한 대로 움직인다."""
        events.append(["transfer", order_id, user_id, {k: v for k, v in kw.items() if k != "prepare_structured"},
                       kw["prepare_structured"] is not None])
        if how == "refuse":
            return {"success": False, "code": "NOPE", "message": "안 돼요"}, 422
        if how == "refuse_plain":
            return {"success": False}, 400
        if how == "crash":
            raise RuntimeError("전달하다 넘어짐")
        answer = real(db, order, order_id, user, user_id, **kw)
        if how == "crash_after":
            raise RuntimeError("커밋 뒤에 넘어짐")
        return answer

    return run


def _run(app: Any, monkeypatch: Any, side: tuple[Any, Any], who: Any, case: dict[str, Any]) -> dict[str, Any]:
    """한쪽 함수로 저장하고 겉으로 드러난 것을 모두 모은다."""
    routes, save = side
    oid = make_order(2, stage=case.get("stage", "CONFIRM"), assignees=(who.id,) if case.get("assigned") else (),
                     manual=case.get("manual", ()))
    events: list[Any] = []
    fake = _Storage(events, case.get("fail_at", 0))
    if case.get("originals", True):
        fake.store.update({f["key"]: _png((255, 255, 255, 255)) for f in sd_of(oid)["drawing_current_files"]})
    lock = routes.lock_order_row

    def locked(db: Any, order_id: int) -> Any:
        """잠근 차례를 적고, 정했으면 그 사이 누가 고친 것처럼 버전을 올린다."""
        events.append("lock")
        row = lock(db, order_id)
        if case.get("changed"):
            row.mutation_version = (row.mutation_version or 0) + 1
        return row

    with monkeypatch.context() as patch, app.test_request_context(
            f"/api/orders/{oid}/final-pen", method="PUT", data=_body(oid, case)):
        patch.setenv("FOMS_DRAWING_FINAL_PEN", case.get("switch", "1"))
        patch.setattr(save, "get_storage", lambda: fake)
        patch.setattr(routes, "lock_order_row", locked)
        rollback = db_session().rollback
        patch.setattr(db_session(), "rollback", lambda: (events.append("rollback"), rollback())[1])
        if case.get("unsure"):
            patch.setattr(routes, name_in(routes, "_saved_state"), lambda *_: ("unknown", None))
        patch.setattr(routes, "perform_drawing_transfer",
                      _transfer(routes.perform_drawing_transfer, case.get("transfer", "real"), events))
        g.current_user = who
        try:
            answer, status = routes.api_order_final_pen_put(case.get("order_id", oid))
            seen = [status, answer.get_json(), answer.headers.get("Cache-Control")]
        except HTTPException as stop:
            seen = [stop.code]
    db_session.rollback()
    db_session.expire_all()
    left = sorted(fake.store)
    return _plain({"answer": seen, "events": events, "saved": sd_of(oid), "left": left,
                   "version": db_session.get(Order, oid).mutation_version}, oid)


NOTE = {"objects": OBJECTS, "base_w": 1478, "base_h": 1035}
CASES: dict[str, tuple[dict[str, Any], int]] = {
    "그림만 저장": ({}, 200),
    "기록과 함께 저장": ({"body": NOTE}, 200),
    "기록을 다 지우고 저장": ({"body": {**NOTE, "objects": []}}, 200),
    "스위치 꺼짐": ({"switch": "0"}, 404),
    "로그인 안 함": ({"who": None}, 401),
    "권한 없음": ({"who": "sales"}, 403),
    "없는 주문": ({"order_id": 99_999_999}, 404),
    "최종 단계 아님": ({"stage": "DRAWING", "assigned": True}, 409),
    "PDF 장": ({"manual": (1,), "sheet": lambda n: manual_key(n, "up1")}, 400),
    "연 뒤에 바뀐 장": ({"seen": "orders/1/other.png"}, 409),
    "지금 도면이 아닌 장": ({"sheet": lambda n: key(n, "gone")}, 409),
    "깨진 글": ({"raw": "{"}, 400),
    "목록을 보냄": ({"raw": "[]"}, 400),
    "빈 글": ({"raw": ""}, 400),
    "펜 그림 없음": ({"ink": False}, 400),
    "펜 그림이 PNG 가 아님": ({"ink_bytes": b"not a png"}, 400),
    "기록 꼴이 틀림": ({"body": {"objects": "글"}}, 400),
    "원본을 못 읽음": ({"originals": False}, 500),
    "그림을 못 올림": ({"fail_at": 1}, 500),
    "기록을 못 올림": ({"fail_at": 2, "body": {**NOTE, "objects": []}}, 500),
    "올리는 사이 바뀜": ({"changed": True}, 409),
    "전달이 거절함": ({"transfer": "refuse"}, 422),
    "전달이 까닭 없이 거절함": ({"transfer": "refuse_plain"}, 400),
    "기록까지 올린 뒤 전달이 거절함": ({"transfer": "refuse", "body": NOTE}, 422),
    "커밋 전에 넘어짐": ({"transfer": "crash"}, 500),
    "커밋 뒤에 넘어짐": ({"transfer": "crash_after"}, 200),
    "저장됐는지 확인도 못 함": ({"transfer": "crash", "unsure": True, "body": NOTE}, 500),
    "연 장 이름의 앞뒤가 빔": ({"seen_as": lambda sheet: f"  {sheet} "}, 200),
    "연 장 이름이 글이 아님": ({"seen": 5}, 200),
    "너무 긴 글을 파일로 보냄": ({"raw_file": b"a" * (new_routes.MAX_PAYLOAD_CHARS + 1)}, 413),
}


@pytest.mark.parametrize(("case", "status"), CASES.values(), ids=CASES)
def test_save_is_the_same(app, monkeypatch, quiet, team, case, status):  # noqa: F811 — 불러온 준비물을 받는다
    """옛 함수와 새 함수의 답 · 저장 · 저장소 · 전달이 같다."""
    name = case.get("who", "drawer")
    who = getattr(team, name) if name else None
    old, new = (_run(app, monkeypatch, side, who, case) for side in SIDES)
    assert old["answer"][0] == status
    assert new == old
