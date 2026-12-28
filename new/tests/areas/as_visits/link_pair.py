"""일정 연결과 영업 택배 주소를 옛 코드와 새 코드로 견줄 때 쓰는 준비와 요청."""

from __future__ import annotations

import copy
import itertools
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest
from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from foms.api.cs import as_orders
from foms.areas.as_visits.queries import measurement_ref
from foms.areas.as_visits.routes import (
    answers,
    ref_order,
    sales_delivery,
    sales_delivery_plan,
    schedule_link,
    schedule_link_plan,
)
from foms.areas.as_visits.service import sales_delivery as delivery_service
from foms.services.crew.assignments import assign_worker
from foms.services.orders.as_cycle_service import register_as_cycle
from foms.services.sales_commission.settings import add_rate, load_settings, save_freelancer
from foms.services.shipment import as_recommendation, as_recommendation_commit
from models import InstallationWorker, Order, OrderFreelancerLink, OrderScheduleDate, User
from tests.support.as_visits_paths import name_in
from tests.areas.as_visits.register_pair import NOW, Left, Side, Step, add_order, add_people, compare, new_run

NEW = (answers, measurement_ref, ref_order, sales_delivery, sales_delivery_plan, schedule_link, schedule_link_plan,
       delivery_service)
#: 부른 차례와 받은 값을 적는 일.
CALLED = ("_audit_as", "_invalidate_shipment_asrec_caches", "apply_as_recommendation_and_commit",
          "cancel_or_detach_as_recommendation_and_commit", "detach_as_recommendation_and_commit",
          "has_as_recommendation_snapshot", "can_read_ref_order", "is_freelancer_name", "resolve_assignable_manager")
REAL = {(place, name): getattr(place, name_in(place, name)) for place in (as_orders, *NEW) for name in CALLED if name_in(place, name)}
HASH = "a" * 64
FREELANCER = "가짜담당"
_numbers = itertools.count(1)


def _places(side: Side, name: str) -> list[ModuleType]:
    """그쪽 코드에서 ``name`` 을 들고 있는 모듈."""
    return [place for place in (NEW if side.run is new_run else (as_orders,)) if name_in(place, name)]


def _record(real: Callable[..., Any], name: str, journal: list[Any]) -> Callable[..., Any]:
    """부를 때마다 받은 값을 적는 함수. 표의 줄은 번호로 적는다."""
    def plain(value: Any) -> Any:
        if hasattr(value, "__tablename__"):
            return f"{value.__tablename__} {value.id}"
        return value if isinstance(value, (str, int, dict, type(None))) else type(value).__name__

    def recorded(*args: Any, **kwargs: Any) -> Any:
        journal.append((name, [plain(item) for item in args], {key: plain(item) for key, item in kwargs.items()}))
        return real(*args, **kwargs)

    return recorded


def watch(side: Side) -> tuple[int, Any]:
    """이 뒤로 부르는 일을 적고, 저장하는 시각을 고정한다."""
    for (place, name), real in REAL.items():
        side.patch.setattr(place, name_in(place, name), _record(real, name, side.journal))
    for place in (delivery_service, as_recommendation, as_recommendation_commit):
        side.patch.setattr(place, "now_utc_naive", lambda: NOW)
    return 0, None


def ask(path: str, action: Any = None, ref: Any = None, key: str | None = None, order_id: int = 1, **data: Any) -> Step:
    """주소 하나로 보내는 요청."""
    body = {name: value for name, value in {"action": action, "ref_order_id": ref, **data}.items() if value is not None}

    def step(side: Side) -> tuple[int, Any]:
        headers = {"Idempotency-Key": key} if key else {}
        answer = side.client.post(f"/api/orders/{order_id}/{path}", json=body, headers=headers)
        return answer.status_code, answer.get_json(silent=True)

    return step


def link(action: Any = None, ref: Any = None, **options: Any) -> Step:
    """일정 연결 요청."""
    return ask("as/schedule-link", action, ref, **options)


def deliver(action: Any = None, ref: Any = None, **options: Any) -> Step:
    """영업 택배 요청."""
    return ask("sales-delivery", action, ref, **options)


