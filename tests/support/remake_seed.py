"""재제작 시험의 준비물과 옛 코드 · 새 코드를 견주는 도우미. 이름 · 주소는 지어낸 것."""
from __future__ import annotations

import datetime
import itertools
import json
import re

from werkzeug.security import generate_password_hash

import foms.api.remake as old_api
from db import db_session
from foms.areas.remake.routes.remake import NEW_VIEWS
from models import Notification, Order, OrderAttachment, OrderConstructionAttempt, OrderEvent, User


_seq = itertools.count(1)


def _login(client, *, role: str = "ADMIN", team: str | None = "CS") -> User:
    n = next(_seq)
    user = User(username=f"remake-{n}", password=generate_password_hash("pw"), role=role, team=team,
                name=f"가짜사람{n}", is_active=True)
    db_session.add(user)
    db_session.commit()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = user.id, user.username, user.role
    return user


def _order(*, stage: str = "CONSTRUCTION", order_id: int | None = None) -> int:
    sd = {"workflow": {"stage": stage}, "shipment": {"construction_workers": ["가짜기사"]},
          "parties": {"customer": {"name": "가짜고객"}},
          "items": [{"product_name": "가짜 붙박이장", "spec_width": "1200", "quantity": 2},
                    {"product_name": "가짜 신발장", "quantity": 1}]}
    order = Order(id=order_id, received_date="2026-11-01", customer_name="가짜고객", phone="010-0000-0000", address="가짜시 가짜로 1",
                  product="가짜장", status=stage, manager_name="가짜영업", is_erp_order=True,
                  erp_stage_code=stage, structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _reload(order_id: int) -> Order:
    db_session.expire_all()
    return db_session.get(Order, order_id)


def _post(client, oid: int, path: str = "", body: dict | None = None, key: str | None = None):
    headers = {"Idempotency-Key": key} if key else {}
    return client.post(f"/api/orders/{oid}/remake{path}", json=body or {}, headers=headers)


def _register(client, oid: int, **extra):
    return _post(client, oid, "", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집", **extra})


def _status(oid: int) -> str | None:
    return _reload(oid).remake_status
_MASKS = (
    (re.compile(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{32}\b"), "번호"),
    (re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:[\d:.]+(\+\d\d:\d\d)?"), "때"),
)
_REG = ("", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집"}, "k-reg")
_VISIT = {"date": "2026-12-20", "time": "10:00", "workers": ["가짜재방문"]}
_WRONG = [("/decide", {"route": "factory"}), ("/cancel", {}), ("", {}), ("", {"item_refs": ["idx:0"]}),
          ("", {"item_refs": "글자", "reason": "make"}), ("", {"item_refs": ["idx:9"], "reason": "make"}),
          ("", {"item_refs": ["idx:0"], "reason": "없는 까닭"}), ("/photos", {"photo_ids": ["사진"]}),
          ("/photos", {"photo_ids": [99999999]}), ("", {**_REG[1], "photo_ids": [99999999]}), ("/visit", _VISIT), ("pay", {})]
_FLOWS = {
    "공장으로": [*_WRONG, ("/photos", {"photo_ids": "내 사진"}), ("", {**_REG[1], "photo_ids": "내 사진"}, "k-reg"),
             ("", {**_REG[1], "photo_ids": "내 사진"}, "k-reg"), ("", _REG[1], "k-reg"), ("", _REG[1]),
             ("/make", {"step": "start"}), ("/visit", {}), ("/visit", _VISIT, "k-v"), ("/visit", _VISIT, "k-v"),
             ("/visit", {**_VISIT, "date": "글자"}), ("/visit", {**_VISIT, "workers": ["가짜재방문", "가짜둘째"]}),
             ("/decide", {"route": "없음"}), ("/decide", {"route": "factory", "decided_reason": "make"}), ("/cancel", {}),
             ("/make", {"step": "없음"}), ("/make", {"step": "done"}), ("/make", {"step": "start"}), ("/make", {"step": "done"}),
             ("pay", {"amount": "글자"}), ("pay", {"amount": -1}), ("pay", {"amount": 30000}), ("pay", {"amount": 0})],
    "도면 고치기": [_REG, ("/decide", {"route": "fix", "decided_reason": "없는 까닭"}), ("/decide", {"route": "fix"}), ("/cancel", {}),
               ("/make", {"step": "start"})],
    "취소하고 다시": [("", {**_REG[1], "rest_installed": False}), ("/cancel", {"note": " 가짜 까닭 "}, "k-c"),
                ("/cancel", {"note": " 가짜 까닭 "}, "k-c"), ("/cancel", {}), _REG, ("/cancel", {})],
}


def _kept(oid: int) -> list:
    """요청 하나가 끝난 뒤 주문 문서 · 재시공 칸 · 방문 줄에 남은 것."""
    order = _reload(oid)
    visits = db_session.query(OrderConstructionAttempt).filter_by(order_id=oid).order_by(OrderConstructionAttempt.id)
    skip = {"id", "order_id", "created_at", "updated_at"}
    return [order.status, order.erp_stage_code, order.remake_status, order.structured_data,
            [{c.name: getattr(v, c.name) for c in v.__table__.columns if c.name not in skip} for v in visits]]


def _play(client, steps: list[tuple]) -> list:
    """요청을 차례로 보내고 답과 남은 것을 모은다. 시각과 새로 매긴 번호는 가린다."""
    oid, photo_id, seen = _order(order_id=71000000 + next(_seq)), 72000000 + next(_seq), []
    photo = OrderAttachment(id=photo_id, order_id=oid, filename="가짜.jpg", file_type="image", category="construction",
                            file_size=1, storage_key=f"가짜/{oid}.jpg")
    db_session.add(photo)
    db_session.commit()
    for path, sent, *key in steps:
        body = {k: [photo_id] if v == "내 사진" else v for k, v in sent.items()}
        if path == "pay":
            cycles = json.dumps(_reload(oid).structured_data)
            found = re.search(r'"cycle_id": "([^"]+)"', cycles)
            body = {"order_id": oid, "cycle_id": found[1] if found else "", **body} if sent else body
            answer = client.post("/api/installer-pay/remake-line", json=body)
        else:
            answer = _post(client, oid, path, body, *(f"{k}-{oid}" for k in key))
        form = client.get(f"/api/orders/{oid}/remake/form")
        seen.append([path, answer.status_code, answer.get_json(), form.status_code, form.get_json(), _kept(oid)])
    events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)
    seen.append([[e.event_type, e.payload] for e in events])
    notices = db_session.query(Notification).filter_by(order_id=oid).order_by(Notification.id)
    seen.append([[n.notification_type, n.title, n.message, n.target_team] for n in notices])
    text = json.dumps(seen, ensure_ascii=False, sort_keys=True, default=str)
    for pattern, word in _MASKS:
        text = pattern.sub(word, text)
    text = text.replace(str(oid), "71").replace(str(photo_id), "72")
    return json.loads(re.sub(r'"(\w*(event|attempt|receipt)_id)": \d+', r'"\1": 0', text))


def _masked(value) -> list:
    """시각과 새로 매긴 번호를 가린 값."""
    text = json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)
    for pattern, word in _MASKS:
        text = pattern.sub(word, text)
    return json.loads(text)


def _both_views(client, monkeypatch, ask) -> list:
    """옛 view 와 새 view 를 번갈아 끼우고 같은 물음의 답(코드 · 본문 · 저장 금지 머리글)을 모은다."""
    seen = []
    for views in ({name: getattr(old_api, name.split(".")[1]) for name in NEW_VIEWS}, NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        seen.append([(a.status_code, a.get_json(), a.headers.get("Cache-Control")) for a in ask()])
    return seen
_NOW = datetime.datetime(2026, 12, 20, 1, 2, 3)
_REGISTER = ("register_remake", {"item_refs": ["idx:0"], "reason": "make", "note": "가짜 흠집"})
_DECIDE = ("decide_remake", {"route": "factory", "decided_reason": "drawing"})
_CALLS = {
    "나머지는 달았다": [_REGISTER, _DECIDE, ("make_remake", {"step": "start"}),
                 ("set_remake_visit", {"date": "2026-12-21", "time": "오전", "workers": ["가짜둘째"]}),
                 ("make_remake", {"step": "done"}), ("set_remake_pay", {"amount": 30000}), ("close_on_complete", {})],
    "하나도 못 달았다": [("register_remake", {**_REGISTER[1], "rest_installed": False}), ("cancel_remake", {"note": "가짜 까닭"})],
    "정한 뒤 취소": [_REGISTER, _DECIDE, ("cancel_remake", {})],
    "억지로 완료": [_REGISTER, ("close_on_forced_complete", {}), ("close_on_forced_complete", {})],
    "주문 취소": [_REGISTER, ("close_on_order_cancel", {}), ("close_on_order_cancel", {})],
}


def _call(svc, oid: int, name: str, values: dict, actor: int):
    order = _reload(oid)
    if name.startswith("close_on"):
        return getattr(svc, name)(order, actor_user_id=actor, now=_NOW)
    if name != "make_remake":
        values = {"actor_name": "가짜사람", **values} if name in ("register_remake", "set_remake_visit", "set_remake_pay") else values
    if name == "set_remake_pay":
        values = {**values, "cycle_id": order.structured_data["remake"]["current_cycle_id"]}
    result = getattr(svc, name)(db_session, order_id=oid, actor_user_id=actor, scope_hash=f"{oid}-{name}-{values}"[:64],
                                request_hash="같은 요청", now=_NOW, **values)
    return result.replayed
