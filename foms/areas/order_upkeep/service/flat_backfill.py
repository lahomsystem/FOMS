"""목록용 칸을 주문 문서에 맞춰 다시 채운다."""

from __future__ import annotations

import datetime
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Sequence, Tuple

from sqlalchemy.orm import Session

from foms.areas.order_rules.service.sync_columns import sync_erp_flat_columns, sync_identity_phone_column
from foms.areas.order_upkeep.service.flat_audit import CLEAN, PACKET_ID, PHASE, classify_order, source_sha
from foms.services.datetime_kst import now_utc_naive

# 옛 도구와 새 코드가 같은 예외를 잡아야 해서 옛 모듈의 것을 그대로 쓴다(두 벌로 만들지 않는다).
from foms.services.orders.erp_flat_backfill import ApplyAuthorizationError
from foms.services.security.backfill import runs
from models import Order

DEFAULT_BATCH_SIZE = 500


def resolve_apply_mode(
    *, apply: bool, dry_run: bool, approval_token_file: Optional[str]
) -> bool:
    """정말 고칠지 확인만 할지 정한다. 승인 파일 없이 고치라고 하면 막는다.

    Args:
        apply: ``--apply`` 를 적었는지.
        dry_run: ``--dry-run`` 을 적었는지.
        approval_token_file: ``--approval-token-file`` 에 적은 자리. 없으면 None.

    Returns:
        정말 고치면 ``True``, 확인만 하면 ``False``. 아무것도 적지 않으면 확인만 한다.

    Raises:
        ApplyAuthorizationError: 둘을 함께 적었거나, 승인 파일 없이 고치라고 했다.
    """
    if apply and dry_run:
        raise ApplyAuthorizationError("--apply and --dry-run are mutually exclusive.")
    if not apply:
        return False
    if not approval_token_file:
        raise ApplyAuthorizationError(
            "--apply requires --approval-token-file (bare --apply is refused; operation-bound "
            "approval is mandatory)."
        )
    return True


@dataclass
class BackfillReport:
    """다시 채운 결과."""

    run_id: str = ""
    state: str = ""
    total_rows: int = 0
    completed_rows: int = 0
    resynced_orders: int = 0
    batches: int = 0
    stopped_drift: bool = False


def _chunks(items: Sequence[Any], size: int) -> List[Sequence[Any]]:
    return [items[i : i + size] for i in range(0, len(items), size)]


