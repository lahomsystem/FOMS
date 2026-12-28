"""생산 자재 시험의 준비물과 옛 저장 · 새 저장을 견주는 도우미. 이름은 모두 지어낸 값이다."""
from __future__ import annotations

import json
import re
from copy import deepcopy
from dataclasses import dataclass
from itertools import count

from flask import template_rendered
from sqlalchemy import inspect as sa_inspect
from werkzeug.security import generate_password_hash

from db import db_session
from foms.areas.production_materials.routes.materials_page import NEW_VIEWS
from foms.services.datetime_kst import get_today_kst
from foms.services.orders.drawing_fix import fix_ident
from models import (
    Order,
    OrderEvent,
    PartnerOrg,
    ProductionMaterial,
    ProductionMaterialNone,
    ProductionMaterialUse,
    SecurityLog,
    User,
)
from foms.web.production import materials_page as old_page
from tests.support.production_floor_assets import with_old_tags
from tests.support.production_materials_paths import PATHS


materials = PATHS.get("materials")
SWITCH = materials.SWITCH_ENV
LIST = "/api/production/materials"
_seq = count(1)


@dataclass(frozen=True)
class Person:
    id: int
    username: str
    role: str
    name: str


def _person(name: str, *, team: str | None = "PRODUCTION", role: str = "STAFF", partner: bool = False) -> Person:
    partner_org_id = None
    if partner:
        org = PartnerOrg(name=f"협력{next(_seq)}")
        db_session.add(org)
        db_session.commit()
        partner_org_id, role, team = org.id, "PARTNER", None
    user = User(username=f"mat_{next(_seq)}", password=generate_password_hash("x"), role=role, team=team, name=name,
                is_active=True, partner_org_id=partner_org_id)
    db_session.add(user)
    db_session.commit()
    return Person(user.id, user.username, user.role, name)


def _login(client, person: Person) -> None:
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = person.id, person.username, person.role


def _order(sheets: int = 2) -> int:
    files = [{"key": f"orders/mat{next(_seq)}/drawing/{i}.png", "filename": f"{i}.png", "sheet_id": f"sheet-{i}"}
             for i in range(1, sheets + 1)]
    sd = {"workflow": {"stage": "PRODUCTION"}, "parties": {"customer": {"name": "홍길동"}}, "drawing_current_files": files}
    order = Order(received_date=get_today_kst().isoformat(), customer_name="홍길동", phone="010-0000-0000", address="가짜시",
                  product="붙박이장", status="PRODUCTION", is_erp_order=True, erp_stage_code="PRODUCTION", structured_data=sd)
    db_session.add(order)
    db_session.commit()
    return order.id


def _idents(order_id: int) -> list[str]:
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    return [fix_ident(e) for e in order.structured_data["drawing_current_files"]]


def _material(name: str = "18T MDF", *, unit: str = "장", category: str = "BOARD", active: bool = True, order: int = 10) -> int:
    row = ProductionMaterial(name=name, category=category, unit=unit, models=[], pinned=True, active=active, sort_order=order)
    db_session.add(row)
    db_session.commit()
    return row.id


def sheet_url(order_id: int, ident: str) -> str:
    return f"/api/orders/{order_id}/production/materials/{ident}"


def put(client, order_id: int, ident: str, lines=None, none: bool = False):
    return client.put(sheet_url(order_id, ident), json={"lines": lines or [], "none": none})


def code(resp) -> str:
    return ((resp.get_json() or {}).get("data") or {}).get("code")


def uses(order_id: int, ident: str | None = None) -> list[ProductionMaterialUse]:
    db_session.expire_all()
    query = db_session.query(ProductionMaterialUse).filter_by(order_id=order_id)
    if ident:
        query = query.filter_by(drawing_ident=ident)
    return query.order_by(ProductionMaterialUse.id).all()


def events(order_id: int) -> list[OrderEvent]:
    db_session.expire_all()
    return db_session.query(OrderEvent).filter_by(order_id=order_id, event_type="PRODUCTION_MATERIAL_SAVED").order_by(OrderEvent.id).all()


