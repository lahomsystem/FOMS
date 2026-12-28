"""휴지통 주문을 아주 지우는 새 코드가 옛 코드와 같은 줄을 지우고 같은 줄을 남기는지 본다.

같은 자료를 한 번 심고, 옛 코드로 돌린 뒤 되돌리고, 새 코드로 다시 돌려 견준다. 시험용으로 만든 DB 에서만 돈다.
"""

from __future__ import annotations

import datetime
import json
import re
from collections.abc import Callable, Iterator
from dataclasses import asdict
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event, func, select, text
from sqlalchemy.engine import Connection, Engine
from sqlalchemy.orm import Session

from foms.areas.order_upkeep.service import retention_apply as new_apply
from foms.areas.order_upkeep.service import retention_plan as new_plan
from foms.services.common.table_version_counter import SESSION_DIRTY_TABLES_KEY
from foms.services.orders import delete_retention as old
from foms.services.security.ops_approval import (
    compute_scope_sha256,
    nonce_hash_from_secret,
)
from models import (
    Base,
    Notification,
    OpsApprovalRequest,
    Order,
    OrderAttachment,
    OrderEvent,
    OrderMutationReadResource,
    OrderMutationReceipt,
    UploadDraft,
    User,
)
from tests.support.new_names import name_in
from tests.support.ops_approval_seed import principal_version

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
SECRET = b"s" * 32
ADMIN = 1_020_001
AGED, AGED_BARE, AGED_THIRD, TOO_YOUNG, ON_THE_LINE, RESTORED, ODD_DATE, LIVE = range(1_120_001, 1_120_009)
DUE = [AGED, AGED_BARE, AGED_THIRD]
RECEIPT = "00000000-0000-4000-8000-000000000001"
NEW = SimpleNamespace(name="new", modules=(new_apply, new_plan), **{
    name: getattr(new_apply, name) for name in ("build_delete_plan", "apply_delete_retention", "select_retention_targets", "_ops_scope")})
OLD = SimpleNamespace(name="old", modules=(old,), **{
    name: getattr(old, name) for name in ("build_delete_plan", "apply_delete_retention", "select_retention_targets", "_ops_scope")})


def _order(number: int, deleted_at: str | None) -> Order:
    return Order(id=number, received_date="2024-01-01", customer_name="홍길동", phone="010-0000-0000", address="서울", product="장",
                 status="RECEIVED", deleted_at=deleted_at, created_at=NOW, structured_data={"n": number, "금액": 1.5, "칸": [None, "가"]})


def _seed(db: Session) -> None:
    """기간이 지난 셋과 지우면 안 되는 다섯. 첫 주문과 산 주문에는 딸린 줄도 붙인다."""
    def ago(**spent: int) -> str:
        return (NOW - datetime.timedelta(**spent)).strftime("%Y-%m-%d %H:%M:%S")

    db.add(User(id=ADMIN, username="same_u1a", password="x", name="김철수", role="ADMIN", is_active=True))
    db.flush()
    db.add_all([
        _order(AGED, ago(days=400)), _order(AGED_BARE, ago(days=365, seconds=1)), _order(AGED_THIRD, ago(days=900)),
        _order(TOO_YOUNG, ago(days=364)), _order(ON_THE_LINE, ago(days=365)), _order(RESTORED, None),
        _order(ODD_DATE, "2020-01-01"), _order(LIVE, None),
    ])
    db.add(OrderMutationReceipt(
        read_receipt_id=RECEIPT, actor_user_id=ADMIN, policy_id="P", scope_hash="a" * 64, request_hash="b" * 64, response_status=200,
        response_body={}, resulting_versions={}, read_expires_at=NOW, expires_at=NOW))
    db.flush()
    for number in (AGED, LIVE):
        for name in ("가", "나"):
            db.add(OrderAttachment(order_id=number, filename=f"{name}.jpg", file_type="image", category="measurement", file_size=1,
                                   storage_key=f"uploads/{number}/{name}.jpg", thumbnail_key=f"orders/{number}/{name}.jpg"))
        db.add_all([
            OrderMutationReadResource(read_receipt_id=RECEIPT, order_id=number, resulting_version=1, changed_cache_families_json=[]),
            Notification(order_id=number, notification_type="T", title="알림"),
            OrderEvent(order_id=number, event_type="T", payload={}),
            UploadDraft(order_id=number, kind="as_cycle", object_keys=[f"drafts/{number}.jpg"], expires_at=NOW),
        ])
    db.commit()


