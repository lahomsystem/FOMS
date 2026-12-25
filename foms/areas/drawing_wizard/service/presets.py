"""도면 양식 묶음의 규칙."""

from __future__ import annotations

import datetime
import hashlib
import json
import uuid
from typing import Any, Optional

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from foms.areas.drawing_wizard.queries.presets import (
    DRAWING_WIZARD_PRESETS_KEY,
    WIZ_PRESET_POLICY_ID,
    _lookup_preset_receipt,
    add_audit,
    add_receipt,
)
from foms.core.db import db_session
from foms.core.settings import SettingConflictError, locked_setting, saved_setting, write_setting
from foms.services.datetime_kst import now_utc_naive
from models import SystemSettingReceipt

#: 같은 요청을 다시 보냈을 때 처음 답을 그대로 돌려주는 시간. 출고 설정 저장과 같다.
IDEMPOTENCY_REPLAY_WINDOW = datetime.timedelta(hours=24)
MAX_PRESETS = 50
MAX_LABEL_LEN = 30
MAX_TEXT_LEN = 2000


def sanitize_wizard_presets(presets: object) -> list[dict]:
    """양식 목록에서 쓸 수 있는 것만 골라 앞뒤 빈칸을 뗀다.

    글이 아니거나 본문이 없거나 너무 긴 항목은 빼고 ``MAX_PRESETS`` 개까지만 남긴다. 이름이 비면
    본문 첫 줄의 앞 ``MAX_LABEL_LEN`` 자를 이름으로 쓴다.

    Args:
        presets: 화면이 보냈거나 저장돼 있던 값. 목록이 아니면 빈 목록으로 본다.

    Returns:
        ``[{"label": str, "text": str}]`` 목록.
    """
    if not isinstance(presets, list):
        return []
    cleaned: list[dict] = []
    for item in presets:
        if not isinstance(item, dict):
            continue
        label = item.get("label")
        text = item.get("text")
        if not isinstance(text, str):
            continue
        if label is not None and not isinstance(label, str):
            continue
        text = text.strip()
        label = (label or "").strip()
        if not text:
            continue
        if len(text) > MAX_TEXT_LEN or len(label) > MAX_LABEL_LEN:
            continue
        if not label:
            label = text.splitlines()[0][:MAX_LABEL_LEN].strip()
        cleaned.append({"label": label, "text": text})
        if len(cleaned) >= MAX_PRESETS:
            break
    return cleaned


def load_wizard_presets() -> list[dict]:
    """도면팀이 함께 쓰는 양식 묶음을 읽는다. 저장한 것이 없으면 빈 목록이다."""
    return sanitize_wizard_presets(saved_setting(db_session, DRAWING_WIZARD_PRESETS_KEY).value)


_ALLOWED_ITEM_KEYS = frozenset({"label", "text"})


class WizardPresetError(RuntimeError):
    """양식 묶음을 저장하지 못하는 까닭들의 바탕. 주소 코드가 ``status_code`` 로 답한다."""

    status_code = 400
    error_code = "WIZARD_PRESET_ERROR"


class WizardPresetSchemaError(WizardPresetError):
    """보낸 값의 형식이 틀렸다."""

    status_code = 400
    error_code = "WIZARD_PRESET_SCHEMA"


class WizardPresetPreconditionError(WizardPresetError):
    """화면이 읽어 간 판 번호를 보내지 않았다."""

    status_code = 428
    error_code = "PRECONDITION_REQUIRED"


class WizardPresetConflictError(WizardPresetError):
    """화면이 읽어 간 뒤에 다른 사람이 먼저 저장했다. 지금 판 번호를 함께 알린다."""

    status_code = 409
    error_code = "REVISION_CONFLICT"

    def __init__(self, current_version: int) -> None:
        super().__init__(f"presets_version mismatch; current={current_version}")
        self.current_version = current_version


