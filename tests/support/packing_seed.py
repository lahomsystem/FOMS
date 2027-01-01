"""출고 패킹 시험의 준비물과 옛 코드 · 새 코드를 견주는 도우미. 이름은 모두 지어낸 값이다."""
from __future__ import annotations

import copy
import hashlib
import itertools
import json
import re

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.erp_display import get_today_kst
from models import DomainSideEffectOutbox, Order, OrderEvent, OrderMutationReceipt, SecurityLog, User


_seq = itertools.count(1)
URL = "/api/erp/shipment/packing/{}"


def _user(client, *, role="STAFF", team="CONSTRUCTION", name=None, parts=None, lead=False, factory=None) -> User:
    n = next(_seq)
    u = User(username=f"pf-{n}", password=generate_password_hash("x"), role=role, team=team, name=name or f"가짜{n}",
             is_active=True)
    if parts:
        u.production_part = parts[0]
        u.production_parts = list(parts)
    if lead:
        u.production_lead = True
    if factory == 2:
        u.production_factory = 2
    db_session.add(u)
    db_session.commit()
    with client.session_transaction() as s:
        s["user_id"], s["username"], s["role"] = u.id, u.username, u.role
    return u


def _sd(*, n=5, f2=(3, 4), packing=None, direct=0) -> dict:
    code = f"o{next(_seq)}"
    files = [{"key": f"orders/x/drawing/{code}_{j}.png", "filename": f"{code}-도면{j + 1}.png", "sheet_id": f"{code}-s{j}"}
             for j in range(n)]
    files += [{"key": f"orders/x/up/{code}_{j}.pdf", "filename": f"현장사진{j + 1}.pdf"} for j in range(direct)]
    sd = {"workflow": {"stage": "CONSTRUCTION"}, "items": [{"product_name": "붙박이장"}, {"product_name": "화장대"}],
          "drawing_current_files": files,
          "drawing_wizard": {"sheets": [{"id": f"{code}-s{j}", "name": f"방{j}", "product_index": 0 if j < 3 else 1}
                                        for j in range(n)]}}
    if f2:
        sd["drawing_factory"] = {"sheets": {f"{code}-s{j}": 2 for j in f2}, "files": {}}
    if packing is not None:
        sd["shipment"] = {"packing": packing}
    return sd


def _order(sd: dict, **more) -> int:
    today = get_today_kst().isoformat()
    o = Order(received_date=today, customer_name="가짜고객", phone="010-0000-0000", address="가짜시", product="붙박이장",
              status="CONSTRUCTION", scheduled_date=today, is_erp_order=True, erp_stage_code="CONSTRUCTION", structured_data=sd,
              **more)
    db_session.add(o)
    db_session.commit()
    return o.id


def _fresh(oid: int) -> dict:
    db_session.remove()
    return db_session.get(Order, oid).structured_data


def _keys(data: dict, factory: int, kind: str | None = None) -> list[str]:
    return [i["key"] for i in data["items"] if i["factory"] == factory and (kind is None or i["kind"] == kind)]


def _check(client, oid: int, keys: list[str], on: bool = True):
    return client.post(URL.format(oid), json={"updates": [{"key": k, "checked": on} for k in keys]})
_STAMP = re.compile(r"\d{4}-\d\d-\d\dT[\d:.]+(\+00:00)?|custom_\d+")
_ALL = "모두"
_LIST = [{"updates": [{"key": "item0_body", "checked": True}, "글자"]},
         {"updates": [{"key": "item0_door", "checked": True}, {"key": "없는 줄", "checked": True}]},
         {"updates": [{"key": "item0_door", "issue": "damaged"}]}, {"updates": [{"key": "item0_door", "issue": ""}]},
         {"add": {"label": " 유리 ", "qty": "3"}}, {"add": {"label": "나사", "qty": -2}}, {"add": {"label": "피스", "qty": "여럿"}},
         {"departed": True}, {"updates": _ALL, "departed": True}, {"departed": True}, {"loaded": 1}]
_FACTORY = [{"updates": [{"key": "hardware:1", "checked": True}]}, {"updates": [{"key": "hardware:1", "issue": "short"}, {"key": "sheet:남"}, "글자"]}, {"updates": [{"key": "hardware:2", "issue": "short"}]},
            {"add": {"label": "유리", "factory": 2}}, {"add": {"label": "유리"}}, {"loaded": 1}, {"departed": True},
            {"updates": _ALL, "loaded": 1}, {"loaded": 1}, {"loaded": 2}, {"departed": True},
            {"updates": [{"key": "hardware:1", "checked": False}]}]
_WRONG = [{}, {"order_id": "987654", "add": {"label": "남의 줄"}}, {"order_id": 987654, "loaded": 1}, {"updates": "글자"}, {"add": []}, {"add": {"label": " "}}, {"loaded": 3}, {"updates": [{"key": "x", "issue": "분실"}]}]


def _play(client, sd: dict, bodies: list[dict]) -> list:
    """요청을 차례로 보내고 답과, 그때마다 남은 문서와 사건을 모은다. 시각과 새 줄 번호는 가린다."""
    oid = _order(copy.deepcopy(sd))
    seen = []
    for body in bodies:
        if body.get("updates") == _ALL:
            rows = client.get(URL.format(oid)).get_json().get("data", {}).get("items", [])
            body = {**body, "updates": [{"key": row["key"], "checked": True} for row in rows]}
        for answer in (client.post(URL.format(oid), json=body), client.get(URL.format(oid)),
                       client.get(URL.format(oid) + f"?date={get_today_kst().isoformat()}")):
            data = answer.get_json()
            if isinstance(data.get("data"), dict):
                data["data"].pop("mutation_receipt", None)
            seen.append([answer.status_code, data])
        seen.append(_fresh(oid))
    events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id)
    seen.append([[event.event_type, event.payload] for event in events])
    return json.loads(_STAMP.sub("때", json.dumps(seen, ensure_ascii=False, sort_keys=True)))


