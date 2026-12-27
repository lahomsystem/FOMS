"""추천 보기와 미리 셈의 시험이 함께 쓰는 출고 줄과 AS 줄. 이름과 주소는 모두 지어낸 것이다."""

from __future__ import annotations

import contextlib
from typing import Any, Iterator
from unittest import mock

from db import db_session
from foms.services import shipment_as_recommendation_cache as asrec_cache
from foms.services.orders.as_cycle_service import register_as_cycle
from models import Order
from tests.areas.ship_recommend.compare import TODAY
from tests.support.session_login import login_new_user

URL = "/api/erp/shipment/as-recommendations"
HASH = "c" * 64


class Board:
    """로그인한 사람 하나와 출고 줄 여럿, AS 줄 여럿."""

    def __init__(
        self, client: Any, *, ships: int = 2, waiting: int = 3, team: str = "CS", role: str = "STAFF",
        login: bool = True, ship: dict | None = None,
    ) -> None:
        self.client = client.application.test_client()
        maker = self.client if login else client.application.test_client()
        self.actor = login_new_user(maker, "board-user", role, team)
        self.as_ids = [self._as_order(number) for number in range(waiting)]
        self.ships = [self.add_ship(number, **(ship or {})) for number in range(ships)]

    @staticmethod
    def _save(**fields: Any) -> int:
        order = Order(**{"received_date": TODAY, "phone": "010", "is_erp_order": True, **fields})
        db_session.add(order)
        db_session.commit()
        return order.id

    def add_ship(self, number: int, **changes: Any) -> int:
        """출고 주문을 하나 더 넣는다. ``changes`` 로 칸을 바꾼다."""
        return self._save(**{
            "status": "IN_CONSTRUCTION", "customer_name": f"출고 {number}", "product": "장",
            "address": "경기 어느 길 " + "1" * (number + 1),
            "structured_data": {
                "schedule": {"construction": {"date": TODAY}},
                "shipment": {"construction_workers": [f"기사{number}", " "]},
            },
            **changes,
        })

    def _as_order(self, number: int) -> int:
        as_id = self._save(
            status="AS_RECEIVED", customer_name=f"에이 {number}", product="AS", address="경기 다른 길 " + "2" * number,
            structured_data={"workflow": {"stage": "CS"}, "shipment": {}},
        )
        register_as_cycle(
            db_session, order_id=as_id, actor_user_id=self.actor, as_content=f"문 파손 {number}",
            received_date=TODAY, scope_hash=HASH, request_hash=HASH,
        )
        db_session.commit()
        return as_id

    def body(self, **changes: Any) -> dict[str, Any]:
        """주소에 보낼 본문. 값이 ``None`` 이면 그 칸을 뺀다."""
        sent = {"order_ids": self.ships, "selected_date": TODAY, **changes}
        return {name: value for name, value in sent.items() if value is not None}

    def change_order(self, order_id: int, **fields: Any) -> None:
        """주문의 칸을 바로 고친다."""
        order = db_session.get(Order, order_id)
        for name, value in fields.items():
            setattr(order, name, value)
        db_session.commit()


class Locks(set):
    """이 프로세스의 잠금 모음. ``busy`` 번째로 묻는 출고 줄은 다른 요청이 셈하고 있는 척한다."""

    def __init__(self, busy: tuple[int, ...] = ()) -> None:
        super().__init__()
        self.busy = busy
        self.asked = 0
        self.held: list[int] = []

    def __contains__(self, key: object) -> bool:
        if not str(key).endswith(":sf") or set.__contains__(self, key):
            return set.__contains__(self, key)
        self.asked += 1
        return self.asked in self.busy

    def add(self, key: str) -> None:
        super().add(key)
        self.held.append(len(self))


@contextlib.contextmanager
def watched_locks(*busy: int) -> Iterator[Locks]:
    """잠금 모음을 바꿔 두고 무엇을 잠갔는지 보게 한다."""
    locks = Locks(busy)
    with mock.patch.object(asrec_cache, "_proc_lock_keys", locks):
        yield locks
