"""출고 설정 명단을 저장한다(같은 요청을 두 번 받아도 한 번만)."""

from __future__ import annotations

import copy
import datetime
import hashlib
import json
import uuid
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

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
from foms.services.datetime_kst import now_utc_naive
from models import SecurityLog, SystemSetting, SystemSettingReceipt


# --------------------------------------------------------------------------- #
# command: version(If-Match) + receipt/idempotency + audit 를 한 transaction 에
# --------------------------------------------------------------------------- #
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
    """reference 리스트를 optimistic lock + receipt + audit 로 원자 갱신한다.

    호출부가 ``session.commit()`` 을 소유한다. 순서: schema 검증 → SystemSetting row
    ``FOR UPDATE`` 잠금 → idempotency 조회(replay) → If-Match(version) 검증 → canonical
    저장(payload 에 없는 key 는 기존 값 보존) → version bump → receipt/SecurityLog 기록.

    Args:
        session: business transaction 세션(커밋 미수행).
        actor_user_id: 요청 actor(receipt 소유자·audit 주체).
        payload: request body(제어 필드 제외한 reference 리스트).
        if_match_version: client 가 보낸 현재 version(None 이면 428).
        idempotency_key: UUID 문자열(≤64자) 또는 None(dedupe 안 함).
        now: 테스트용 시각 주입(기본 now_utc_naive()).

    Returns:
        ReferenceUpdateResult(version/receipt_id/body/replayed).

    Raises:
        ShipmentReferenceSchemaError/DuplicateError: 스키마/중복 위반(400/422).
        ShipmentReferencePreconditionError: If-Match 누락(428).
        ShipmentReferenceConflictError: If-Match 불일치(409, 현재 version 동봉).
        ShipmentReferenceIdempotency*Error: replay window 초과/hash 불일치(409).
    """
    canonical = validate_reference_payload(payload)  # 400/422 먼저(잠금 전).
    req_hash = request_hash_for(canonical)
    now = now or now_utc_naive()

    setting = (
        session.query(SystemSetting)
        .filter(SystemSetting.setting_key == SHIPMENT_REFERENCE_SETTING_KEY)
        .with_for_update()
        .one_or_none()
    )
    current_version = setting.version if setting is not None else 0

    if idempotency_key is not None:
        existing = _lookup_receipt(session, actor_user_id, idempotency_key)
        if existing is not None:
            if now > existing.expires_at:
                raise ShipmentReferenceIdempotencyExpiredError("idempotency key expired.")
            if existing.request_hash != req_hash:
                raise ShipmentReferenceIdempotencyConflictError("idempotency key reused.")
            return ReferenceUpdateResult(
                version=existing.resulting_version,
                receipt_id=str(existing.read_receipt_id),
                body=existing.response_body,
                replayed=True,
            )

    if if_match_version is None:
        raise ShipmentReferencePreconditionError("If-Match(settings_version)가 필요합니다.")
    if if_match_version != current_version:
        raise ShipmentReferenceConflictError(current_version)
    # 시공자 ↔ 별도 시공 겹침은 잠근 저장값과 견준다(요청에 한쪽만 실려도 막는다).
    _check_separate_overlap(setting.setting_value if setting is not None else None, canonical)

    setting = _write_canonical(session, setting, canonical)
    setting.version = current_version + 1

    receipt_id = str(uuid.uuid4())
    body = {"success": True, "data": {"version": setting.version, "settings": canonical}}
    receipt = SystemSettingReceipt(
        read_receipt_id=receipt_id,
        actor_user_id=actor_user_id,
        setting_key=SHIPMENT_REFERENCE_SETTING_KEY,
        policy_id=SHIPMENT_REFERENCE_POLICY_ID,
        idempotency_key=idempotency_key,
        request_hash=req_hash,
        response_status=200,
        response_body=body,
        resulting_version=setting.version,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    )
    session.add(receipt)
    session.add(SecurityLog(
        user_id=actor_user_id,
        message=f"SHIPMENT_REFERENCE_UPDATE key={SHIPMENT_REFERENCE_SETTING_KEY} version={setting.version}",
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
        return ReferenceUpdateResult(
            version=winner.resulting_version, receipt_id=str(winner.read_receipt_id),
            body=winner.response_body, replayed=True,
        )
    return ReferenceUpdateResult(
        version=setting.version, receipt_id=receipt_id, body=body, replayed=False,
    )


def _write_canonical(
    session: Session, setting: Optional[SystemSetting], canonical: dict[str, Any]
) -> SystemSetting:
    """canonical 리스트를 setting_value 에 병합 저장한다(canonical 에 없는 key 는 보존).

    기존 row 가 없으면 생성한다(version=0 baseline → 호출부가 1 로 bump). merge 이므로
    payload 가 보내지 않은 key(예: ``construction_workers``)의 기존 값은 유실되지 않는다.
    """

    if setting is None:
        setting = SystemSetting(
            setting_key=SHIPMENT_REFERENCE_SETTING_KEY, version=0,
            description="ERP 출고 reference 리스트(SHIPMENT-REFERENCE-01)",
        )
        session.add(setting)
        session.flush()  # FOR UPDATE 이후 신규 row 를 즉시 물화(version bump 대상 확보).
    value = copy.deepcopy(setting.setting_value if isinstance(setting.setting_value, dict) else {})
    value.update(canonical)
    value.pop("drawing_manager", None)  # old drawing 필드는 canonical 로 대체(중복 제거).
    value.pop("drawing_manager_en", None)
    value.pop("measurement_manager", None)
    setting.setting_value = value
    flag_modified(setting, "setting_value")
    return setting
