"""오래된 휴지통 주문 가운데 아주 지울 것을 고르고 계획을 세운다."""

from __future__ import annotations

import datetime
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy import text
from sqlalchemy.orm import Session

from db import Base
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.json_default import json_default

OPERATION_ID = "DELETE_RETENTION_APPLY"
PACKET_ID = "DELETE-RETENTION-01"
DEFAULT_PHASE = "apply"

# DELETE-CORE 가 ``deleted_at`` 를 쓰는 고정폭 포맷(휴지통 desc 정렬 계약과 동일).
_DELETED_AT_FORMAT = "%Y-%m-%d %H:%M:%S"

# 주문 물리 삭제는 되돌릴 수 없다 — 기본 retention 을 보수적으로 1년으로 둔다(운영자가
# 명시 override). ponytail: 안전 상한값. 더 짧게가 필요하면 인자로 낮춘다.
DEFAULT_RETENTION_DAYS = 365
DEFAULT_BATCH_SIZE = 500

# 전역 직렬화 락 — 동시 apply 를 한 번에 하나로 묶는다. xact 락이라 tx 종료 시 자동 해제.
# ponytail: global lock, retention purge 는 저빈도라 per-batch 락 불필요.
_ADVISORY_LOCK_KEY = "foms:delete_retention_apply"

# ``orders.id`` 를 참조하며 DB CASCADE/SET NULL 로 정리 안 되는 **NOT NULL** 참조 중, 주문과
# 함께 삭제해도 안전한 ephemeral child 만 여기 명시한다(이들은 하드 삭제 시 함께 지운다).
# nullable 참조자는 자동 NULL 처리되므로 allowlist 가 필요 없다. NOT NULL 참조자가 여기에
# 없으면 :func:`_assert_fk_coverage` 가 fail-closed 한다 — 알 수 없는 데이터의 묵시 삭제 금지.
# ponytail: 새 NOT NULL ephemeral child 참조자가 생기면 여기에만 추가한다.
_DELETE_CHILD_REFERRERS = frozenset({
    ("order_mutation_read_resources", "order_id"),  # ephemeral read-receipt child
})


class DeleteRetentionError(RuntimeError):
    """대상 선정/검증/삭제 계약 위반(호출자는 삭제 0 으로 처리)."""


class DeleteRetentionDriftError(DeleteRetentionError):
    """live 상태가 승인된 plan(id 집합·count·snapshot)과 달라 삭제를 중단."""


class DeleteRetentionFKError(DeleteRetentionError):
    """``orders.id`` 를 참조하는 미처리 non-cascade FK 존재(하드 삭제가 FK 를 깰 위험)."""


@dataclass(frozen=True)
class DeleteRetentionResult:
    """apply/dry-run 결과.

    Attributes:
        target_count: live 재계산으로 확정된 삭제 대상 주문 수.
        deleted: 실제 삭제된 주문 수(dry-run 은 0).
        applied: ``apply=True`` 로 삭제를 수행했으면 True.
        consumed: OPS-APPROVAL 토큰을 소비했으면 True(dry-run 은 False).
        plan_sha256: 실행 시 검증한 plan 해시(승인 artifact_sha256 과 일치).
        count_sha256: expected count hash(id 집합·수 커밋).
        result_sha256: consume 결과 해시(dry-run 은 None).
        storage_targets: 지울 저장소 파일(키·접두어, apply 만). 파일은 호출자가 **커밋 성공 뒤**
            :func:`foms.services.order_storage_cleanup.delete_storage_targets` 로 지운다.
    """

    target_count: int
    deleted: int
    applied: bool
    consumed: bool
    plan_sha256: str
    count_sha256: str
    result_sha256: Optional[str] = None
    storage_targets: Optional[dict] = None


