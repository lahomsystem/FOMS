"""달력 금액 색 설정을 읽고 쓴다."""

from __future__ import annotations

from typing import Optional

from sqlalchemy.orm import Session

from foms.areas.board.schemas.calendar_colors import CALENDAR_COLORS_KEY
from models import SystemSetting


def _row(session: Session, *, for_update: bool = False) -> Optional[SystemSetting]:
    query = session.query(SystemSetting).filter(SystemSetting.setting_key == CALENDAR_COLORS_KEY)
    if for_update:
        query = query.with_for_update()
    return query.first()