def _twin(order_id: int) -> int:
    """도면 열쇠까지 똑같은 주문을 하나 더 만든다."""
    first = db_session.get(Order, order_id)
    skip = ("id", "created_at", "updated_at")
    second = Order(**{c.key: deepcopy(getattr(first, c.key)) for c in sa_inspect(Order).column_attrs if c.key not in skip})
    db_session.add(second)
    db_session.commit()
    return second.id


def _rows(model, *where) -> list[dict]:
    """표의 줄을 견줄 꼴로 — 줄 번호와 시각은 뺀다."""
    skip = ("id", "order_id", "target_id", "created_at", "updated_at", "at", "timestamp")
    keys = [c.key for c in sa_inspect(model).column_attrs if c.key not in skip]
    return [{k: getattr(row, k) for k in keys} for row in db_session.query(model).filter(*where).order_by(*sa_inspect(model).primary_key)]


def _saved(order_id: int) -> dict:
    db_session.expire_all()
    logs = _rows(SecurityLog, SecurityLog.target_type == "order", SecurityLog.target_id == order_id)
    return {
        "uses": _rows(ProductionMaterialUse, ProductionMaterialUse.order_id == order_id),
        "none": _rows(ProductionMaterialNone, ProductionMaterialNone.order_id == order_id),
        "events": _rows(OrderEvent, OrderEvent.order_id == order_id),
        "logs": [{**log, "message": log["message"].replace(f"#{order_id} ", "#<주문> ")} for log in logs],
    }


def _run_save(module, person: Person, order_id: int, ident, lines, none) -> tuple:
    """저장을 부르고 답이나 거절을 준다. 답 속의 주문 번호는 자리만 남긴다."""
    db_session.expire_all()
    try:
        answer = module.save_sheet(db_session, db_session.get(User, person.id), order_id, ident, lines, none)
        db_session.commit()
    except Exception as refusal:  # 두 코드의 거절은 이름만 같은 다른 클래스라 속을 견준다
        db_session.rollback()
        return type(refusal).__name__, getattr(refusal, "code", None), getattr(refusal, "message", None), getattr(refusal, "status", None)
    assert answer["order_id"] == order_id
    text = json.dumps(answer, ensure_ascii=False, default=str)
    shown = text.replace(f'"order_id": {order_id}', '"order_id": "<주문>"').replace(f"/{order_id}/", "/<주문>/")
    result = json.loads(re.sub(r'"(updated_at|at)": "[^"]+"', r'"\1": "<때>"', shown))
    for line in (line for sheet in result["sheets"] for line in sheet["lines"]):
        line.pop("id")  # 줄 번호는 같은 표에 차례로 매겨져 두 주문이 다르다
    return "저장", result, answer["changed"]


_ASSETS = re.compile(r'<(?:link|script) [^>]*(?:production-materials|/production/materials-)[^>]*>(?:</script>)?')


def _screen(client, url: str) -> list:
    """화면 하나의 답: 번호, 옮겨 갈 주소, 틀에 넘긴 값, 그린 글, 제 스타일을 머리에 실었는지. 파일을 싣는 줄은 글에서 뺀다."""
    given = []

    def note(_app, template, context, **_more) -> None:
        if template.name.startswith(("production/materials", "production_materials/")):
            given.append({name: context.get(name) for name in ("can_edit", "categories", "units", "presets")})

    with template_rendered.connected_to(note, client.application):
        answer = client.get(url)
    html = with_old_tags(answer.get_data(as_text=True))
    lines = (line.strip() for line in _ASSETS.sub("", html).splitlines())
    in_head = bool(_ASSETS.search(html.partition("</head>")[0]))
    return [answer.status_code, answer.headers.get("Location"), given, [line for line in lines if line], in_head]


def screens_of_both(client, monkeypatch, url: str) -> tuple[list, list]:
    """같은 화면을 옛 코드와 새 코드로 연다."""
    shown = []
    for views in ({name: getattr(old_page, view.__name__) for name, view in NEW_VIEWS.items()}, NEW_VIEWS):
        for name, view in views.items():
            monkeypatch.setitem(client.application.view_functions, name, view)
        shown.append(_screen(client, url))
    return shown[0], shown[1]
