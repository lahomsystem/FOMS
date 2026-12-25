"""세운 계획대로 아주 지운다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy.orm import Session

from foms.areas.order_upkeep.queries.retention_plan import (
    _dependency_totals,
    delete_children,
    delete_trashed_orders,
    unlink_orders,
    wait_for_lock,
)
from foms.areas.order_upkeep.service.retention_plan import (
    DEFAULT_BATCH_SIZE,
    DEFAULT_PHASE,
    DEFAULT_RETENTION_DAYS,
    DeleteRetentionResult,
    OPERATION_ID,
    PACKET_ID,
    _ADVISORY_LOCK_KEY,
    _DELETED_AT_FORMAT,
    _assert_fk_coverage,
    _canonical_bytes,
    _classify_referrers,
    _order_snapshot,
    _parse_deleted_at,
    _sha256_hex,
    select_retention_targets,
)
from foms.services.common.table_version_counter import mark_tables_dirty
from foms.services.datetime_kst import now_utc_naive
from foms.services.order_storage_cleanup import storage_targets_for_orders

# 옛 도구와 새 코드가 같은 예외를 잡아야 해서 옛 모듈의 것을 그대로 쓴다(두 벌로 만들지 않는다).
from foms.services.orders.delete_retention import DeleteRetentionDriftError, DeleteRetentionError
from foms.services.security.ops_approval import consume_same_db


def _build_plan_core(
    session: Session,
    order_ids: Iterable[int],
    *,
    retention_days: int,
    now: datetime.datetime,
    packet_id: str,
    phase: str,
) -> dict[str, Any]:
    """받은 번호 가운데 지금도 휴지통에 있고 기간이 지난 주문만으로 계획의 알맹이를 만든다.

    승인받은 주문이라도 되살렸거나 기간이 안 됐으면 뺀다. 그러면 승인받은 계획과 달라져 지우는 일이 멈춘다.
    """
    cutoff = now - datetime.timedelta(days=retention_days)
    kept: list[int] = []
    orders_snap: list[dict[str, Any]] = []
    for oid in sorted({int(x) for x in order_ids}):
        snap = _order_snapshot(session, oid)
        if snap is None:
            continue  # 이미 지워졌다
        parsed = _parse_deleted_at(snap["order"].get("deleted_at"))
        if parsed is None or parsed >= cutoff:
            continue  # 되살렸거나 기간이 안 됐다
        kept.append(oid)
        orders_snap.append({"order_id": oid, **snap})

    core = {
        "schema_version": 1,
        "operation_id": OPERATION_ID,
        "packet_id": packet_id,
        "phase": phase,
        "retention_days": retention_days,
        "exact_order_ids": kept,
        "expected_count": len(kept),
        "dependency_totals": _dependency_totals(session, kept),
        "orders": orders_snap,
    }
    return core


def build_delete_plan(
    session: Session,
    *,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    now: Optional[datetime.datetime] = None,
    packet_id: str = PACKET_ID,
    phase: str = DEFAULT_PHASE,
    order_ids: Optional[Iterable[int]] = None,
) -> dict[str, Any]:
    """지울 계획을 만든다.

    ``order_ids`` 를 받으면 그 주문만 보고, 안 받으면 기간이 지난 주문을 모두 고른다.

    Returns:
        계획. ``plan_sha256`` 은 계획 전체의 해시, ``count_sha256`` 은 주문 번호와 수의 해시다.
        만든 때(``generated_at``)는 부를 때마다 달라서 해시에 넣지 않는다.
    """
    _assert_fk_coverage()
    now = now or now_utc_naive()
    if order_ids is None:
        order_ids = select_retention_targets(session, retention_days=retention_days, now=now)
    core = _build_plan_core(
        session, order_ids, retention_days=retention_days, now=now,
        packet_id=packet_id, phase=phase,
    )
    count_sha256 = _sha256_hex(_canonical_bytes(
        {"exact_order_ids": core["exact_order_ids"], "expected_count": core["expected_count"]}
    ))
    plan_sha256 = _sha256_hex(_canonical_bytes(core))
    return {
        **core,
        "count_sha256": count_sha256,
        "plan_sha256": plan_sha256,
        "generated_at": now.strftime(_DELETED_AT_FORMAT),
    }


def _ops_scope(plan: dict[str, Any]) -> dict[str, Any]:
    """승인과 견줄 '무엇을 지우는지'. 승인할 때 만든 것과 칸까지 같아야 한다."""
    return {
        "schema_version": 1,
        "operation_id": OPERATION_ID,
        "packet_id": plan["packet_id"],
        "target_ids_or_family": list(plan["exact_order_ids"]),
        "phase": plan["phase"],
        "artifact_sha256": plan["plan_sha256"],
        "expected_version": plan["expected_count"],
        "expected_generation": None,
    }


def _chunks(items: list[int], size: int) -> Iterable[list[int]]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _hard_delete(session: Session, order_ids: list[int], *, batch_size: int, plan_sha256: str) -> bytes:
    """주문을 나눠서 아주 지운다. 커밋은 부르는 쪽이 한다.

    딸린 줄을 먼저 지우거나 연결을 끊고 나서 주문을 지운다. 나머지 딸린 줄은 DB 가 정리한다.
    그 사이에 되살린 주문은 지우지 않으며, 그러면 수가 모자라 예외가 나고 모두 되돌아간다.

    Returns:
        지운 수와 계획의 해시를 적은 글자. 승인 기록에 남는다.

    Raises:
        DeleteRetentionError: 지운 수가 지우려던 수와 다르다.
    """
    nullable, children, _ = _classify_referrers()
    # SQL 로 바로 지우면 표가 바뀐 것을 화면이 모른다. 커밋할 때 알리도록 표 이름을 적어 둔다.
    mark_tables_dirty(
        session,
        "orders",
        *(table for table, _column in children),
        *(table for table, _column in nullable),
    )
    deleted = 0
    for chunk in _chunks(order_ids, max(1, batch_size)):
        for table, column in children:
            delete_children(session, table, column, chunk)
        for table, column in nullable:
            unlink_orders(session, table, column, chunk)
        deleted += delete_trashed_orders(session, chunk)
    if deleted != len(order_ids):
        raise DeleteRetentionError(
            f"expected to hard-delete {len(order_ids)} soft-deleted orders, "
            f"deleted {deleted} (concurrent restore/delete) — aborting, nothing committed."
        )
    return f"{OPERATION_ID}:{deleted}:{plan_sha256}".encode("utf-8")


def _assert_same_as_approved(live: dict[str, Any], approved_plan: dict[str, Any]) -> None:
    """지금 다시 세운 계획이 승인받은 계획과 다르면 멈춘다. 수, 주문 번호, 계획 전체를 차례로 본다."""
    if live["count_sha256"] != approved_plan["count_sha256"]:
        raise DeleteRetentionDriftError(
            "expected count hash mismatch (target set/count drifted since approval)."
        )
    if live["exact_order_ids"] != sorted(int(x) for x in approved_plan["exact_order_ids"]):
        raise DeleteRetentionDriftError("exact order-ID set drifted since approval.")
    if live["plan_sha256"] != approved_plan["plan_sha256"]:
        raise DeleteRetentionDriftError(
            "plan artifact hash mismatch (order snapshot/attachment/dependency drift)."
        )


def _delete_with_approval(
    session: Session, plan: dict[str, Any], *, raw_secret: bytes, batch_size: int, now: datetime.datetime,
) -> DeleteRetentionResult:
    """승인을 쓰고 계획에 적힌 주문을 지운다. 둘은 한 번에 커밋되거나 함께 되돌아간다."""
    order_ids = list(plan["exact_order_ids"])
    wait_for_lock(session, _ADVISORY_LOCK_KEY)
    scope = _ops_scope(plan)
    # 줄이 사라지면 파일 자리를 알 수 없어 먼저 모은다. 파일은 부르는 쪽이 커밋한 뒤에 지운다.
    storage_targets = storage_targets_for_orders(session, order_ids)

    def _target_mutation(sess: Session) -> bytes:
        return _hard_delete(sess, order_ids, batch_size=batch_size, plan_sha256=plan["plan_sha256"])

    result_sha = consume_same_db(
        session,
        operation_id=OPERATION_ID,
        scope_obj=scope,
        artifact_sha256=plan["plan_sha256"],
        expected_version=plan["expected_count"],
        expected_generation=None,
        raw_secret=raw_secret,
        target_mutation=_target_mutation,
        now=now,
    )
    return DeleteRetentionResult(
        target_count=len(order_ids), deleted=len(order_ids), applied=True, consumed=True,
        plan_sha256=plan["plan_sha256"], count_sha256=plan["count_sha256"],
        result_sha256=result_sha,
        storage_targets=storage_targets,
    )


def apply_delete_retention(
    session: Session,
    *,
    approved_plan: dict[str, Any],
    raw_secret: bytes,
    apply: bool = False,
    batch_size: int = DEFAULT_BATCH_SIZE,
    now: Optional[datetime.datetime] = None,
) -> DeleteRetentionResult:
    """승인받은 계획이 지금도 맞는지 보고, ``apply`` 면 승인을 쓰고 아주 지운다.

    커밋과 되돌리기는 부르는 쪽이 한다. 예외가 나면 되돌려야 하고, 그러면 승인도 안 쓴 것으로 남는다.

    Args:
        approved_plan: 승인받은 계획(:func:`build_delete_plan` 이 만든 것).
        raw_secret: 한 번만 쓸 수 있는 승인 열쇠.
        apply: 거짓이면 확인만 하고 아무것도 바꾸지 않는다.
        batch_size: 한 번에 지울 주문 수.

    Raises:
        DeleteRetentionDriftError: 승인받은 뒤에 주문이나 딸린 것이 바뀌었다.
        DeleteRetentionFKError: 어떻게 할지 정해 두지 않은 딸린 줄이 있다.
        ApprovalConsumeError: 승인이 없거나, 지났거나, 이미 썼거나, 다른 일의 것이다.
    """
    _assert_fk_coverage()
    now = now or now_utc_naive()
    live = build_delete_plan(
        session,
        retention_days=int(approved_plan["retention_days"]),
        order_ids=list(approved_plan["exact_order_ids"]),
        now=now,
        packet_id=approved_plan["packet_id"],
        phase=approved_plan["phase"],
    )
    _assert_same_as_approved(live, approved_plan)
    if apply:
        return _delete_with_approval(session, live, raw_secret=raw_secret, batch_size=batch_size, now=now)
    return DeleteRetentionResult(
        target_count=len(live["exact_order_ids"]), deleted=0, applied=False, consumed=False,
        plan_sha256=live["plan_sha256"], count_sha256=live["count_sha256"],
    )
