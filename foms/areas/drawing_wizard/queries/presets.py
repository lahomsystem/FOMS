"""도면 양식 묶음에 쓸 자료를 DB 에서 읽는다."""

from __future__ import annotations

import copy
from typing import Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.persistence.main.models import SystemSetting
from models import SystemSettingReceipt

#: AUTH-01 정책 식별자(WIZ-PRESET-01). DRAWING team + Admin(전역 preset 관리). CS/SALES deny.
WIZ_PRESET_POLICY_ID = "DRAWING_TEAM"
DRAWING_WIZARD_PRESETS_KEY = "drawing_wizard_presets"


def current_presets_version(session: Session) -> int:
    """현재 preset collection 의 optimistic-lock version(row 없으면 0).

    Args:
        session: 조회 세션.

    Returns:
        ``SystemSetting.version`` 정수(저장 row 없으면 0 — GET 이 If-Match 로 되보냄).
    """
    setting = (
        session.query(SystemSetting)
        .filter(SystemSetting.setting_key == DRAWING_WIZARD_PRESETS_KEY)
        .first()
    )
    return int(getattr(setting, "version", 0) or 0) if setting is not None else 0


def _lookup_preset_receipt(
    session: Session, actor_user_id: Optional[int], idempotency_key: str,
) -> Optional[SystemSettingReceipt]:
    """(actor, WIZ_PRESET_POLICY_ID, key) 로 기존 receipt 를 조회한다(없으면 None)."""
    return (
        session.query(SystemSettingReceipt)
        .filter(
            SystemSettingReceipt.actor_user_id == actor_user_id,
            SystemSettingReceipt.policy_id == WIZ_PRESET_POLICY_ID,
            SystemSettingReceipt.idempotency_key == idempotency_key,
        )
        .one_or_none()
    )


def _write_presets(
    session: Session, setting: Optional[SystemSetting], cleaned: list[dict],
) -> SystemSetting:
    """정규화된 preset 목록을 setting_value 에 저장한다(없으면 version=0 baseline 생성)."""
    if setting is None:
        setting = SystemSetting(
            setting_key=DRAWING_WIZARD_PRESETS_KEY, version=0,
            description="도면 마법사 사용자 프리셋(도면팀 공유 전역)",
        )
        session.add(setting)
        session.flush()  # FOR UPDATE 이후 신규 row 물화(version bump 대상 확보).
    setting.setting_value = copy.deepcopy(cleaned)
    flag_modified(setting, "setting_value")
    return setting