def _batch_fingerprint(pairs: Sequence[Tuple[int, str]]) -> str:
    """``(주문 번호, 문서 해시)`` 목록의 해시. 그사이 주문이 바뀌었는지 견줄 때 쓴다."""
    payload = json.dumps(sorted(pairs), ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _live_source_sha(session: Session, order_id: int) -> str:
    """지금 DB 에 있는 주문 문서의 해시."""
    sd = session.query(Order.structured_data).filter(Order.id == order_id).scalar()
    return source_sha(sd)


def _resync_batch(session: Session, order_ids: Sequence[int], report: BackfillReport) -> None:
    """이번 묶음에 든 주문의 목록용 칸을 주문 문서에 맞춘다."""
    for order_id in order_ids:
        order = session.get(Order, order_id)
        if order is None or order.structured_data is None:
            continue
        if not isinstance(order.structured_data, dict):
            continue
        sync_erp_flat_columns(order, order.structured_data)
        # 전화 칸도 주문을 저장할 때와 같은 규칙으로 맞춘다.
        sync_identity_phone_column(order, order.structured_data)
        report.resynced_orders += 1


def run_backfill(
    session: Session,
    *,
    db_instance_id: str,
    owner_identity: str,
    safe_targets: Sequence[Tuple[int, str]],
    manifest_sha256: str,
    mapping_sha256: str,
    batch_size: int = DEFAULT_BATCH_SIZE,
    now: Optional[datetime.datetime] = None,
    activate_approval: Optional[Callable[[Session, Any], None]] = None,
) -> BackfillReport:
    """찾아 둔 주문의 목록용 칸을 묶음마다 다시 채우고 커밋한다. 끊기면 다음에 이어서 한다.

    Args:
        owner_identity: 누가 돌리는지. 해시만 남긴다.
        safe_targets: 다시 채울 주문의 ``(주문 번호, 찾을 때의 문서 해시)`` 목록.
        activate_approval: 처음 돌릴 때 승인을 쓰는 함수. 승인이 없으면 시작하지 못한다.
    """
    now = now or now_utc_naive()
    targets = sorted(safe_targets, key=lambda t: t[0])
    run = runs.ensure_run(
        session,
        packet_id=PACKET_ID,
        phase=PHASE,
        db_instance_id=db_instance_id,
        manifest_sha256=manifest_sha256,
        mapping_sha256=mapping_sha256,
        total_rows=len(targets),
        now=now,
    )
    report = BackfillReport(run_id=run.run_id, total_rows=len(targets))
    # 승인은 처음 한 번만 쓴다. 이어서 할 때는 이미 쓴 승인으로 간다.
    if (run.current_approval_seq or 0) < 1 and activate_approval is not None:
        activate_approval(session, run)
        session.commit()
    turn = _take_turn(session, report.run_id, owner_identity, now)
    if not _write_batches(session, turn, targets, run.completed_rows or 0, batch_size, report):
        return report
    completed = runs.complete_run(session, report.run_id, raw_token=turn.raw_token, now=now)
    session.commit()
    report.state = completed.state
    report.completed_rows = completed.completed_rows or 0
    return report


@dataclass(frozen=True)
class _Turn:
    """한 번에 한 사람만 돌리도록 잡아 둔 차례."""

    run_id: str
    raw_token: bytes
    now: datetime.datetime


def _take_turn(session: Session, run_id: str, owner_identity: str, now: datetime.datetime) -> _Turn:
    """다른 사람이 돌리고 있지 않으면 차례를 잡고 커밋한다."""
    raw_token, _ = runs.new_lease_token()
    runs.acquire_lease(
        session, run_id, owner_identity_hash=runs.owner_hash(owner_identity), raw_token=raw_token, now=now
    )
    session.commit()
    return _Turn(run_id, raw_token, now)


def _write_batches(
    session: Session,
    turn: _Turn,
    targets: Sequence[Tuple[int, str]],
    already: int,
    batch_size: int,
    report: BackfillReport,
) -> bool:
    """이미 끝난 ``already`` 건 다음부터 묶음마다 채운다. 주문이 그사이 바뀌어 멈추면 ``False``."""
    base_seq = already // batch_size
    for seq, batch in enumerate(_chunks(targets[already:], batch_size), start=base_seq + 1):
        outcome = _write_one_batch(session, turn, seq, batch, report)
        session.commit()
        report.batches += 1
        if outcome.stopped_drift:
            report.stopped_drift = True
            report.state = "STOPPED_DRIFT"
            report.completed_rows = outcome.completed_rows
            return False
    return True


def _write_one_batch(
    session: Session, turn: _Turn, seq: int, batch: Sequence[Tuple[int, str]], report: BackfillReport
) -> runs.BatchOutcome:
    """묶음 하나를 채우고 어디까지 했는지 적는다. 찾을 때와 문서가 달라졌으면 채우지 않는다."""
    order_ids = [oid for oid, _ in batch]
    live_fp = _batch_fingerprint([(oid, _live_source_sha(session, oid)) for oid in order_ids])
    checkpoint = hashlib.sha256(f"{turn.run_id}:{seq}:{sorted(order_ids)}".encode("utf-8")).hexdigest()
    return runs.write_batch(
        session,
        turn.run_id,
        raw_token=turn.raw_token,
        expected_fingerprint=_batch_fingerprint(list(batch)),
        live_fingerprint=live_fp,
        batch_business_write=lambda s: _resync_batch(s, order_ids, report),
        completed_delta=len(batch),
        batch_seq=seq,
        checkpoint_sha256=checkpoint,
        now=turn.now,
    )


def count_flat_drift(session: Session, order_ids: Sequence[int]) -> int:
    """이 주문들 가운데 목록용 칸이 아직 어긋난 주문이 몇 건인지 센다. 없는 주문은 세지 않는다."""
    drifting = 0
    for order_id in order_ids:
        order = session.get(Order, order_id)
        if order is None:
            continue
        result = classify_order(order)
        if result is not None and result.classification != CLEAN:
            drifting += 1
    return drifting