def _approval(db: Session, plan: dict[str, Any]) -> OpsApprovalRequest:
    row = OpsApprovalRequest(
        id="00000000-0000-4000-8000-000000000002", operation_type=old.OPERATION_ID,
        scope_sha256=compute_scope_sha256(old._ops_scope(plan)), artifact_sha256=plan["plan_sha256"],
        expected_version=plan["expected_count"], nonce_hash=nonce_hash_from_secret(SECRET),
        expires_at=NOW + datetime.timedelta(minutes=10), state="APPROVED", approved_by_user_id=ADMIN,
        approved_principal_version=principal_version(db, ADMIN), approved_at=NOW, operator_identity_hash="0" * 64, created_at=NOW)
    db.add(row)
    db.commit()
    return row


class Desk:
    """옛 코드나 새 코드 하나를 돌리는 자리. 나간 SQL 과 커밋 자리를 차례대로 적는다."""

    def __init__(self, db: Session, code: Any, plan: dict[str, Any], patch: pytest.MonkeyPatch, log: list[str]) -> None:
        self.db, self.code, self.plan, self.patch, self.log = db, code, plan, patch, log

    def replace(self, name: str, value: Any) -> None:
        """그 이름을 쓰는 모듈마다 바꿔 끼운다."""
        having = [module for module in self.code.modules if hasattr(module, name_in(module, name))]
        assert having
        for module in having:
            self.patch.setattr(module, name_in(module, name), value)

    def run(self, plan: dict[str, Any] | None = None, **asked: Any) -> Any:
        """한 번 돌리고, 되면 커밋하고 막히면 되돌린다. 커밋하기 전에 바뀌었다고 적힌 표 이름도 함께 돌려준다."""
        try:
            result = self.code.apply_delete_retention(
                self.db, **{"approved_plan": plan or self.plan, "raw_secret": SECRET, "now": NOW, **asked})
        except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
            self.log.append("오류")
            self.db.rollback()
            return type(error), str(error)
        self.log.append("돌아옴")
        changed = sorted(self.db.info.get(SESSION_DIRTY_TABLES_KEY) or ())
        self.db.commit()
        return asdict(result), changed


Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]]]]


def _rows(conn: Connection) -> dict[str, list[str]]:
    """모든 표에 남은 줄."""
    found = {table.name: sorted(str(tuple(row)) for row in conn.execute(select(table))) for table in Base.metadata.sorted_tables}
    return {name: rows for name, rows in found.items() if rows}


@pytest.fixture
def seeded(pg_engine: Engine) -> Iterator[Connection]:
    """자료를 심은 연결. 시험이 끝나면 모두 되돌린다."""
    assert (pg_engine.url.database or "").startswith("foms_test_")
    with pg_engine.connect() as conn:
        outer = conn.begin()
        with Session(conn, join_transaction_mode="create_savepoint") as db:
            _seed(db)
        yield conn
        outer.rollback()


@pytest.fixture
def both(seeded: Connection) -> Both:
    """이야기를 옛 코드와 새 코드로 돌려 답 · 남은 줄 · SQL 차례 · 커밋 자리가 같은지 본다."""
    with Session(seeded, join_transaction_mode="create_savepoint") as db:
        plan = json.loads(json.dumps(old.build_delete_plan(db, now=NOW), default=str))
        _approval(db, plan)

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]]]:
        seen = []
        for code in (OLD, NEW):
            log: list[str] = []
            start = seeded.begin_nested()

            def note(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any, log: list[str] = log) -> None:
                log.append(re.sub(r"sa_savepoint_\d+", "<자리>", f"{statement} {values}"))

            event.listen(seeded, "before_cursor_execute", note)
            try:
                with pytest.MonkeyPatch.context() as patch, Session(seeded, join_transaction_mode="create_savepoint") as db:
                    event.listen(db, "after_commit", lambda _db, log=log: log.append("커밋"))
                    event.listen(db, "after_rollback", lambda _db, log=log: log.append("되돌리기"))
                    answer = story(Desk(db, code, plan, patch, log))
            finally:
                event.remove(seeded, "before_cursor_execute", note)
            seen.append((answer, _rows(seeded), log))
            start.rollback()
        for was, now in zip(*seen, strict=True):
            assert now == was
        return seen[1][0], seen[1][1]

    return run


def _numbers(rows: dict[str, list[str]], table: str, *among: int) -> list[int]:
    """그 표의 남은 줄에 나오는 주문 번호."""
    return [number for number in among if any(str(number) in row for row in rows.get(table, []))]


ALL = (*DUE, TOO_YOUNG, ON_THE_LINE, RESTORED, ODD_DATE, LIVE)
UNTOUCHED = [TOO_YOUNG, ON_THE_LINE, RESTORED, ODD_DATE, LIVE]