class WizardPresetIdempotencyExpiredError(WizardPresetError):
    """같은 요청 번호를 ``IDEMPOTENCY_REPLAY_WINDOW`` 가 지난 뒤에 다시 보냈다."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_EXPIRED"


class WizardPresetIdempotencyConflictError(WizardPresetError):
    """같은 요청 번호로 다른 내용을 보냈다."""

    status_code = 409
    error_code = "IDEMPOTENCY_KEY_CONFLICT"


def validate_wizard_presets(payload: object) -> list[dict]:
    """저장할 양식 목록의 형식을 검사하고 `sanitize_wizard_presets` 로 다듬는다.

    Args:
        payload: 화면이 보낸 값.

    Returns:
        ``[{"label": str, "text": str}]`` 목록.

    Raises:
        WizardPresetSchemaError: 목록이 아니거나, 항목이 객체가 아니거나, ``label`` · ``text`` 밖의 칸이 있을 때.
    """
    if not isinstance(payload, list):
        raise WizardPresetSchemaError("presets 는 리스트여야 합니다.")
    for item in payload:
        if not isinstance(item, dict):
            raise WizardPresetSchemaError("preset 항목은 객체여야 합니다.")
        extra = set(item) - _ALLOWED_ITEM_KEYS
        if extra:
            raise WizardPresetSchemaError(f"허용되지 않은 필드: {sorted(extra)}")
    return sanitize_wizard_presets(payload)


def request_hash_for(payload: Any) -> str:
    """보낸 내용의 지문. 같은 요청 번호로 다른 내용을 보냈는지 가리는 데 쓴다."""
    blob = json.dumps(payload, sort_keys=True, ensure_ascii=False, default=str)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()


class PresetUpdateResult:
    """저장한 결과. ``replayed`` 면 새로 저장하지 않고 처음 답을 되돌려 준 것이다."""

    def __init__(
        self, *, version: int, receipt_id: str, presets: list[dict],
        body: dict, replayed: bool,
    ) -> None:
        self.version = version
        self.receipt_id = receipt_id
        self.presets = presets
        self.body = body
        self.replayed = replayed


def _result_from_receipt(receipt: SystemSettingReceipt) -> PresetUpdateResult:
    """남겨 둔 처리 기록을 처음 답 그대로 되돌린다."""
    body = receipt.response_body or {}
    presets = ((body.get("data") or {}).get("presets")) or []
    return PresetUpdateResult(
        version=receipt.resulting_version, receipt_id=str(receipt.read_receipt_id),
        presets=presets, body=body, replayed=True,
    )


def _preset_replay(
    session: Session, actor_user_id: Optional[int], idempotency_key: str,
    req_hash: str, now: datetime.datetime,
) -> Optional[PresetUpdateResult]:
    """같은 요청 번호로 이미 처리한 기록이 있으면 그 답을 돌려준다. 없으면 None 이다."""
    existing = _lookup_preset_receipt(session, actor_user_id, idempotency_key)
    if existing is None:
        return None
    if now > existing.expires_at:
        raise WizardPresetIdempotencyExpiredError("idempotency key expired.")
    if existing.request_hash != req_hash:
        raise WizardPresetIdempotencyConflictError("idempotency key reused.")
    return _result_from_receipt(existing)


def _record_preset_receipt(
    session: Session, actor_user_id: Optional[int], idempotency_key: Optional[str],
    req_hash: str, cleaned: list[dict], version: int, now: datetime.datetime,
) -> PresetUpdateResult:
    """처리 기록과 보안 기록을 남긴다. 같은 요청이 먼저 끝났으면 되돌리고 그 답을 돌려준다."""
    receipt_id = str(uuid.uuid4())
    body = {"success": True, "data": {"version": version, "presets": cleaned}}
    add_receipt(
        session, read_receipt_id=receipt_id, actor_user_id=actor_user_id,
        setting_key=DRAWING_WIZARD_PRESETS_KEY, policy_id=WIZ_PRESET_POLICY_ID,
        idempotency_key=idempotency_key, request_hash=req_hash,
        response_status=200, response_body=body, resulting_version=version,
        expires_at=now + IDEMPOTENCY_REPLAY_WINDOW,
    )
    add_audit(
        session, user_id=actor_user_id,
        message=f"DRAWING_WIZARD_PRESET_UPDATE key={DRAWING_WIZARD_PRESETS_KEY} version={version}",
    )
    try:
        session.flush()
    except IntegrityError:
        session.rollback()
        if idempotency_key is None:
            raise
        winner = _lookup_preset_receipt(session, actor_user_id, idempotency_key)
        if winner is None:
            raise
        return _result_from_receipt(winner)
    return PresetUpdateResult(
        version=version, receipt_id=receipt_id, presets=cleaned, body=body, replayed=False,
    )


def _save_presets(session: Session, cleaned: list[dict], if_match_version: Optional[int], current_version: int) -> int:
    """화면이 읽어 간 판 번호가 지금 것과 같을 때만 저장하고 새 판 번호를 돌려준다."""
    if if_match_version is None:
        raise WizardPresetPreconditionError("If-Match(settings_version)가 필요합니다.")
    if if_match_version != current_version:
        raise WizardPresetConflictError(current_version)
    try:
        write_setting(
            session, DRAWING_WIZARD_PRESETS_KEY, cleaned, expected_version=if_match_version,
            description="도면 마법사 사용자 프리셋(도면팀 공유 전역)",
        )
    except SettingConflictError as error:
        raise WizardPresetConflictError(error.current_version) from error
    return current_version + 1


def update_wizard_presets(
    session: Session,
    *,
    actor_user_id: Optional[int],
    payload: object,
    if_match_version: Optional[int],
    idempotency_key: Optional[str] = None,
    now: Optional[datetime.datetime] = None,
) -> PresetUpdateResult:
    """도면팀이 함께 쓰는 양식 묶음을 통째로 바꿔 저장한다. 커밋은 부르는 쪽이 한다.

    형식 검사 → 설정 줄 잠금 → 같은 요청을 이미 처리했는지 → 판 번호 검사 → 저장 → 기록 차례다.

    Args:
        session: 저장할 세션.
        actor_user_id: 저장하는 사람.
        payload: 화면이 보낸 양식 목록.
        if_match_version: 화면이 읽어 간 판 번호.
        idempotency_key: 요청 번호(64자까지). None 이면 같은 요청인지 가리지 않는다.
        now: 시험할 때 넣는 지금 시각.

    Raises:
        WizardPresetError: 형식이 틀렸거나(400), 판 번호가 없거나(428), 판 번호나 요청 번호가 맞지 않을 때(409).
    """
    cleaned = validate_wizard_presets(payload)
    req_hash = request_hash_for(cleaned)
    now = now or now_utc_naive()
    current_version = locked_setting(session, DRAWING_WIZARD_PRESETS_KEY).version
    if idempotency_key is not None:
        replay = _preset_replay(session, actor_user_id, idempotency_key, req_hash, now)
        if replay is not None:
            return replay
    version = _save_presets(session, cleaned, if_match_version, current_version)
    return _record_preset_receipt(session, actor_user_id, idempotency_key, req_hash, cleaned, version, now)
