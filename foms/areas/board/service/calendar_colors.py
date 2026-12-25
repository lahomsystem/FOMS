"""달력 금액 색 설정을 다듬고 금액에 맞는 색을 고른다."""

from __future__ import annotations

import copy
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.board.queries.calendar_colors import _row
from foms.areas.board.schemas.calendar_colors import (
    CALENDAR_COLORS_KEY,
    CalendarColorsConflict,
    CalendarColorsError,
    DEFAULT_COLORS,
    MAX_MAN,
)
from models import SystemSetting


def _threshold(value: Any) -> tuple[Optional[int], str]:
    """기준 한 칸 → (만 원 정수 또는 None(빈 칸), 오류 문장). 오류가 없으면 빈 문자열."""
    if value is None or (isinstance(value, str) and not value.strip()):
        return None, ""
    text = str(value).replace(",", "").strip()
    if isinstance(value, bool) or not text.isdigit():
        return None, "기준은 0 이상의 숫자로 넣어 주세요."
    number = int(text)
    if number > MAX_MAN:
        return None, f"기준은 0~{MAX_MAN:,}만 원 사이로 넣어 주세요."
    return number, ""


def _clean(value: Any) -> tuple[Optional[dict[str, Any]], str]:
    """정규화 본체 — 예외 없이 (값, 오류 문장)을 돌려준다(읽기 경로가 오류를 삼키지 않게)."""
    if not isinstance(value, dict):
        return None, "저장할 기준이 없습니다."
    yellow, err_y = _threshold(value.get("yellow_from"))
    pink, err_p = _threshold(value.get("pink_from"))
    if err_y or err_p:
        return None, err_y or err_p
    if yellow is not None and pink is not None and pink <= yellow:
        return None, "분홍 기준은 노랑 기준보다 커야 해요."
    return {"enabled": bool(value.get("enabled", True)), "yellow_from": yellow, "pink_from": pink}, ""


def sanitize_colors(value: Any) -> dict[str, Any]:
    """신뢰할 수 없는 입력을 저장 모양으로 정규화한다.

    Args:
        value: ``{"enabled", "yellow_from", "pink_from"}`` 기대.

    Returns:
        정규화된 dict.

    Raises:
        CalendarColorsError: 숫자가 아니거나 범위 밖, 또는 분홍 기준이 노랑 기준 이하일 때.
    """
    cleaned, error = _clean(value)
    if cleaned is None:
        raise CalendarColorsError(error)
    return cleaned


def load_colors(session: Session) -> dict[str, Any]:
    """지금 쓰는 기준 — **저장된 것이 없거나 깨졌으면 기본값**.

    기본값을 DB 에 미리 심지 않는다(반품 거부 상용구와 같은 이유: 손대지 않은 상태와
    끈 상태를 구분하려면 '행 없음'이 기본값이어야 한다).
    """
    row = _row(session)
    # 저장 경로가 검증하므로 깨진 값은 손으로 넣은 것뿐 — 그때는 기본값으로 그린다.
    cleaned, _error = _clean(row.setting_value) if row is not None else (None, "")
    return cleaned if cleaned is not None else dict(DEFAULT_COLORS)


def colors_version(session: Session) -> int:
    """낙관적 잠금 버전(저장 행이 없으면 0 — 화면이 그 값을 그대로 되보낸다)."""
    row = _row(session)
    return int(getattr(row, "version", 0) or 0) if row is not None else 0


def save_colors(session: Session, *, value: Any, if_match_version: Optional[int]) -> dict[str, Any]:
    """기준을 통째로 저장한다 (커밋은 호출자가 소유한다).

    Args:
        session: DB 세션.
        value: 저장할 기준(정규화 전).
        if_match_version: 화면이 읽은 버전. 지금 값과 다르면 저장하지 않는다(None 도 거부 —
            버전 없이 쓰면 다른 사람이 막 바꾼 값을 조용히 덮는다).

    Returns:
        ``{"colors": {...}, "version": int}``.

    Raises:
        CalendarColorsError: 입력 오류.
        CalendarColorsConflict: 버전 불일치.
    """
    cleaned = sanitize_colors(value)
    row = _row(session, for_update=True)
    current = int(getattr(row, "version", 0) or 0) if row is not None else 0
    if if_match_version is None or int(if_match_version) != current:
        raise CalendarColorsConflict(
            "다른 사람이 먼저 바꿨어요. 새로 불러올게요.", current_version=current)

    if row is None:
        row = SystemSetting(
            setting_key=CALENDAR_COLORS_KEY,
            setting_value=copy.deepcopy(cleaned),
            description="모바일 홈 달력 시공 금액별 칸 색 기준(전역 공유, 관리자·팀장 수정)",
            version=1,
        )
        session.add(row)
        next_version = 1
    else:
        # JSONB 는 통째로 갈아 끼우고 flag_modified 를 붙인다(프로젝트 규약).
        row.setting_value = copy.deepcopy(cleaned)
        flag_modified(row, "setting_value")
        next_version = current + 1
        row.version = next_version
    session.flush()
    return {"colors": cleaned, "version": next_version}


def tone_for(amount_won: int | None, colors: dict[str, Any]) -> str:
    """그날 시공 출고가 합(원) → 칸 색 ``"pink"|"yellow"|""``. 분홍 우선, 꺼져 있으면 빈 문자열."""
    if not colors.get("enabled") or not amount_won:
        return ""
    man = int(round(amount_won / 10000))  # 칸에 보이는 금액(만 원 반올림)과 같은 값으로 비교
    pink, yellow = colors.get("pink_from"), colors.get("yellow_from")
    if pink is not None and man >= pink:
        return "pink"
    if yellow is not None and man >= yellow:
        return "yellow"
    return ""
