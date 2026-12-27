"""부품 표시 주소의 옛 코드와 새 코드에 같은 요청을 차례로 보내, 답 · 저장한 줄 · 남긴 기록을 모으는 도우미."""

from __future__ import annotations

import json
import re
from importlib import import_module

from flask import g

from db import db_session
from foms.areas.production_marks.routes import NEW_VIEWS
from models import Notification, Order, OrderEvent, ProductionPartMark, ProductionRun, User
from tests.support.production_part_claim_seed import login, make_order

ONE = "/api/production/part-marks"
BULK = "/api/production/part-marks/basic"

_OLD_FILES = {"api_drawing_note": "drawing_notes", "api_production_drawing": "drawing_request", "api_part_marks_since": "part_marks_read",
              "api_part_history": "part_history", "api_part_sheet": "part_sheet", "api_part_mark": "part_marks",
              "api_production_pen_log": "pen_log", "api_production_pen_rec": "pen_rec"}
_MASKS = ((r"\bfr_[0-9a-f]{12}\b", "번호"),
          (r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32}\b", "번호"),
          (r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?", "때"), (r"\b\d\d?/\d\d? \d\d:\d\d\b", "때"), (r"\bc\d+(?=[-/])", "c"), (r"7300\d{4}", "73"),
          (r'"(id|\w*(event|run|request)_id)": \d+', r'"\1": 0'))
_WRONG = (None, "", "글자", 0, -1, 1.5, True, [], "9" * 30)


def old_view(endpoint: str):
    name = endpoint.split(".")[1]
    file = next((f for head, f in _OLD_FILES.items() if name.startswith(head)), "inspect_photos")
    return getattr(import_module(f"foms.api.production.{file}"), name)


def old_and_new(client, monkeypatch, ask) -> list:
    """부품 표시 주소에 옛 함수를 달고 한 번, 새 함수를 달고 한 번 ``ask()`` 를 불러 그 결과 둘을 준다."""
    results = []
    for views in ({name: old_view(name) for name in NEW_VIEWS}, NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        results.append(ask())
    return results


def own_answers(client, endpoint: str, sent: dict, user_id: int) -> list[tuple]:
    """옛 함수와 새 함수가 스스로 낸 답. 앱은 500 답을 정해진 글로 바꿔 내보내므로, 그 전의 답을 견줄 때 쓴다."""
    answers = []
    for view in (old_view(endpoint), NEW_VIEWS[endpoint]):
        with client.application.test_request_context(query_string=sent):
            g.current_user = db_session.get(User, user_id)
            response, status = view()
            answers.append((status, response.get_json()))
    return answers


def masked(seen):
    """부를 때마다 달라지는 시각과 새로 매긴 번호를 가린다."""
    text = json.dumps(seen, ensure_ascii=False, sort_keys=True, default=str)
    for pattern, word in _MASKS:
        text = re.sub(pattern, word, text)
    return json.loads(text)


def steps(who: dict) -> list[tuple]:
    """(누가, 방법, 주소, 보낼 것) 줄. 글자 ``K0`` · ``K1`` 은 도면 열쇠, ``O`` 는 주문 번호로 바꾼다."""
    kim, lead, park = who["kim"].id, who["lead"].id, who["park"].id
    one = {"order_id": "O", "drawing_key": "K0", "part": "cut"}
    seat = {**one, "action": "takeover", "seen": "need", "seen_by": kim}
    looks = [("/cancel-preview", {**one, "action": "undo", "seen": "done", "seen_me": "done"}),
             ("/cancel-preview", {**one, "action": "release", "seen": "need", "seen_me": "held", "seen_by": str(kim)}),
             ("/receivers", one), ("/receivers", {**one, "target_user_id": kim}), ("", {"order_ids": "O"}),
             ("", {"order_ids": "O", "since": "2026-01-01T00:00:00"})]
    looks = [("GET", ONE + path, sent) for path, sent in looks]
    looks += [("GET", "/api/production/part-history", {"order_id": "O"}),
              ("GET", "/api/production/part-history", {"order_id": "O", "part": "cut", "key": "K0"}),
              ("GET", "/api/production/part-sheet", {"order_id": "O", "part": "cut"}),
              ("GET", "/api/production/inspect-photos", {"order_id": "O", "drawing_key": "K0"}),
              ("GET", "/api/production/drawing-notes", {"order_id": "O", "drawing_key": "K0"})]
    look = [(name, *step) for step in looks for name in ("kim", "lead", "out", None)]
    press = [("kim", {**one, "action": "take", "seen": "none"}), ("kim", {**one, "action": "take", "seen": "none"}),
             ("park", {**one, "action": "join", "seen": "need", "seen_by": kim}), ("park", {**seat, "target_user_id": park}),
             ("lead", {**one, "action": "give", "seen": "need", "target_user_id": kim, "to_user_id": park}),
             ("kim", {**one, "action": "done", "seen": "need", "seen_me": "held"}),
             ("lead", {**one, "action": "done", "seen": "need"}), ("lead", {**one, "action": "undo", "seen": "done", "seen_me": "done"}),
             ("lead", {**one, "action": "release", "seen": "need", "target_user_id": lead}), ("out", {**one, "action": "take", "seen": "none"})]
    steps = []
    for name, body in press:
        steps += [(name, "POST", ONE, body), *look]
    items = [{"order_id": "O", "drawing_key": "K1"}, {"order_id": 999, "drawing_key": "K1"}]
    steps += [(name, "POST", BULK, {"part": "cut", "seen": seen, "items": sent}) for name in ("kim", "lead")
              for seen in ("none", "need") for sent in (items, [], "글자", items[:1])]
    note = "/api/orders/O/production/drawing-request"
    steps += [("lead", "POST", note, body) for body in
              ({"targets": [{"key": "K0"}], "note": "가짜 요청"}, {"targets": [], "note": "글"}, {"targets": [{"key": "K0"}]}, None)]
    return steps + look


def wrong_steps() -> list[tuple]:
    good = {"order_id": "O", "drawing_key": "K0", "part": "cut", "action": "take", "seen": "none"}
    steps = []
    for name in (*good, "seen_by", "seen_me", "target_user_id", "to_user_id", "seen_cancel"):
        for value in _WRONG:
            body = {**good, name: value}
            asked = {key: item for key, item in body.items() if item is not None}
            steps += [("lead", "POST", ONE, body), ("lead", "GET", f"{ONE}/cancel-preview", asked), ("lead", "GET", f"{ONE}/receivers", asked)]
    for path in ("part-history", "part-sheet", "part-marks", "inspect-photos", "drawing-notes"):
        for name in ("order_id", "order_ids", "part", "key", "sheet_id", "since", "drawing_key", "owner"):
            steps += [("lead", "GET", f"/api/production/{path}", {"order_id": "O", "part": "cut", "order_ids": "O", "drawing_key": "K0", name: value})
                      for value in ("", "글자", "0", "-1", "9" * 30)]
    return [*steps, ("lead", "POST", ONE, None), ("lead", "POST", BULK, None), ("lead", "POST", ONE, [1])]


def _fill(value, order):
    if isinstance(value, dict):
        return {key: _fill(item, order) for key, item in value.items()}
    if isinstance(value, list):
        return [_fill(item, order) for item in value]
    return {"O": order.id, "K0": order.keys[0], "K1": order.keys[1]}.get(value, value) if isinstance(value, str) else value


def play(client, who: dict, steps: list[tuple]) -> list:
    """요청을 차례로 보내고 답과 끝난 뒤 남은 것을 모은다. 시각과 새로 매긴 번호는 가린다."""
    order, seen = make_order(2, run=False), []
    for name, method, path, sent in steps:
        with client.session_transaction() as sess:
            sess.clear()
        if name:
            login(client, who[name])
        sent = _fill(sent, order)
        asked = {"query_string": sent} if method == "GET" else {"json": sent}
        answer = client.open(path.replace("/O/", f"/{order.id}/"), method=method, **asked)
        seen.append([name, method, path, answer.status_code, answer.get_json(silent=True)])
    db_session.expire_all()
    for model in (ProductionPartMark, OrderEvent, ProductionRun, Notification):
        rows = db_session.query(model).filter_by(order_id=order.id).order_by(model.id)
        seen.append([{c.name: getattr(row, c.name) for c in model.__table__.columns if c.name != "id"} for row in rows])
    saved = db_session.get(Order, order.id)
    seen.append([saved.status, saved.erp_stage_code, saved.mutation_version, saved.structured_data])
    return masked(seen)