_BODY = [{"key": "item0_body", "checked": True}]


def _step(body, *, match=None, key=None, put=None) -> dict:
    """요청 하나. `match` 는 If-Match, `key` 는 되풀이 열쇠, `put` 은 보내기 전에 주문 문서를 바꿔 넣는 함수다."""
    return {"body": body, "match": match, "key": key, "put": put}


def _without_packing(sd: dict) -> dict:
    return {name: value for name, value in sd.items() if name != "shipment"}


#: 이름마다 (2공장 장 번호, 차례로 보낼 요청들).
CASES = {
    "버전 어긋남": ((), [_step({"updates": _BODY}, match='"1"'), _step({"departed": True}, match="1"),
                     _step({"updates": _BODY}, match="글자"), _step({"updates": _BODY}, match="2")]),
    "같은 열쇠": ((), [_step({"updates": _BODY}, key="a"), _step({"updates": _BODY}, key="a"),
                    _step({"add": {"label": "유리"}}, key="a"), _step({"loaded": 1}, key="b"),
                    _step({"updates": _BODY}, key="a", put=_without_packing)]),
    "두 공장 같은 열쇠": ((3, 4), [_step({"updates": [{"key": "hardware:1", "checked": True}]}, key="a", match="1"),
                          _step({"updates": [{"key": "hardware:1", "checked": True}]}, key="a", match="1"),
                          _step({"loaded": 1}, key="a"), _step({"updates": [{"key": "hardware:1", "checked": True}]}),
                          _step({"loaded": 1}, match="1")]),
    "글자 문서": ((), [_step({"updates": _BODY}, put=json.dumps), _step({"add": {"label": "유리"}}),
                    _step({"departed": True}, put=json.dumps), _step({"add": {"label": "유리"}}, put=json.dumps)]),
    "두 공장 글자 문서": ((3, 4), [_step({"loaded": 1}, put=json.dumps), _step({"add": {"label": "유리"}})]),
    "사전이 아닌 줄": ((), [_step({"updates": _BODY}, put=lambda sd: {**sd, "shipment": {"packing": {"items": ["글자"]}}}),
                      _step({"departed": True}), _step({"add": {"label": "유리"}})]),
    "출고 칸이 이미 있음": ((), [_step({"updates": _BODY}, put=lambda sd: {**sd, "shipment": {"memo": "뒷문으로"}})]),
    "깨진 글자": ((), [_step({"add": {"label": "\ud800"}}, key="a")]),
}


def _send(client, oid: int, step: dict) -> list:
    """요청 하나를 보내고 답을 준다."""
    headers = {"If-Match": step["match"], "Idempotency-Key": step["key"] and f"{step['key']}-{oid}"}
    answer = client.post(URL.format(oid), json=step["body"], headers={k: v for k, v in headers.items() if v})
    data = answer.get_json()
    if isinstance(data.get("error"), dict):
        data["error"].pop("request_id")  # 요청마다 새로 매기는 번호
    if isinstance(data.get("data"), dict) and data["data"].get("mutation_receipt"):
        data["data"]["mutation_receipt"] = "영수증"
    return [answer.status_code, data, answer.headers.get("Cache-Control")]


def _left(oid: int) -> list:
    """주문에 남은 것: 버전, 문서, 사건, 감사 기록, 영수증, 뒤에 보낼 알림."""
    doc = _fresh(oid)
    scope = hashlib.sha256(f"PACKING_WRITE:{oid}".encode()).hexdigest()
    events = db_session.query(OrderEvent).filter_by(order_id=oid).order_by(OrderEvent.id).all()
    logs = db_session.query(SecurityLog).filter_by(target_type="order", target_id=oid).order_by(SecurityLog.id)
    receipts = db_session.query(OrderMutationReceipt).filter_by(scope_hash=scope).order_by(OrderMutationReceipt.id)
    later = db_session.query(DomainSideEffectOutbox).filter(DomainSideEffectOutbox.order_event_id.in_([e.id for e in events]))
    return [db_session.get(Order, oid).mutation_version, doc,
            [[e.event_type, e.payload, e.created_by_user_id] for e in events],
            [[log.action, log.message, log.detail, log.user_id] for log in logs],
            [[r.policy_id, r.idempotency_key, r.request_hash, r.response_status, r.resulting_versions, r.actor_user_id]
             for r in receipts], later.count()]


def _play_steps(client, sd: dict, steps: list[dict]) -> list:
    """요청마다 답과 남은 것을 모은다. 시각과 주문 번호는 가린다."""
    oid = _order(copy.deepcopy(sd), id=900000 + next(_seq))
    seen = []
    for step in steps:
        if step["put"]:
            order = db_session.get(Order, oid)
            order.structured_data = step["put"](copy.deepcopy(order.structured_data))
            db_session.commit()
        seen.append([_send(client, oid, step), _left(oid)])
    return json.loads(_STAMP.sub("때", json.dumps(seen, sort_keys=True).replace(str(oid), "주문")))
