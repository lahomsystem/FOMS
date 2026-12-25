"""출고 패킹 시험의 준비물과 옛 코드 · 새 코드를 견주는 도우미. 이름은 모두 지어낸 값이다."""
from __future__ import annotations

import copy
import itertools
import json
import re

from werkzeug.security import generate_password_hash

from db import db_session
from foms.services.erp_display import get_today_kst
from models import Order, OrderEvent, User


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


def _order(sd: dict) -> int:
    today = get_today_kst().isoformat()
    o = Order(received_date=today, customer_name="가짜고객", phone="010-0000-0000", address="가짜시", product="붙박이장",
              status="CONSTRUCTION", scheduled_date=today, is_erp_order=True, erp_stage_code="CONSTRUCTION", structured_data=sd)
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
_LIST = [{"updates": [{"key": "item0_body", "checked": True}, {"key": "없는 줄", "checked": True}, "글자"]},
         {"updates": [{"key": "item0_door", "issue": "damaged"}]}, {"updates": [{"key": "item0_door", "issue": ""}]},
         {"add": {"label": " 유리 ", "qty": "3"}}, {"add": {"label": "나사", "qty": -2}}, {"add": {"label": "피스", "qty": "여럿"}},
         {"departed": True}, {"updates": _ALL, "departed": True}, {"departed": True}, {"loaded": 1}]
_FACTORY = [{"updates": [{"key": "hardware:1", "checked": True}]}, {"updates": [{"key": "hardware:2", "issue": "short"}]},
            {"add": {"label": "유리", "factory": 2}}, {"add": {"label": "유리"}}, {"loaded": 1}, {"departed": True},
            {"updates": _ALL, "loaded": 1}, {"loaded": 1}, {"loaded": 2}, {"departed": True},
            {"updates": [{"key": "hardware:1", "checked": False}]}]
_WRONG = [{}, {"updates": "글자"}, {"add": []}, {"add": {"label": " "}}, {"loaded": 3}, {"updates": [{"key": "x", "issue": "분실"}]}]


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
