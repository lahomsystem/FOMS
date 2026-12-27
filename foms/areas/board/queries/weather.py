"""저장해 둔 서울 날짜별 날씨를 읽고, 새로 받은 날씨를 저장한다.

날씨는 설정 표의 `seoul_daily_weather` 한 줄에 들어 있다:
``{"updated_at": iso, "days": {"YYYY-MM-DD": {"kind", "t_min", "t_max", "pop", "src", "base", "slots", "slot_detail"}}}``
``slots`` 는 하루를 6시간씩 네 칸으로 나눈 날씨 종류다. 자료가 없는 칸은 None 이고, 오래전에 저장한 날에는 이 열쇠가 없다.
"""

from __future__ import annotations

import datetime
from typing import Any

from sqlalchemy.orm import Session

from foms.areas.board.schemas.weather import KINDS
from foms.core.settings import locked_setting, saved_setting, write_setting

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


def locked_weather(session: Session) -> dict[str, Any]:
    """날씨가 저장된 줄을 잠그고 그 값을 준다. 없거나 깨졌으면 빈 값."""
    value = locked_setting(session, WEATHER_KEY).value
    return value if isinstance(value, dict) else {}


def put_weather(session: Session, value: dict[str, Any]) -> None:
    """날씨 전체를 바꿔 넣는다. 뒤에서 저절로 도는 일이라 판 번호는 견주지 않는다. 커밋은 부르는 쪽이 한다."""
    write_setting(session, WEATHER_KEY, value,
                  description="모바일 달력 서울 날짜별 날씨(기상청 예보 캐시, SIDEFX 루프가 갱신)")