@pytest.mark.parametrize("batch_size", [500, 2, 1, 0])
def test_deletes_only_what_is_due(both: Both, batch_size: int) -> None:
    (result, changed), rows = both(lambda desk: desk.run(apply=True, batch_size=batch_size))
    assert (result["target_count"], result["deleted"], result["applied"], result["consumed"]) == (3, 3, True, True)
    assert result["storage_targets"]["keys"] == [f"drafts/{AGED}.jpg", f"uploads/{AGED}/가.jpg", f"uploads/{AGED}/나.jpg"]
    assert "orders" in changed
    assert _numbers(rows, "orders", *ALL) == UNTOUCHED
    for table, left in (("order_attachments", 2), ("order_mutation_read_resources", 1), ("notifications", 1), ("upload_drafts", 1)):
        assert _numbers(rows, table, *ALL) == [LIVE] and len(rows[table]) == left
    assert len(rows["order_events"]) == 2 and "CONSUMED" in rows["ops_approval_requests"][0]


def test_only_looking_changes_nothing(both: Both) -> None:
    (result, changed), rows = both(lambda desk: desk.run())
    assert (result["target_count"], result["deleted"], result["applied"], result["consumed"]) == (3, 0, False, False)
    assert result["result_sha256"] is None and result["storage_targets"] is None and changed == []
    assert _numbers(rows, "orders", *ALL) == list(ALL) and "APPROVED" in rows["ops_approval_requests"][0]


