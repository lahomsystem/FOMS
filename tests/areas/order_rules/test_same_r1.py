"""주문 쓰기 문을 나눈 새 코드가 옛 코드와 같은 답 · 같은 기록 · 같은 오류를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import datetime
import hashlib
import itertools
from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from foms.areas.order_rules.queries import mutation as new_queries
from foms.areas.order_rules.service import mutation as new
from foms.services.common.dashboard_cache import MUTATION_CACHE_INTENT_KEY
from foms.services.orders import revision as old
from models import Order, OrderMutationReadResource, OrderMutationReceipt, User
from tests.postgres._helpers import pg_session

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
HASH = hashlib.sha256(b"x").hexdigest()
# 판 번호 같은 작은 수와 헷갈리지 않는 주문 번호
ORDER_IDS = itertools.count(700_001)


class Desk:
    """옛 코드나 새 코드 하나를 같은 자료 위에서 돌리는 자리."""

    def __init__(self, engine: Any, code: Any, name: str) -> None:
        self.engine, self.code, self.db = engine, code, pg_session(engine)
        self.orders = [
            Order(id=next(ORDER_IDS), received_date="2026-01-01", customer_name="손님", phone="010-0000-0000", address="서울", product="장",
                  erp_stage_code="MEASURE", structured_data={"n": 0, "workflow": {"stage": " DRAWING "}})
            for _ in range(2)
        ]
        user = User(username=f"same_r1_{name}_{self.orders[0].id}", password="x", name="작업자", role="STAFF", is_active=True)
        self.db.add_all([user, *self.orders])
        self.db.commit()
        self.actor, self.ids = user.id, [order.id for order in self.orders]

    def add_one(self, _db: Session, orders: list[Order]) -> dict[int, list[str]]:
        for order in orders:
            order.structured_data = {**order.structured_data, "n": order.structured_data["n"] + 1}
            order.erp_stage_code = "PRODUCTION"
        return {orders[0].id: ["ORDERS_INDEX"]}

    def write(self, db: Session | None = None, **changed: Any) -> Any:
        """한 번 쓰고 커밋한다. 막히면 되돌린다. 답이나 오류를 견줄 수 있는 모양으로 돌려준다."""
        db = db or self.db
        asked = {"actor_user_id": self.actor, "policy_id": "P", "order_ids": self.ids[::-1], "scope_hash": HASH,
                 "request_hash": HASH, "mutation": self.add_one, "now": NOW, **changed}
        try:
            result = self.code.execute_order_mutation(db, **asked)
        except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
            db.rollback()
            return (type(error).__name__, getattr(error, "status_code", None), getattr(error, "error_code", None),
                    self.plain(getattr(error, "current_versions", None)), self.plain(str(getattr(error, "orig", error))))
        same_id = result.body["mutation_receipt"] == result.read_receipt_id
        db.commit()
        return result.replayed, result.headers, same_id, self.plain(result.body["resources"])

    def plain(self, value: Any) -> str:
        """주문 번호와 사람 번호를 차례 이름으로 바꾼 글자."""
        shown = str(value)
        for i, number in enumerate(self.ids):
            shown = shown.replace(str(number), f"<주문{i}>")
        return shown.replace(f"({self.actor})", "(<사람>)").split("DETAIL:  Failing row")[0].split("CONTEXT:")[0]

    def records(self) -> list[Any]:
        """적힌 영수증 · 읽기 자원 · 주문."""
        self.db.expire_all()
        mine = self.db.query(OrderMutationReceipt).filter_by(actor_user_id=self.actor).order_by(OrderMutationReceipt.id)
        rows: list[Any] = []
        for receipt in mine:
            body = {**receipt.response_body, "mutation_receipt": receipt.response_body["mutation_receipt"] == receipt.read_receipt_id}
            children = self.db.query(OrderMutationReadResource).filter_by(read_receipt_id=receipt.read_receipt_id)
            rows.append((
                receipt.policy_id, receipt.idempotency_key, receipt.scope_hash, receipt.request_hash, receipt.response_status,
                self.plain(body), self.plain(receipt.resulting_versions), receipt.read_expires_at, receipt.expires_at,
                sorted((self.plain(c.order_id), c.resulting_version, self.plain(c.changed_cache_families_json)) for c in children),
            ))
        return rows + [(o.mutation_version, o.structured_data, o.erp_stage_code) for o in self.orders]


def both(engine: Any, story: Callable[[Desk], Any]) -> tuple[Any, list[Any]]:
    """같은 이야기를 옛 코드와 새 코드로 돌려 답과 기록이 같은지 보고, 그 답과 기록을 돌려준다."""
    seen = []
    for name, code in (("old", old), ("new", new)):
        desk = Desk(engine, code, name)
        try:
            seen.append((story(desk), desk.records()))
        finally:
            desk.db.close()
    assert seen[0] == seen[1]
    return seen[1]


def test_plain_write(pg_engine: Any) -> None:
    answer, records = both(pg_engine, lambda d: (d.write(response_status=201), d.plain(d.db.info.get(MUTATION_CACHE_INTENT_KEY))))
    assert answer[0][0] is False and records[0][4] == 201
    assert [row[0] for row in records[1:]] == [2, 2]


def test_cache_intent_before_commit(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        def to_trash(db: Session, orders: list[Order]) -> dict[int, list[str]]:
            desk.add_one(db, orders)
            return {orders[1].id: ["TRASH_INDEX"]}

        asked = {"actor_user_id": desk.actor, "policy_id": "P", "order_ids": desk.ids, "scope_hash": HASH, "request_hash": HASH}
        steps = []
        for change in (desk.add_one, to_trash):
            desk.code.execute_order_mutation(desk.db, **asked, mutation=change)
            steps.append(desk.plain(desk.db.info[MUTATION_CACHE_INTENT_KEY]))
        desk.db.rollback()
        return steps

    answer, _ = both(pg_engine, story)
    assert "'broad': False" in answer[0] and "'broad': True" in answer[1] and "DRAWING" in answer[0]


def test_same_request_twice(pg_engine: Any) -> None:
    late = NOW + datetime.timedelta(hours=24, seconds=1)

    def story(desk: Desk) -> Any:
        key = {"idempotency_key": "k"}
        return [desk.write(**key), desk.write(**key), desk.write(**key, now=NOW + datetime.timedelta(hours=24)),
                desk.write(**key, request_hash="b" * 64), desk.write(**key, now=late), desk.write(**key, policy_id="Q")]

    answer, records = both(pg_engine, story)
    assert [step[0] for step in answer] == [False, True, True, "IdempotencyKeyConflictError", "IdempotencyKeyExpiredError", False]
    assert records[-1][0] == 3


def test_someone_else_changed_it(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        first, second = desk.ids
        return [desk.write(expected_versions={first: 1, second: 9}), desk.write(expected_versions={second: 9}, require_if_match=True),
                desk.write(require_if_match=True), desk.write(expected_versions={first: 1, second: 1}, require_if_match=True),
                desk.write(expected_versions={first: 1})]

    answer, _ = both(pg_engine, story)
    assert [step[0] for step in answer] == [
        "RevisionConflictError", "PreconditionRequiredError", "PreconditionRequiredError", False, "RevisionConflictError"]
    assert answer[0][1:3] == (409, "REVISION_CONFLICT")


def test_wrong_order_numbers(pg_engine: Any) -> None:
    answer, records = both(pg_engine, lambda d: [
        d.write(order_ids=[]), d.write(order_ids=range(1, 1002)), d.write(order_ids=[d.ids[0], 999_999_999]),
        d.write(order_ids=[d.ids[0]] * 3)])
    assert [step[0] for step in answer] == ["ValueError", "ValueError", "OrderNotFoundError", False]
    assert [row[0] for row in records[1:]] == [2, 1]


def test_same_key_on_another_order(pg_engine: Any) -> None:
    """바꾸는 사이에 같은 열쇠의 요청이 다른 주문을 먼저 바꿨다. 먼저 적힌 답을 주고 이번 변경은 되돌린다."""
    def story(desk: Desk) -> Any:
        first, second = desk.ids
        other = pg_session(desk.engine)
        inside = []

        def beaten(db: Session, orders: list[Order]) -> dict[int, list[str]]:
            inside.append(desk.write(other, order_ids=[second], idempotency_key="k"))
            return desk.add_one(db, orders)

        try:
            return desk.write(order_ids=[first], idempotency_key="k", mutation=beaten), inside
        finally:
            other.close()

    answer, records = both(pg_engine, story)
    assert answer[0][0] is True and "<주문1>" in answer[0][3]
    assert [row[0] for row in records[1:]] == [1, 2]


@pytest.mark.parametrize("key", [None, "k"])
def test_receipt_that_cannot_be_saved(pg_engine: Any, key: str | None) -> None:
    """없는 사람 번호라 영수증을 못 적는다. 같은 오류를 내고 주문은 그대로다."""
    answer, records = both(pg_engine, lambda d: d.write(actor_user_id=999_999_999, idempotency_key=key))
    assert answer[0] == "IntegrityError" and [row[0] for row in records] == [1, 1]


def test_waited_too_long_for_the_lock(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        holder = pg_session(desk.engine)
        try:
            holder.query(Order).filter(Order.id == desk.ids[0]).with_for_update().one()
            desk.db.execute(text("SET LOCAL lock_timeout = '150ms'"))
            return desk.write()
        finally:
            holder.rollback()
            holder.close()

    answer, _ = both(pg_engine, story)
    assert answer[0] == "OperationalError" and "lock timeout" in answer[4]


def test_stale_and_edited_objects(pg_engine: Any) -> None:
    """잠그기 전에 읽어 둔 주문은 최신 값으로 다시 읽고, 부르는 쪽이 고쳐 둔 주문은 그 값을 지킨다."""
    def story(desk: Desk) -> Any:
        stale, edited = desk.orders
        assert stale.structured_data["n"] == 0 and edited.structured_data["n"] == 0
        other = pg_session(desk.engine)
        for order in other.query(Order).filter(Order.id.in_(desk.ids)):
            order.structured_data, order.mutation_version = {"n": 50}, 7
        other.commit()
        other.close()
        with desk.db.no_autoflush:
            edited.structured_data = {"n": 100}
            return desk.write()

    _, records = both(pg_engine, story)
    assert records[1][:2] == (8, {"n": 51}) and records[2][1] == {"n": 101}


def test_single_write_and_row_lock(pg_engine: Any) -> None:
    def story(desk: Desk) -> Any:
        lock = new_queries.lock_order_row if desk.code is new else old.lock_order_row
        locked = lock(desk.db, desk.ids[0])
        result = desk.code.execute_single_order_write(
            desk.db, order_id=locked.id, actor_user_id=desk.actor, policy_id="P", payload={"a": "가"},
            write=lambda order: setattr(order, "structured_data", {"n": 5}))
        desk.db.commit()
        desk.code.bump_mutation_version(locked)
        desk.db.commit()
        receipt = desk.db.query(OrderMutationReceipt).filter_by(read_receipt_id=result.read_receipt_id).one()
        # 범위 지문과 시각은 옛것과 새것이 다를 수밖에 없다. 저마다 셈이 맞는지 보고 같은 값으로 덮는다.
        assert receipt.scope_hash == hashlib.sha256(f"P:{desk.ids[0]}".encode()).hexdigest()
        assert receipt.expires_at - receipt.read_expires_at == datetime.timedelta(hours=24, seconds=-120)
        receipt.scope_hash, receipt.read_expires_at, receipt.expires_at = HASH, NOW, NOW
        desk.db.commit()
        return desk.plain(result.body["resources"]), lock(desk.db, 999_999_999)

    _, records = both(pg_engine, story)
    assert records[1][:2] == (3, {"n": 5})
