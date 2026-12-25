"""오래된 휴지통 주문 가운데 아주 지울 것을 고르고 계획을 세운다."""

from __future__ import annotations

import datetime
import hashlib
import json
from dataclasses import dataclass
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.order_rules.service.json_default import json_default
from foms.areas.order_upkeep.queries.retention_plan import attachment_rows, order_row, trashed_orders
from foms.core.cache import cache_name
from foms.core.db import Base
from foms.services.datetime_kst import now_utc_naive

# 옛 도구와 새 코드가 같은 예외를 잡아야 해서 옛 모듈의 것을 그대로 쓴다(두 벌로 만들지 않는다).
from foms.services.orders.delete_retention import DeleteRetentionError, DeleteRetentionFKError

OPERATION_ID = "DELETE_RETENTION_APPLY"
PACKET_ID = "DELETE-RETENTION-01"
DEFAULT_PHASE = "apply"

# 주문을 휴지통에 넣을 때 ``deleted_at`` 에 적는 꼴.
_DELETED_AT_FORMAT = "%Y-%m-%d %H:%M:%S"

# 아주 지운 주문은 되돌릴 수 없어서 기본을 1년으로 넉넉히 둔다. 더 짧아야 하면 부르는 쪽이 값을 넘긴다.
DEFAULT_RETENTION_DAYS = 365
DEFAULT_BATCH_SIZE = 500

# 지우는 일이 한 번에 하나만 돌게 하는 잠금 이름.
_ADVISORY_LOCK_KEY = cache_name("delete_retention_apply")

# 주문을 꼭 가리켜야 해서 연결을 끊을 수 없지만, 주문과 함께 지워도 되는 딸린 줄.
# 여기에 없는 표가 주문을 꼭 가리키면 아무것도 지우지 않고 멈춘다(``_assert_fk_coverage``).
_DELETE_CHILD_REFERRERS = frozenset({
    ("order_mutation_read_resources", "order_id"),  # 주문을 읽은 기록
})


@dataclass(frozen=True)
class DeleteRetentionResult:
    """지운 결과. 확인만 한 때도 같은 꼴로 돌려준다.

    Attributes:
        target_count: 지울 주문 수.
        deleted: 실제로 지운 주문 수. 확인만 했으면 0.
        applied: 정말 지웠으면 True.
        consumed: 승인을 써 버렸으면 True. 확인만 했으면 False.
        plan_sha256: 계획 전체의 해시. 승인받은 계획과 같다.
        count_sha256: 지울 주문의 번호와 수의 해시.
        result_sha256: 지운 결과의 해시. 확인만 했으면 None.
        storage_targets: 함께 지울 저장소 파일. 정말 지울 때만 있고, 부르는 쪽이 커밋한 뒤에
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


def _canonical_bytes(obj: Any) -> bytes:
    """같은 자료면 언제나 같은 글자가 되게 칸 차례를 맞춰 JSON 으로 적는다."""
    return json.dumps(
        obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=json_default,
    ).encode("utf-8")


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _classify_referrers() -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """주문을 지울 때 DB 가 알아서 정리하지 않는 칸을 ``(비울 칸, 함께 지울 칸, 어떻게 할지 모르는 칸)`` 으로 나눈다.

    * 비울 칸: 비워도 되는 칸이라 줄은 남기고 주문과의 연결만 끊는다.
    * 함께 지울 칸: 비울 수 없지만 ``_DELETE_CHILD_REFERRERS`` 에 적혀 있다.
    * 어떻게 할지 모르는 칸: 비울 수 없고 적혀 있지도 않다. 하나라도 있으면 지우지 않는다.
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
    """주문을 지울 때 어떻게 할지 정해 두지 않은 딸린 줄이 있으면 멈춘다. 모르는 자료를 말없이 지우지 않으려는 것이다.

    Raises:
        DeleteRetentionFKError: 정해 두지 않은 칸이 있다.
    """
    _, _, unhandled = _classify_referrers()
    if unhandled:
        raise DeleteRetentionFKError(
            f"unhandled NOT NULL non-cascade referrers to orders.id: {unhandled}; "
            "hard delete would violate FK integrity and blind-deleting them is unsafe — "
            "add to _DELETE_CHILD_REFERRERS only after review."
        )


def _parse_deleted_at(value: Optional[str]) -> Optional[datetime.datetime]:
    """휴지통에 넣은 때를 읽는다. 못 읽으면 None 이고, 그 주문은 지우지 않는다."""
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
    """휴지통에 넣은 지 ``retention_days`` 일이 넘은 주문 번호를 작은 것부터 고른다.

    넣은 때를 읽을 수 없는 주문은 고르지 않는다.

    Raises:
        DeleteRetentionError: ``retention_days`` 가 0 보다 작다.
    """
    if retention_days < 0:
        raise DeleteRetentionError("retention_days must be >= 0")
    cutoff = (now or now_utc_naive()) - datetime.timedelta(days=retention_days)
    targets = []
    for oid, deleted_at in trashed_orders(session):
        parsed = _parse_deleted_at(deleted_at)
        if parsed is not None and parsed < cutoff:
            targets.append(int(oid))
    return targets


def _attachment_ref_sha256(row: dict[str, Any]) -> str:
    """첨부 파일 한 줄의 해시. 계획을 세운 뒤에 첨부가 바뀌었는지 알아보는 데 쓴다.

    파일을 내려받지 않고 저장소 자리 · 이름 · 크기만 보므로 파일 내용이 바뀐 것은 알 수 없다.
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
    """지우기 전의 주문 한 줄과 첨부 파일 줄을 그대로 담는다. 주문이 없으면 None."""
    order = order_row(session, order_id)
    if order is None:
        return None
    return {
        "order": dict(order),
        "attachments": [
            {**dict(a), "ref_sha256": _attachment_ref_sha256(dict(a))}
            for a in attachment_rows(session, order_id)
        ],
    }
