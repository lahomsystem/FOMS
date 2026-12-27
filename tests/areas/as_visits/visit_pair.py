"""방문 · 비용 · 기록 · 불량 주소를 옛 코드와 새 코드로 견줄 때 쓰는 준비와 요청."""

from __future__ import annotations

import inspect
from collections.abc import Callable
from types import ModuleType
from typing import Any

import pytest

from foms.api.cs import as_close_no_visit_route, as_fault_routes, as_orders
from foms.areas.as_visits.routes import answers, billing, close_no_visit, fault, log, log_save, visit
from foms.areas.as_visits.service import log as new_log
from foms.areas.as_visits.service import log_change, log_view
from foms.services.orders import as_log as old_log
from tests.areas.as_visits.register_pair import NOW, Left, Side, Step, add_order, add_people, compare, new_run
from tests.support.as_visits_paths import name_in
from tests.support.users import create_user

OLD = (as_orders, as_close_no_visit_route, as_fault_routes)
NEW = (billing, close_no_visit, fault, log, log_save, visit)
#: 저장을 확정하기 앞뒤로 부르는 일. 앞의 둘은 받은 값까지, 나머지는 그린 글까지 적는다.
CALLED = ("_audit_as", "_invalidate_shipment_asrec_caches", "_render_as_log_entry", "_render_as_timeline_cell",
          "_render_as_billing_badge")
REAL = {(place, name): getattr(place, name_in(place, name)) for place in (*OLD, *NEW) for name in CALLED if name_in(place, name)}

#: 처음 접수한 글, 이영희가 쓴 글, 남이 쓴 글, 고칠 수 없는 글, 지운 글.
LINES = [
    {"id": "r1", "type": "reception", "text": "문이 안 닫힘", "by": "이영희", "by_id": 1, "cycle_id": "c1", "round": 1},
    {"id": "r2", "type": "reception", "text": "서랍도 흔들림", "by": "이영희", "by_id": 1, "cycle_id": "c1", "round": 1},
    {"id": "r0", "type": "reception", "text": "지난 건 글", "by": "이영희", "by_id": 1, "cycle_id": "c0", "round": 1},
    {"id": "m1", "type": "memo", "text": "전화함", "by": "이영희", "by_id": 1, "cycle_id": "c1", "round": 1},
    {"id": "m2", "type": "memo", "text": "부품 주문", "by": "김철수", "by_id": 3, "cycle_id": "c1", "round": 1},
    {"id": "s1", "type": "system", "text": "AS 접수", "cycle_id": "c1", "round": 1},
    {"id": "v1", "type": "verdict", "verdict": "resolved", "text": "", "by_id": 1, "cycle_id": "c1", "round": 1},
    {"id": "old", "type": "memo", "text": "예전 글", "legacy": True},
    {"id": "gone", "type": "memo", "text": "지운 글", "by_id": 1, "deleted": True, "cycle_id": "c1", "round": 1},
]


def _record(real: Callable[..., Any], name: str, journal: list[Any]) -> Callable[..., Any]:
    """부른 것을 적는 함수. 넘기지 않은 인자는 기본값으로 채워, 드러내 넘긴 것과 같게 본다."""
    def recorded(*args: Any, **kwargs: Any) -> Any:
        given = inspect.signature(real).bind(*args, **kwargs)
        given.apply_defaults()
        answer = real(*args, **kwargs)
        values = [value if isinstance(value, (str, int, dict, type(None))) else type(value).__name__
                  for value in given.arguments.values()]
        journal.append((name, answer if name.startswith("_render") else values))
        return answer

    return recorded


def watch(side: Side) -> tuple[int, Any]:
    """이 뒤로 부르는 일을 적고, 고치는 시각을 고정한다."""
    for (place, name), real in REAL.items():
        side.patch.setattr(place, name_in(place, name), _record(real, name, side.journal))
    for place in (as_fault_routes, fault, log_change, log_view, new_log, old_log):
        side.patch.setattr(place, "now_utc_naive", lambda: NOW)
    return 0, None


def ask(path: str, method: str = "POST", key: str | None = None, order_id: int = 1, **data: Any) -> Step:
    """주소 하나로 보내는 요청."""
    def step(side: Side) -> tuple[int, Any]:
        headers = {"Idempotency-Key": key} if key else {}
        answer = side.client.open(f"/api/orders/{order_id}/as/{path}", method=method, json=data, headers=headers)
        return answer.status_code, answer.get_json(silent=True)

    return step


def rewrite(log_id: str, text: str, **options: Any) -> Step:
    """기록 한 줄을 고치는 요청."""
    return ask(f"log/{log_id}", "PATCH", text=text, **options)


def hide(log_id: str, **options: Any) -> Step:
    """기록 한 줄을 지우는 요청."""
    return ask(f"log/{log_id}/delete", **options)


def _places(side: Side, name: str) -> list[ModuleType]:
    """그쪽 코드에서 ``name`` 을 들고 있는 모듈."""
    return [place for place in ((answers, *NEW) if side.run is new_run else OLD) if name_in(place, name)]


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
    """잠그고 다시 읽으니 기록이 모두 사라져 있다."""
    name = "_load_order_structured_data_for_update"
    for place in _places(side, name):
        side.patch.setattr(place, name, lambda _order: {"shipment": {}})
    return 0, None


def add_case(status: str = "RECEIVED", **shipment: Any) -> None:
    """지난 건이 하나 있고 지금 건이 ``status`` 인 AS 주문."""
    cycles = [{"cycle_id": "c0", "transitions": [{"to": "COMPLETED"}]},
              {"cycle_id": "c1", "transitions": [{"to": status}]}]
    add_order("COMPLETED", as_lifecycle={"current_cycle_id": "c1", "cycles": cycles},
              shipment={"as_content": "문이 안 닫힘", "as_log": [dict(line) for line in LINES], **shipment})


@pytest.fixture
def staff(app):
    """주소를 부르는 사람들의 번호. 사무실이 1번, 시공팀이 3번이고, 영업팀은 남의 글을 고치지 못한다."""
    people = add_people()
    return {**people, "sales": create_user("sales", "홍길동", role="STAFF", team="SALES").id}


@pytest.fixture
def pair(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 첫 인자는 부르는 사람이고, 나머지는 보내는 요청이다."""
    def run(user_id: int, *steps: Step) -> Left:
        return compare(app, monkeypatch, caplog, user_id, watch, *steps)

    return run
