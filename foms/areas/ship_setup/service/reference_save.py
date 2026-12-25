"""출고 설정 명단을 저장한다(같은 요청을 두 번 받아도 한 번만)."""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.areas.ship_setup.schemas.reference import (
    IDEMPOTENCY_REPLAY_WINDOW,
    SHIPMENT_REFERENCE_POLICY_ID,
    SHIPMENT_REFERENCE_SETTING_KEY,
    ReferenceUpdateResult,
    ShipmentReferenceConflictError,
    ShipmentReferenceIdempotencyConflictError,
    ShipmentReferenceIdempotencyExpiredError,
    ShipmentReferencePreconditionError,
)
from foms.areas.ship_setup.service.reference_rules import (
    _check_separate_overlap,
    validate_reference_payload,
)
from foms.core.clock import now_utc_naive
from foms.core.settings import SettingConflictError, locked_setting, write_setting
from foms.services.orders.order_mutation_policy import POLICY_REGISTRY, Decision, evaluate_policy
from models import SecurityLog, SystemSettingReceipt, User


# --------------------------------------------------------------------------- #
# command: version(If-Match) + receipt/idempotency + audit 를 한 transaction 에
# --------------------------------------------------------------------------- #
def reference_decision(user: Optional[User]) -> Decision:
    """출고 설정 명단을 고칠 수 있는 사람인지 판정한다. 쉬는 날 승인도 이 명단을 고치므로 같은 판정을 쓴다."""
    return evaluate_policy(POLICY_REGISTRY[SHIPMENT_REFERENCE_POLICY_ID], user)


def reference_teams() -> frozenset[str]:
    """출고 설정 명단을 고칠 수 있는 팀."""
    return POLICY_REGISTRY[SHIPMENT_REFERENCE_POLICY_ID].teams


def request_hash_for(payload: Any) -> str:
    """canonical payload 의 sha256 hex(same-key/different-hash 감지·receipt 저장용)."""
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


def _lookup_receipt(
    session: Session, actor_user_id: int, idempotency_key: str
) -> Optional[SystemSettingReceipt]:
    return (
        session.query(SystemSettingReceipt)
        .filter(
            SystemSettingReceipt.actor_user_id == actor_user_id,
            SystemSettingReceipt.policy_id == SHIPMENT_REFERENCE_POLICY_ID,
            SystemSettingReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


def update_shipment_reference_lists(
    session: Session,
    *,
    actor_user_id: int,
    payload: Any,
    if_match_version: Optional[int],
    idempotency_key: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
) -> ReferenceUpdateResult:
    """명단을 저장한다. 커밋은 부르는 쪽이 한다. 요청에 없는 목록은 저장된 값을 그대로 둔다.

    Args:
        if_match_version: 화면이 읽어 간 판 번호. 보내지 않았으면(None) 저장하지 않는다.
        idempotency_key: 같은 요청을 알아보는 열쇠(64자까지). None 이면 견주지 않는다.
        now: 시험에서 시각을 정해 줄 때만 쓴다.

    Raises:
        ShipmentReferenceError: 저장하지 못한 까닭마다 다른 하위 오류이고, 상태 번호와 코드가 들어 있다.
    """
    canonical = validate_reference_payload(payload)  # 400/422 먼저(잠금 전).
    req_hash = request_hash_for(canonical)
    now = now or now_utc_naive()

    stored = locked_setting(session, SHIPMENT_REFERENCE_SETTING_KEY)

    replayed = _replay_of(session, actor_user_id, idempotency_key, req_hash, now)
    if replayed is not None:
        return replayed
    if if_match_version is None:
        raise ShipmentReferencePreconditionError("If-Match(settings_version)가 필요합니다.")
    if if_match_version != stored.version:
        raise ShipmentReferenceConflictError(stored.version)
    # 시공자 ↔ 별도 시공 겹침은 잠근 저장값과 견준다(요청에 한쪽만 실려도 막는다).
    saved = stored.value if isinstance(stored.value, dict) else {}
    _check_separate_overlap(saved, canonical)

    _write(session, _merged(saved, canonical), if_match_version)
    version = stored.version + 1
    return _record(session, SystemSettingReceipt(
        read_receipt_id=str(uuid.uuid4()),
        actor_user_id=actor_user_id,
        setting_key=SHIPMENT_REFERENCE_SETTING_KEY,
        policy_id=SHIPMENT_REFERENCE_POLICY_ID,
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        response_status=200,
        response_body={"success": True, "data": {"version": version, "settings": canonical}},
        resulting_version=version,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    ))


def _write(session: Session, value: dict[str, Any], read_version: int) -> None:
    """설정을 저장한다. 처음 저장하는 사이에 다른 쪽이 먼저 줄을 만들었으면 겹침 오류로 알린다."""
    try:
        write_setting(session, SHIPMENT_REFERENCE_SETTING_KEY, value, expected_version=read_version,
                      description="ERP 출고 reference 리스트(SHIPMENT-REFERENCE-01)")
    except SettingConflictError as error:
        raise ShipmentReferenceConflictError(error.current_version) from error


def _replay_of(
    session: Session,
    actor_user_id: int,
    idempotency_key: Optional[str],
    req_hash: str,
    now: datetime.datetime,
) -> Optional[ReferenceUpdateResult]:
    """같은 요청을 이미 저장했으면 그때의 답을 돌려준다. 처음 온 요청이면 None 이다."""
    if idempotency_key is None:
        return None
    existing = _lookup_receipt(session, actor_user_id, idempotency_key)
    if existing is None:
        return None
    if now > existing.expires_at:
        raise ShipmentReferenceIdempotencyExpiredError("idempotency key expired.")
    if existing.request_hash != req_hash:
        raise ShipmentReferenceIdempotencyConflictError("idempotency key reused.")
    return _result_of(existing, replayed=True)


def _result_of(receipt: SystemSettingReceipt, *, replayed: bool) -> ReferenceUpdateResult:
    return ReferenceUpdateResult(
        version=receipt.resulting_version,
        receipt_id=str(receipt.read_receipt_id),
        body=receipt.response_body,
        replayed=replayed,
    )


def _merged(stored: dict[str, Any], canonical: dict[str, Any]) -> dict[str, Any]:
    """저장된 값에 이번 목록을 덮어쓴다. 요청에 없던 목록은 그대로 남고, 옛 꼴의 담당자 칸은 지운다."""
    value = {**stored, **canonical}
    for old_field in ("drawing_manager", "drawing_manager_en", "measurement_manager"):
        value.pop(old_field, None)
    return value


def _record(session: Session, receipt: SystemSettingReceipt) -> ReferenceUpdateResult:
    """영수증과 보안 기록을 남긴다. 같은 요청이 한발 먼저 저장됐으면 되돌리고 그쪽 답을 돌려준다."""
    actor_user_id, idempotency_key = receipt.actor_user_id, receipt.idempotency_key
    result = _result_of(receipt, replayed=False)
    session.add(receipt)
    session.add(SecurityLog(
        user_id=actor_user_id,
        message=f"SHIPMENT_REFERENCE_UPDATE key={SHIPMENT_REFERENCE_SETTING_KEY} version={result.version}",
    ))
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        if idempotency_key is None:
            raise
        winner = _lookup_receipt(session, actor_user_id, idempotency_key)
        if winner is None:
            raise
        return _result_of(winner, replayed=True)
    return result
