"""저장해 둔 서울 날짜별 날씨를 읽고, 새로 받은 날씨를 저장한다.

날씨는 설정 표의 `seoul_daily_weather` 한 줄에 들어 있다:
``{"updated_at": iso, "days": {"YYYY-MM-DD": {"kind", "t_min", "t_max", "pop", "src", "base", "slots", "slot_detail"}}}``
``slots`` 는 하루를 6시간씩 네 칸으로 나눈 날씨 종류다. 자료가 없는 칸은 None 이고, 오래전에 저장한 날에는 이 열쇠가 없다.
"""

from __future__ import annotations

import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.board.schemas.weather import KINDS
from foms.core.settings import saved_setting
from models import SystemSetting

WEATHER_KEY = "seoul_daily_weather"


# ── 읽기 (요청 경로, 예외 없음) ──────────────────────────────────


def weather_version(session: Session) -> str:
    """캐시 지문용 — 마지막 저장 시각(새 예보가 들어오면 달력 캐시 키가 바뀐다). 없으면 빈 문자열."""
    value = saved_setting(session, WEATHER_KEY, fresh=True).value
    return str(value.get("updated_at") or "") if isinstance(value, dict) else ""


def load_days(session: Session, first: datetime.date, last: datetime.date) -> dict[str, Any]:
    """기간 날씨 → ``{"updated_at": str, "days": {iso: {"kind","t_max",...}}}``. 없거나 깨졌으면 빈 값."""
    saved = saved_setting(session, WEATHER_KEY).value
    value = saved if isinstance(saved, dict) else {}
    stored = value.get("days") if isinstance(value.get("days"), dict) else {}
    lo, hi = first.isoformat(), last.isoformat()
    days = {iso: v for iso, v in stored.items()
            if lo <= iso <= hi and isinstance(v, dict) and v.get("kind") in KINDS}
    return {"updated_at": str(value.get("updated_at") or ""), "days": days}


# ── 저장 ────────────────────────────────────────────────────────
# 바탕의 write_setting 은 저장할 때마다 판 번호를 올린다. 날씨는 한 시간마다 저절로 바뀌는 자료라
# 판 번호를 올리지 않고 저장해 왔으므로, 여기서는 줄을 직접 잠그고 쓴다.


def locked_weather_row(session: Session) -> Optional[SystemSetting]:
    """날씨가 저장된 줄을 잠가서 준다. 아직 저장한 적이 없으면 None."""
    return session.query(SystemSetting).filter(SystemSetting.setting_key == WEATHER_KEY).with_for_update().first()


def put_weather(session: Session, row: Optional[SystemSetting], value: dict[str, Any]) -> None:
    """날씨 전체를 바꿔 넣는다. `row` 는 `locked_weather_row` 가 준 줄이고, 커밋은 부르는 쪽이 한다."""
    if row is None:
        session.add(SystemSetting(setting_key=WEATHER_KEY, setting_value=value,
                                  description="모바일 달력 서울 날짜별 날씨(기상청 예보 캐시, SIDEFX 루프가 갱신)"))
        return
    row.setting_value = value
    flag_modified(row, "setting_value")