def test_approval_works_once(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first = desk.run(apply=True)
        empty = desk.code.build_delete_plan(desk.db, now=NOW)
        return first, desk.run(apply=True), desk.run(empty), desk.run(empty, apply=True)

    (_first, again, nothing, refused), _ = both(story)
    assert again[0] is old.DeleteRetentionDriftError and nothing[0]["target_count"] == 0
    assert refused[1].startswith("approval is not in APPROVED state")


@pytest.mark.parametrize("change", [
    f"UPDATE orders SET deleted_at = NULL WHERE id = {AGED}",
    f"UPDATE orders SET deleted_at = '2025-12-31 00:00:00' WHERE id = {AGED}",
    f"UPDATE orders SET address = '부산' WHERE id = {AGED_BARE}",
    f"DELETE FROM orders WHERE id = {AGED_BARE}",
    f"UPDATE order_attachments SET file_size = 2 WHERE order_id = {AGED}",
    f"DELETE FROM notifications WHERE order_id = {AGED}",
])
def test_changed_after_approval(both: Both, change: str) -> None:
    def story(desk: Desk) -> Any:
        desk.db.execute(text(change))
        desk.db.commit()
        return desk.run(apply=True), desk.run()

    (applied, looked), rows = both(story)
    assert applied == looked and applied[0] is old.DeleteRetentionDriftError
    assert AGED in _numbers(rows, "orders", *ALL) and "APPROVED" in rows["ops_approval_requests"][0]


def test_plan_that_was_tampered_with(both: Both) -> None:
    def story(desk: Desk) -> Any:
        plan = desk.plan
        shuffled = {**plan, "exact_order_ids": DUE[::-1]}
        return [desk.run({**plan, "count_sha256": "x"}), desk.run({**plan, "exact_order_ids": [*DUE, AGED]}),
                desk.run({**plan, "exact_order_ids": [*DUE, LIVE]}), desk.run({**plan, "plan_sha256": "x"}),
                desk.run({**plan, "retention_days": "365"}), desk.run({**plan, "retention_days": 300}),
                desk.run({**plan, "phase": "x"}), desk.run({**plan, "packet_id": "x"}), desk.run(shuffled),
                *(desk.run({key: value for key, value in plan.items() if key not in gone}) for gone in (
                    ("retention_days", "exact_order_ids"), ("exact_order_ids", "packet_id"), ("packet_id", "phase"), ("count_sha256",)))]

    answers, _ = both(story)
    drifted = [answers[i][1].split(" ")[0] for i in (0, 1, 2, 3, 5, 6, 7)]
    assert drifted == ["expected", "exact", "exact", "plan", "plan", "plan", "plan"]
    assert answers[4][0]["target_count"] == answers[8][0]["target_count"] == 3
    assert [answer[1] for answer in answers[9:]] == ["'retention_days'", "'exact_order_ids'", "'packet_id'", "'count_sha256'"]


@pytest.mark.parametrize("change", [
    "UPDATE ops_approval_requests SET state = 'PENDING'",
    "UPDATE ops_approval_requests SET expires_at = '2026-01-01'",
    "UPDATE ops_approval_requests SET scope_sha256 = repeat('0', 64)",
    f"UPDATE users SET role = 'STAFF' WHERE id = {ADMIN}",
])
def test_approval_that_does_not_fit(both: Both, change: str) -> None:
    def story(desk: Desk) -> Any:
        desk.db.execute(text(change))
        desk.db.commit()
        return desk.run(apply=True), desk.run(apply=True, raw_secret=b"t" * 32)

    answers, rows = both(story)
    assert [kind.__name__ for kind, _ in answers] == ["ApprovalConsumeError"] * 2
    assert _numbers(rows, "orders", *ALL) == list(ALL) and len(rows["order_mutation_read_resources"]) == 2


def test_restored_at_the_last_moment(both: Both) -> None:
    """확인이 끝난 뒤에 누가 주문을 되살리면 하나도 지우지 않는다."""
    def story(desk: Desk) -> Any:
        def restore(db: Session, _ids: list[int]) -> dict[str, list[str]]:
            db.execute(text(f"UPDATE orders SET deleted_at = NULL WHERE id = {AGED_BARE}"))
            return {}

        desk.replace("storage_targets_for_orders", restore)
        return desk.run(apply=True, batch_size=2)

    (kind, said), rows = both(story)
    assert kind is old.DeleteRetentionError and "expected to hard-delete 3 soft-deleted orders, deleted 2" in said
    assert _numbers(rows, "orders", *ALL) == list(ALL) and len(rows["order_mutation_read_resources"]) == 2


def test_row_that_only_loses_its_link(both: Both) -> None:
    """지금은 비울 칸이 있는 표가 없어서 알림 표를 그런 표인 것처럼 넣어 본다."""
    children = [("order_mutation_read_resources", "order_id")]

    def story(desk: Desk) -> Any:
        desk.replace("_classify_referrers", lambda: ([("notifications", "order_id")], children, []))
        answer = desk.run(apply=True, batch_size=2)
        return answer, desk.db.scalar(select(func.count()).where(Notification.order_id.is_(None)))

    ((result, _changed), unlinked), rows = both(story)
    assert result["deleted"] == 3 and unlinked == 1 and len(rows["notifications"]) == 2


def test_table_nobody_decided_about(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.replace("_DELETE_CHILD_REFERRERS", frozenset())
        with pytest.raises(old.DeleteRetentionFKError) as plan_error:
            desk.code.build_delete_plan(desk.db, now=NOW)
        return desk.run(apply=True), str(plan_error.value)

    (refused, planned), _ = both(story)
    assert refused == (old.DeleteRetentionFKError, planned) and "order_mutation_read_resources" in planned


def test_pick_and_plan(both: Both) -> None:
    def story(desk: Desk) -> Any:
        pick, build = desk.code.select_retention_targets, desk.code.build_delete_plan
        with pytest.raises(old.DeleteRetentionError) as below_zero:
            pick(desk.db, retention_days=-1, now=NOW)
        plan = build(desk.db, now=NOW)
        return [pick(desk.db, now=NOW), pick(desk.db, now=NOW, retention_days=0), pick(desk.db, now=NOW, retention_days=2000),
                plan, desk.code._ops_scope(plan), build(desk.db, now=NOW, order_ids=[LIVE, AGED, str(AGED), 1]),
                build(desk.db, now=NOW, order_ids=[]), build(desk.db, now=NOW, retention_days=100, phase="p", packet_id="k"),
                str(below_zero.value)]

    (due, any_age, none, plan, _scope, few, empty, *_), _ = both(story)
    assert due == DUE and any_age == [*DUE, TOO_YOUNG, ON_THE_LINE] and none == []
    assert plan["exact_order_ids"] == DUE and few["exact_order_ids"] == [AGED] and empty["dependency_totals"] == {}
    assert plan["dependency_totals"]["order_attachments.order_id"] == 2
    assert [len(order["attachments"]) for order in plan["orders"]] == [2, 0, 0]


def test_reads_the_clock_when_not_told(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.replace("now_utc_naive", lambda: NOW)
        return desk.code.select_retention_targets(desk.db), desk.code.build_delete_plan(desk.db), desk.run(apply=True, now=None)

    (due, plan, (result, _changed)), _ = both(story)
    assert due == DUE and plan["generated_at"] == "2026-01-02 03:04:05" and result["deleted"] == 3


def test_errors_and_lock_name_are_the_old_ones() -> None:
    """옛 도구가 잡는 예외와 옛 서버가 거는 잠금을 새 코드도 그대로 쓴다."""
    for module, name in ((new_plan, "DeleteRetentionError"), (new_plan, "DeleteRetentionFKError"),
                         (new_apply, "DeleteRetentionError"), (new_apply, "DeleteRetentionDriftError")):
        assert getattr(module, name) is getattr(old, name)
    assert new_plan.ADVISORY_LOCK_KEY == old._ADVISORY_LOCK_KEY