# --------------------------------------------------------------------------- #
# canonical hashing (float 포함 임의 structured_data 를 결정적으로 해시)
# --------------------------------------------------------------------------- #
def _canonical_bytes(obj: Any) -> bytes:
    """sorted-key compact JSON UTF-8 bytes(결정적). float 는 DB 값 그대로 직렬화."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=json_default,
    ).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _classify_referrers() -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """non-cascade 참조자를 ``(nullable, delete_children, notnull_unhandled)`` 로 분류.

    * nullable → 하드 삭제 시 NULL 로 링크만 끊는다(행 보존, 비파괴).
    * delete_children → NOT NULL 이며 allowlist 에 있는 ephemeral child(함께 삭제).
    * notnull_unhandled → NOT NULL 인데 allowlist 에 없음(fail-closed 대상).
    """
    nullable: list[tuple[str, str]] = []
    delete_children: list[tuple[str, str]] = []
    notnull_unhandled: list[tuple[str, str]] = []
    for table in Base.metadata.tables.values():
        for fk in table.foreign_keys:
            if fk.column.table.name != "orders" or fk.column.name != "id":
                continue
            if (fk.ondelete or "").upper() in ("CASCADE", "SET NULL"):
                continue
            key = (table.name, fk.parent.name)
            if fk.parent.nullable:
                nullable.append(key)
            elif key in _DELETE_CHILD_REFERRERS:
                delete_children.append(key)
            else:
                notnull_unhandled.append(key)
    return sorted(nullable), sorted(delete_children), sorted(notnull_unhandled)


def _assert_fk_coverage() -> None:
    """CASCADE/SET NULL 로 정리 안 되고 nullable 도 아니며 allowlist 에도 없는 NOT NULL
    참조자가 있으면 중단(알 수 없는 데이터의 묵시 삭제 금지 — fail-closed).

    :raises DeleteRetentionFKError: 미처리 NOT NULL non-cascade 참조자 존재.
    """
    _, _, unhandled = _classify_referrers()
    if unhandled:
        raise DeleteRetentionFKError(
            f"unhandled NOT NULL non-cascade referrers to orders.id: {unhandled}; "
            "hard delete would violate FK integrity and blind-deleting them is unsafe — "
            "add to _DELETE_CHILD_REFERRERS only after review."
        )


# --------------------------------------------------------------------------- #
# 대상 선정 + plan 조립
# --------------------------------------------------------------------------- #
def _parse_deleted_at(value: Optional[str]) -> Optional[datetime.datetime]:
    """``deleted_at`` 문자열을 canonical 포맷으로 파싱(실패 시 None → 대상 제외)."""
    if not value:
        return None
    try:
        return datetime.datetime.strptime(value, _DELETED_AT_FORMAT)
    except (ValueError, TypeError):
        return None


def select_retention_targets(
    session: Session,
    *,
    retention_days: int = DEFAULT_RETENTION_DAYS,
    now: Optional[datetime.datetime] = None,
) -> list[int]:
    """soft-delete + retention 경과 주문 id(오름차순)를 반환.

    ``deleted_at`` 이 세팅되고 canonical 포맷으로 파싱되며 ``now - retention_days`` 이전인
    주문만 대상이다. 파싱 불가한 legacy 값은 안전하게 제외한다(날짜를 확신 못 하면 삭제 안 함).

    :raises DeleteRetentionError: retention_days<0.
    """
    if retention_days < 0:
        raise DeleteRetentionError("retention_days must be >= 0")
    cutoff = (now or now_utc_naive()) - datetime.timedelta(days=retention_days)
    rows = session.execute(
        text("SELECT id, deleted_at FROM orders WHERE deleted_at IS NOT NULL ORDER BY id")
    ).all()
    targets = []
    for oid, deleted_at in rows:
        parsed = _parse_deleted_at(deleted_at)
        if parsed is not None and parsed < cutoff:
            targets.append(int(oid))
    return targets


def _attachment_ref_sha256(row: dict[str, Any]) -> str:
    """첨부의 storage 참조/메타데이터 해시.

    ponytail: R2 실제 바이트를 안 받으므로 storage_key+메타데이터 identity 해시다(계획↔
    실행 사이 첨부 집합 변동을 감지하는 데 충분). 진짜 content hash 가 필요하면 R2 fetch 를
    붙여 이 함수만 교체한다.
    """
    ident = {
        "storage_key": row.get("storage_key"),
        "thumbnail_key": row.get("thumbnail_key"),
        "filename": row.get("filename"),
        "file_type": row.get("file_type"),
        "category": row.get("category"),
        "file_size": row.get("file_size"),
    }
    return _sha256_hex(_canonical_bytes(ident))


def _order_snapshot(session: Session, order_id: int) -> Optional[dict[str, Any]]:
    """주문 row + 첨부(해시 포함)를 before snapshot(export 백업)으로 직렬화."""
    order = session.execute(
        text("SELECT * FROM orders WHERE id = :id"), {"id": order_id}
    ).mappings().one_or_none()
    if order is None:
        return None
    attachments = session.execute(
        text(
            "SELECT id, storage_key, thumbnail_key, filename, file_type, category, "
            "file_size FROM order_attachments WHERE order_id = :id ORDER BY id"
        ),
        {"id": order_id},
    ).mappings().all()
    return {
        "order": dict(order),
        "attachments": [
            {**dict(a), "ref_sha256": _attachment_ref_sha256(dict(a))} for a in attachments
        ],
    }