def broken(name: str, err: Exception) -> Step:
    """이 뒤로 ``name`` 을 부르면 ``err`` 가 난다."""
    def step(side: Side) -> tuple[int, Any]:
        def fail(*_args: Any, **_kwargs: Any) -> None:
            raise err

        places = _places(side, name)
        assert places, name
        for place in places:
            side.patch.setattr(place, name, fail)
        return 0, None

    return step


def emptied(side: Side) -> tuple[int, Any]:
    """잠그고 다시 읽으니 연결과 배정이 사라져 있다."""
    name = "_load_order_structured_data_for_update"
    for place in _places(side, name):
        side.patch.setattr(place, name, lambda _order: {"shipment": {}, "schedule": {}})
    return 0, None


def edited(order_id: int, change: Callable[[Order, dict[str, Any]], None]) -> Step:
    """요청 사이에 다른 화면에서 주문을 고친다."""
    def step(_side: Side) -> tuple[int, Any]:
        db_session.expire_all()
        order = db_session.get(Order, order_id)
        document = copy.deepcopy(order.structured_data)
        change(order, document)
        order.structured_data = document
        flag_modified(order, "structured_data")
        db_session.commit()
        return 0, None

    return step


def add_as(user_id: int, **document: Any) -> int:
    """접수한 AS 주문. 접수하면 지난 방문일과 연결을 지우므로 ``document`` 는 그 뒤에 적는다."""
    order_id = add_order("CS").id
    register_as_cycle(db_session, order_id=order_id, actor_user_id=user_id, as_content="문이 안 닫힘",
                      received_date="2026-04-01", scope_hash=HASH, request_hash=HASH)
    db_session.commit()
    edited(order_id, lambda _order, written: written.update(copy.deepcopy(document)))(None)
    return order_id


def add_ship(date: str | None, *names: str, stage: str = "CONSTRUCTION") -> int:
    """``date`` 에 ``names`` 가 시공하는 주문."""
    order = add_order(stage, schedule={"construction": {"date": date}} if date else {},
                      shipment={"construction_workers": list(names)})
    order.erp_construction_date = date
    for name in names:
        worker = InstallationWorker(external_worker_id=f"w{next(_numbers)}", display_name=name, is_active=True)
        db_session.add(worker)
        db_session.commit()
        assign_worker(db_session, order_id=order.id, worker_id=worker.id)
    db_session.commit()
    return order.id


def add_measure(*dates: str, manager: Any = "박실측", written: Any = None) -> int:
    """실측 주문. ``dates`` 는 일정 표에, ``written`` 은 문서에 적힌 실측일이다."""
    order = add_order("MEASURE", schedule={"measurement": {"date": written}}, parties={"manager": manager})
    db_session.add_all([OrderScheduleDate(order_id=order.id, kind="measurement", date=date, source="test")
                        for date in dates])
    db_session.commit()
    return order.id


def add_freelancer(order_id: int) -> int:
    """``order_id`` 만 자기 주문인 프리랜서의 번호."""
    user = User(username="free", name=FREELANCER, password="x", role="STAFF", team="SALES", is_active=True)
    db_session.add(user)
    db_session.commit()
    version, _settings, _changed = save_freelancer(
        db_session, user.id, {"match_name": FREELANCER, "start_month": "2020-01", "tax_type": "NONE", "active": True},
        base_version=load_settings(db_session)[0], actor_user_id=None)
    db_session.commit()
    rate = {"effective_month": "2020-01", "lahom_bp": 400, "haud_bp": 600, "personal_bp": 800}
    add_rate(db_session, user.id, rate, base_version=version, actor_user_id=None)
    db_session.add(OrderFreelancerLink(order_id=order_id, user_id=user.id, relation="MANAGER_PRIMARY"))
    db_session.commit()
    return user.id


@pytest.fixture
def office(app):
    """주소를 부르는 사무실 직원의 번호."""
    return add_people()["office"]


@pytest.fixture
def pair(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 첫 인자는 부르는 사람이고, 나머지는 보내는 요청이다."""
    def run(user_id: int, *steps: Step) -> Left:
        return compare(app, monkeypatch, caplog, user_id, watch, *steps)

    return run
