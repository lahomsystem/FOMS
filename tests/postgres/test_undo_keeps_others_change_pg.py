"""PostgreSQL 두 연결 — 다른 사람이 주문을 바꾸는 순간에 시공 화면의 단추를 눌러도, [취소]가 그 사람이 바꾼 것을 지우지 않는다.

[AS 접수 취소] · [시공 완료 취소] · [시공 불가 취소]는 단추를 누르기 전에 떠 둔 값으로 돌아간다. 저장이 끝나기를
기다리지 않고 뜨면 바꾸기 전 값이 담겨, 취소할 때 새 시공일이나 새 단계가 사라진다.

실행: ``FOMS_TEST_DATABASE_URL`` 이 로컬 PG 를 가리킬 때만(없으면 conftest 가 skip).
"""

from __future__ import annotations

import copy
import threading
from collections.abc import Callable
from types import ModuleType
from typing import Any, NamedTuple

import pytest
from sqlalchemy.orm.attributes import flag_modified

from foms.api.cs import as_orders
from foms.services.orders.state_axes import read_main_stage
from models import Order
from tests.domains.test_construction_undo_1222 import (  # noqa: F401 - told 는 밖으로 보내지 않게 막는 픽스처
    _as, _failed, _full, _ok, _ready, _undo, _view, told)
from tests.domains.test_item_construction_done_api import _fresh, _login, _set_stage
from tests.postgres._helpers import pg_session
from tests.support.pg_row_lock_race import hold_and_write, pg_app  # noqa: F401

NEW_DATE = "2027-03-15"


class Press(NamedTuple):
    """누르는 단추 하나와 누르는 사람, 누르기 전 단계."""

    go: Callable[[Any, int], Any]
    person: dict[str, Any] = {}
    stage: str = "CONSTRUCTION"


PRESSES = {
    "시공팀의 AS 접수": Press(_as),
    "사무실의 AS 접수": Press(_as, {"role": "ADMIN", "team": None}, "PRODUCTION"),
    "시공 완료": Press(_full),
    "시공 불가": Press(_failed),
}


@pytest.fixture(name="register_route")
def _register_route() -> ModuleType:
    """AS 접수 주소가 있는 모듈."""
    return as_orders


def _someone_changes_the_order(document: dict[str, Any]) -> None:
    """시공일을 바꾸고, 생산 중이던 주문이면 시공 단계로 넘긴다."""
    document["schedule"]["construction"]["date"] = NEW_DATE
    document["workflow"]["stage"] = "CONSTRUCTION"


def _order_at(client: Any, stage: str) -> int:
    order_id = _ready(client, split=False)
    if stage != "CONSTRUCTION":
        _set_stage(order_id, stage)
    return order_id


def _press_while_someone_saves(pg_engine: Any, client: Any, order_id: int, press: Press) -> None:
    """다른 사람이 새 값을 적고 아직 저장을 마치지 않았을 때 누른다."""
    out: dict[str, Any] = {}
    holding = threading.Event()
    saving = threading.Thread(
        target=hold_and_write, args=(pg_engine, order_id, _someone_changes_the_order, holding, None, out))
    saving.start()
    assert holding.wait(5.0)
    _ok(press.go(client, order_id))
    saving.join(20.0)
    assert out["blocked"], "저장이 끝나기를 기다리지 않았다"


def _assert_undo_keeps_what_was_saved(client: Any, order_id: int, user_id: int) -> None:
    _ok(_undo(client, order_id, _view(order_id, user_id)["id"]))
    order = _fresh(order_id)
    assert order.structured_data["schedule"]["construction"]["date"] == order.scheduled_date == NEW_DATE
    assert read_main_stage(order) == "CONSTRUCTION"


@pytest.mark.parametrize("name", PRESSES)
def test_undo_keeps_what_was_being_saved(pg_engine, pg_app, name) -> None:  # noqa: F811
    press = PRESSES[name]
    client = pg_app.test_client()
    user_id = _login(client, **press.person)
    order_id = _order_at(client, press.stage)

    _press_while_someone_saves(pg_engine, client, order_id, press)

    _assert_undo_keeps_what_was_saved(client, order_id, user_id)


def test_undo_keeps_what_was_saved_after_closing_was_refused(
        pg_engine, pg_app, register_route, monkeypatch) -> None:  # noqa: F811
    """시공 끝 처리가 거절되면 잠금이 풀린다. 그 틈에 저장된 것도 [AS 접수 취소] 뒤에 남는다."""
    client = pg_app.test_client()
    user_id = _login(client)
    order_id = _order_at(client, "PRODUCTION")

    def refused(db: Any, refused_id: int, _user: Any) -> bool:
        db.rollback()
        someone = pg_session(pg_engine)
        try:
            order = someone.get(Order, refused_id)
            document = copy.deepcopy(order.structured_data)
            _someone_changes_the_order(document)
            order.structured_data = document
            flag_modified(order, "structured_data")
            someone.commit()
        finally:
            someone.close()
        return False

    monkeypatch.setattr(register_route, "close_before_as_register", refused)
    _ok(_as(client, order_id))

    _assert_undo_keeps_what_was_saved(client, order_id, user_id)
