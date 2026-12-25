"""시공비 설정 줄을 DB 에서 읽는다."""

from __future__ import annotations

from typing import Optional

from foms.areas.crew_pay.schemas.settings_key import SETTINGS_KEY
from models import SystemSetting


# --------------------------------------------------------------------------
# 읽기
# --------------------------------------------------------------------------
def settings_row(db, *, lock: bool = False) -> Optional[SystemSetting]:
    query = db.query(SystemSetting).filter(SystemSetting.setting_key == SETTINGS_KEY)
    return (query.with_for_update() if lock else query).first()
