"""세운 계획대로 아주 지운다."""

from __future__ import annotations

import datetime
from typing import Any, Iterable, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from foms.areas.order_upkeep.queries.retention_plan import _dependency_totals
from foms.areas.order_upkeep.service.retention_plan import (
    DEFAULT_BATCH_SIZE,
    DEFAULT_PHASE,
    DEFAULT_RETENTION_DAYS,
    DeleteRetentionDriftError,
    DeleteRetentionError,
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
    """정확히 승인 대상 id 중 **여전히 soft-delete+retention 경과** 인 것만으로 plan core 조립.

    승인된 id 라도 복구되었거나(``deleted_at`` clear) 아직 미경과이면 탈락시킨다 — 이 탈락이
    곧 count/set drift 로 이어져 실행이 중단된다(soft-delete only·retention only 강제).
    """
    cutoff = now - datetime.timedelta(days=retention_days)
    kept: list[int] = []
    orders_snap: list[dict[str, Any]] = []
    for oid in sorted({int(x) for x in order_ids}):
        snap = _order_snapshot(session, oid)
        if snap is None:
            continue  # 이미 물리 삭제됨/미존재 → 탈락
        parsed = _parse_deleted_at(snap["order"].get("deleted_at"))
        if parsed is None or parsed >= cutoff:
            continue  # 복구됨 or 미경과 → 탈락(soft-delete only·retention only)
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
    """삭제 계획 artifact 를 조립(``plan_sha256``·``count_sha256`` 포함).

    ``order_ids`` 가 주어지면 그 id 로 한정(실행 시 live 재계산 경로), 없으면
    :func:`select_retention_targets` 로 대상을 선정한다(계획 단계).

    Returns:
        plan dict — ``plan_sha256`` 은 core 전체를, ``count_sha256`` 은 id 집합·수를 커밋한다.
        ``generated_at`` 은 core 밖(비결정 필드)이라 해시에 포함되지 않는다.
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
    """plan → OPS-APPROVAL scope object(exact fields). artifact_sha256=plan_sha256."""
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


# --------------------------------------------------------------------------- #
# hard delete + apply(OPS-APPROVAL 게이트)
# --------------------------------------------------------------------------- #
def _chunks(items: list[int], size: int) -> Iterable[list[int]]:
    for i in range(0, len(items), size):
        yield items[i:i + size]


def _hard_delete(session: Session, order_ids: list[int], *, batch_size: int, plan_sha256: str) -> bytes:
    """정확히 ``order_ids`` 를 FK-safe 하게 배치 삭제(consume tx 안).

    non-CASCADE 참조자를 먼저 정리한 뒤 주문을 삭제한다: nullable 참조는 NULL 로 링크만 끊고,
    allowlist 의 NOT NULL ephemeral child 는 삭제하며, 나머지 FK 는 DB CASCADE/SET NULL 이
    맡는다. DELETE 술어는 ``deleted_at IS NOT NULL`` 을 재확인해 실행 직전 복구된 주문은 지우지
    않는다 — 그 경우 삭제수<대상수 → 예외 → 전체 rollback(토큰 미소비).

    식별자(table/column)는 SQLAlchemy 메타데이터에서만 오므로 f-string 보간에 주입 표면이
    없다(값은 바인드 파라미터).

    :returns: consume 결과 bytes(대상수·plan_sha256 커밋).
    :raises DeleteRetentionError: 실제 삭제 수가 대상 수와 다름(동시 변경 감지).
    """
    nullable, delete_children, _ = _classify_referrers()
    # HB-S1: raw DML 은 ORM 세션 훅이 못 본다. 지워지는 테이블을 커밋 시점 카운터
    # 증가 대상으로 직접 등재한다(등재만 — 커밋이 실패하면 카운터도 안 오른다).
    mark_tables_dirty(
        session,
        "orders",
        *(table for table, _column in delete_children),
        *(table for table, _column in nullable),
    )
    deleted = 0
    for chunk in _chunks(order_ids, max(1, batch_size)):
        for table, column in delete_children:
            session.execute(
                text(f"DELETE FROM {table} WHERE {column} = ANY(:ids)"), {"ids": chunk}
            )
        for table, column in nullable:
            session.execute(
                text(f"UPDATE {table} SET {column} = NULL WHERE {column} = ANY(:ids)"),
                {"ids": chunk},
            )
        n = session.execute(
            text("DELETE FROM orders WHERE id = ANY(:ids) AND deleted_at IS NOT NULL"),
            {"ids": chunk},
        ).rowcount or 0
        deleted += n
    if deleted != len(order_ids):
        raise DeleteRetentionError(
            f"expected to hard-delete {len(order_ids)} soft-deleted orders, "
            f"deleted {deleted} (concurrent restore/delete) — aborting, nothing committed."
        )
    return f"{OPERATION_ID}:{deleted}:{plan_sha256}".encode("utf-8")


def apply_delete_retention(
    session: Session,
    *,
    approved_plan: dict[str, Any],
    raw_secret: bytes,
    apply: bool = False,
    batch_size: int = DEFAULT_BATCH_SIZE,
    now: Optional[datetime.datetime] = None,
) -> DeleteRetentionResult:
    """승인된 plan 을 live 상태로 재검증하고, ``apply`` 면 OPS-APPROVAL 소비 후 hard delete.

    호출자가 ``session`` 의 tx 를 소유한다: ``apply`` 성공 시 commit(consume+delete 원자),
    dry-run 이거나 검증 실패 시 rollback(삭제 0·토큰 미소비).

    Args:
        approved_plan: 승인 artifact 로 쓰인 plan(:func:`build_delete_plan` 산출).
        raw_secret: OPS-APPROVAL one-time secret raw bytes(control-root 토큰에서 디코드).
        apply: True 면 실제 소비·삭제, False(기본)면 dry-run(소비 0·삭제 0).
        batch_size: 한 배치 삭제 id 수(같은 tx 안 청크, ≥1).
        now: 테스트용 시각 주입.

    Returns:
        DeleteRetentionResult.

    Raises:
        DeleteRetentionDriftError: live plan 이 승인 plan 과 불일치(count/set/snapshot drift).
        DeleteRetentionFKError: 미처리 non-cascade 참조자.
        ApprovalConsumeError: 승인 검증 실패(만료/비ADMIN/version변경/재소비/scope 불일치).
    """
    _assert_fk_coverage()
    now = now or now_utc_naive()
    retention_days = int(approved_plan["retention_days"])
    approved_ids = list(approved_plan["exact_order_ids"])

    live = build_delete_plan(
        session,
        retention_days=retention_days,
        now=now,
        packet_id=approved_plan["packet_id"],
        phase=approved_plan["phase"],
        order_ids=approved_ids,
    )

    # 검증: count hash → set → plan 전체 해시. 하나라도 어긋나면 삭제 0.
    if live["count_sha256"] != approved_plan["count_sha256"]:
        raise DeleteRetentionDriftError(
            "expected count hash mismatch (target set/count drifted since approval)."
        )
    if live["exact_order_ids"] != sorted(int(x) for x in approved_ids):
        raise DeleteRetentionDriftError("exact order-ID set drifted since approval.")
    if live["plan_sha256"] != approved_plan["plan_sha256"]:
        raise DeleteRetentionDriftError(
            "plan artifact hash mismatch (order snapshot/attachment/dependency drift)."
        )

    order_ids = list(live["exact_order_ids"])
    result = DeleteRetentionResult(
        target_count=len(order_ids), deleted=0, applied=False, consumed=False,
        plan_sha256=live["plan_sha256"], count_sha256=live["count_sha256"],
    )
    if not apply:
        return result  # dry-run: 승인 미소비·삭제 0.

    # 동시 apply 직렬화(tx 종료 시 자동 해제).
    session.execute(text("SELECT pg_advisory_xact_lock(hashtext(:k))"), {"k": _ADVISORY_LOCK_KEY})

    scope = _ops_scope(live)
    # 행이 사라지기 전에 파일 키를 모은다(지우는 것은 커밋 뒤 호출자 몫 — SPEC purge-storage-files).
    storage_targets = storage_targets_for_orders(session, order_ids)

    def _target_mutation(sess: Session) -> bytes:
        return _hard_delete(sess, order_ids, batch_size=batch_size, plan_sha256=live["plan_sha256"])

    result_sha = consume_same_db(
        session,
        operation_id=OPERATION_ID,
        scope_obj=scope,
        artifact_sha256=live["plan_sha256"],
        expected_version=live["expected_count"],
        expected_generation=None,
        raw_secret=raw_secret,
        target_mutation=_target_mutation,
        now=now,
    )
    return DeleteRetentionResult(
        target_count=len(order_ids), deleted=len(order_ids), applied=True, consumed=True,
        plan_sha256=live["plan_sha256"], count_sha256=live["count_sha256"],
        result_sha256=result_sha,
        storage_targets=storage_targets,
    )
