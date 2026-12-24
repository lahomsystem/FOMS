"""화면이나 뒷일이 저장해 둔 설정값을 읽는 문."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, scoped_session

from models import SystemSetting

__all__ = ["read_setting"]


def read_setting(db: Session | scoped_session, key: str) -> dict[str, Any]:
    """설정 한 줄의 값을 돌려준다.

    Args:
        db: `foms.core.db.get_db` 가 내준 세션.
        key: `system_settings` 표의 이름.

    Returns:
        저장된 값의 사본. 줄이 없거나 저장된 모양이 dict 가 아니면 빈 dict.
    """
    row = db.get(SystemSetting, key)
    value = row.setting_value if row is not None else None
    return dict(value) if isinstance(value, dict) else {}
