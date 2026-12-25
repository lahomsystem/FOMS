"""시공비 · 회계팀이 정한 요율 · 메모를 저장한다."""

from __future__ import annotations

from typing import Any, Optional

from foms.areas.commission.service.read_model import input_payload
from models import SalesCommissionInput, SecurityLog

_INPUT_FIELDS = ("install_cost", "rate_override_bp", "note")


def save_input(db, order_id: int, cleaned: dict[str, Any], *, expected_version: int,
               actor_id: int) -> Optional[dict[str, Any]]:
    """입력 줄을 잠그고 고친 뒤 보안 기록을 남긴다. 저장을 끝내는 일(commit)은 부르는 쪽이 한다.

    Returns:
        저장한 값. 그사이 다른 사람이 고쳐 판 번호가 다르면 None.
    """
    row = (db.query(SalesCommissionInput).filter(SalesCommissionInput.order_id == order_id)
           .with_for_update().first())
    current = int(row.version or 1) if row is not None else 0
    if expected_version != current:
        return None
    before = input_payload(order_id, row)
    if row is None:
        row = SalesCommissionInput(order_id=order_id, version=1)
        db.add(row)
    else:
        row.version = current + 1
    for field, value in cleaned.items():
        setattr(row, field, value)
    row.updated_by_user_id = actor_id
    db.flush()
    after = input_payload(order_id, row)
    changed = {f: {"before": before[f], "after": after[f]} for f in _INPUT_FIELDS if before[f] != after[f]}
    db.add(SecurityLog(
        user_id=actor_id, action="SALES_COMMISSION_INPUT_SAVED", target_type="order", target_id=order_id,
        message=f"영업 수수료 입력 저장: 주문 {order_id}",
        detail={"order_id": order_id, "version": after["version"], "changed": changed},
    ))
    return after
