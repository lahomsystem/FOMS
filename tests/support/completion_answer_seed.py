"""완료 목록 답을 통째로 견주는 시험이 함께 쓰는 시드와 요청."""
from __future__ import annotations

import datetime
import importlib
from typing import Any

from werkzeug.security import generate_password_hash

from db import db_session
from models import Order, OrderAttachment, User

#: 시험이 믿는 오늘(수요일). 이번 주는 12월 14일(월) ~ 20일(일)이다.
TODAY = datetime.date(2026, 12, 16)

_CLOCK_MODULES = (
    "foms.api.cs.dashboard",
    "foms.areas.completion.routes.api",
    "foms.areas.completion.service.search",
)


def fix_today(monkeypatch: Any) -> None:
    """옛 코드와 새 코드가 읽는 '오늘'을 :data:`TODAY` 로 고정한다."""
    for name in _CLOCK_MODULES:
        try:
            module = importlib.import_module(name)
        except ModuleNotFoundError:
            continue
        monkeypatch.setattr(module, "get_today_kst", lambda: TODAY, raising=False)


def add(row: Any) -> Any:
    """한 줄을 저장해 돌려준다."""
    db_session.add(row)
    db_session.commit()
    return row


def add_user(username: str, name: str, team: str, role: str = "STAFF") -> User:
    """비밀번호가 ``pw`` 인 계정을 만든다."""
    return add(User(username=username, password=generate_password_hash("pw"), role=role, team=team, name=name))


def add_order(doc: dict | None = None, **columns: Any) -> Order:
    """완료(CS) 상태의 ERP 주문을 만든다. ``columns`` 로 칸을 바꾼다."""
    values: dict[str, Any] = {
        "received_date": "2026-12-01", "customer_name": "시험손님가", "phone": "010-0000-0000",
        "address": "서울 어딘가 1", "product": "시험장", "status": "CS", "is_erp_order": True,
    }
    values.update(columns)
    return add(Order(structured_data=doc or {}, **values))


def add_photo(order: Order, name: str, category: str = "construction", **columns: Any) -> OrderAttachment:
    """주문에 사진 첨부를 하나 단다. 파일 이름과 저장 열쇠는 ``name`` 에서 만든다."""
    values: dict[str, Any] = {
        "filename": f"{name}.jpg", "file_type": "image/jpeg", "storage_key": f"seed/{name}.jpg",
        "created_at": datetime.datetime(2026, 12, 15, 3, 0),
    }
    values.update(columns)
    return add(OrderAttachment(order_id=order.id, category=category, **values))


def login(client: Any, user: User) -> None:
    """그 계정으로 로그인한다. 먼저 들어와 있던 계정은 내보낸다.

    로그인한 채로 보낸 로그인 요청은 무시돼 앞 계정이 그대로 남는다.
    """
    with client.session_transaction() as session:
        session.clear()
    client.post("/login", data={"username": user.username, "password": "pw"})
    with client.session_transaction() as session:
        assert session.get("user_id") == user.id


def ask(client: Any, **params: Any) -> dict:
    """완료 목록을 달라고 하고 답을 돌려준다."""
    res = client.get("/api/orders/completion", query_string=params)
    assert res.status_code == 200
    body = res.get_json()
    assert body["success"] is True
    return body


def add_house(manager: str, workers: list[str], day: str = "2026-12-14", **columns: Any) -> Order:
    """시공한 집 하나. AS 를 한 번 다녀왔고, 그 전에 시공을 못 끝낸 날이 하루 있다."""
    log = [
        {"id": "c1", "ts": "2026-12-15T02:00:00", "by": workers[0], "type": "completion", "round": 1, "text": "다녀옴"},
        {"id": "v1", "ts": "2026-12-15T03:00:00", "by": "시험사무", "type": "verdict", "round": 1,
         "verdict": "resolved", "text": ""},
    ]
    fail = {"id": "f1", "failed_at": "2026-12-11T01:00:00", "failed_by": workers[0], "reason": "site_issue",
            "detail": ""}
    doc = {
        "parties": {"manager": {"name": manager}},
        "shipment": {"construction_workers": workers, "as_log": log},
        "construction_fail_history": [fail],
    }
    return add_order(
        doc, manager_name=manager, erp_construction_date=day, as_axis_status="resolved", **columns,
    )
