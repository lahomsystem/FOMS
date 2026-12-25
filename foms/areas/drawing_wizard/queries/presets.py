"""도면 양식 묶음에 쓸 자료를 DB 에서 읽고, 저장한 기록을 남긴다."""

from __future__ import annotations

from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.core.settings import saved_setting
from models import SecurityLog, SystemSettingReceipt

#: 양식 묶음을 저장할 수 있는 사람을 정한 정책 이름. 도면팀과 관리자만 된다.
WIZ_PRESET_POLICY_ID = "DRAWING_TEAM"
DRAWING_WIZARD_PRESETS_KEY = "drawing_wizard_presets"


def current_presets_version(session: Session) -> int:
    """지금 저장된 양식 묶음의 판 번호. 저장한 것이 없으면 0 이고, 화면이 저장할 때 되보낸다."""
    return saved_setting(session, DRAWING_WIZARD_PRESETS_KEY).version


def _lookup_preset_receipt(
    session: Session, actor_user_id: Optional[int], idempotency_key: str,
) -> Optional[SystemSettingReceipt]:
    """그 사람이 같은 요청 번호로 양식 묶음을 저장한 처리 기록. 없으면 None 이다."""
    return (
        session.query(SystemSettingReceipt)
        .filter(
            SystemSettingReceipt.actor_user_id == actor_user_id,
            SystemSettingReceipt.policy_id == WIZ_PRESET_POLICY_ID,
            SystemSettingReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


def add_receipt(session: Session, **fields: Any) -> None:
    """저장한 요청의 처리 기록 한 줄을 더한다. 커밋은 부르는 쪽이 한다."""
    session.add(SystemSettingReceipt(**fields))


def add_audit(session: Session, **fields: Any) -> None:
    """보안 기록 한 줄을 더한다. 커밋은 부르는 쪽이 한다."""
    session.add(SecurityLog(**fields))
