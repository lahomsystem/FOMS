"""방문일을 요일과 함께, 며칠 남았는지와 함께 보이게 만든다."""

from __future__ import annotations

import datetime
from typing import Any

from foms.services.datetime_kst import parse_iso_date


def _as_visit_dday(as_visit_date: Any, today: datetime.date) -> int | None:
    """방문일(``YYYY-MM-DD``)까지 남은 날수. 날짜로 못 읽으면 None.

    Args:
        as_visit_date: AS 방문일 문자열(YYYY-MM-DD) 또는 None.
        today: 기준일(get_today_kst() 반환값, KST date).

    Returns:
        방문일까지 남은 일수(음수=지남). 방문일 미설정/파싱 실패면 None.
    """
    visit = parse_iso_date(as_visit_date)
    if visit is None:
        return None
    return (visit - today).days


_KO_WEEKDAYS = ("월", "화", "수", "목", "금", "토", "일")


def _md_dow(iso_date: Any) -> str:
    """'YYYY-MM-DD' → '09-11(목)'. 파싱 실패/None 이면 빈 문자열.

    칩이 요일을 함께 내는 이유: 영업 동선은 "며칠 뒤"가 아니라 "무슨 요일"로 잡힌다.

    Args:
        iso_date: 날짜 문자열(또는 None).

    Returns:
        'MM-DD(요일)' 문자열, 파싱 실패면 빈 문자열.
    """
    parsed = parse_iso_date(iso_date)
    if parsed is None:
        return ""
    return f"{parsed.month:02d}-{parsed.day:02d}({_KO_WEEKDAYS[parsed.weekday()]})"


def _ko_md_dow(parsed: datetime.date) -> str:
    """date → '9월 22일 (화)'(0 패딩 없음, 요일 한 글자)."""
    return f"{parsed.month}월 {parsed.day}일 ({_KO_WEEKDAYS[parsed.weekday()]})"


def _received_text(raw: Any, today: datetime.date) -> str:
    """접수일 글. 다른 해면 연도를 앞에, 오늘이면 ' · 오늘' 을 뒤에 붙인다. 날짜로 못 읽으면 원문."""
    received = parse_iso_date(raw)
    if received is None:
        return str(raw or "").strip()
    text = _ko_md_dow(received)
    if received.year != today.year:
        text = f"{received.year}년 {text}"
    return f"{text} · 오늘" if received == today else text


def _tile_texts(raw: Any, today: datetime.date) -> tuple[str, str]:
    """방문 · 완료 칸의 (날짜 글, 올해가 아닐 때만 적는 연도). 날짜로 못 읽으면 (원문, '')."""
    parsed = parse_iso_date(raw)
    if parsed is None:
        return str(raw or "").strip(), ""
    return _ko_md_dow(parsed), f"{parsed.year}년" if parsed.year != today.year else ""


def _visit_overdue_days(visit: Any, completed: Any, today: datetime.date) -> int:
    """방문일이 지났는데 완료일이 비었으면 지난 일수, 아니면 0."""
    parsed = parse_iso_date(visit)
    if parsed is None or parsed >= today or str(completed or "").strip():
        return 0
    return (today - parsed).days


def build_as_mobile_date_view(
    *, received: Any, visit: Any, completed: Any, today: datetime.date
) -> dict[str, Any]:
    """모바일 v2 AS 카드 날짜 표기(접수 한 줄 + 방문·완료 2단 타일)를 조립한다.

    좁은 폰에서도 잘리지 않게 줄인 글이다. 화면 스크립트(formatAsTileDate 등)도 저장 직후
    같은 규칙으로 글을 다시 쓴다 — 한쪽만 바꾸면 새로고침 전후 글자가 달라진다.

    Args:
        received: AS 접수일 문자열(YYYY-MM-DD) 또는 None.
        visit: AS 방문일 문자열 또는 None.
        completed: AS 완료일 문자열 또는 None.
        today: 기준일(get_today_kst() 반환값, KST date). date.today() 금지(CI 는 UTC).

    Returns:
        received_text: '9월 22일 (화)' / 다른 해면 '2025년 12월 3일 (수)' / 오늘이면
            ' · 오늘' 꼬리. 날짜로 못 읽으면 원문(빈 값이면 '').
        visit_text / completed_text: '10월 8일 (목)'(연도 없음). 못 읽으면 원문.
        visit_year_tag / completed_year_tag: 올해가 아니면 '2025년', 아니면 ''.
        visit_overdue_days: 방문일이 오늘보다 앞이고 완료일이 없으면 지난 일수, 아니면 0.
    """
    visit_text, visit_year_tag = _tile_texts(visit, today)
    completed_text, completed_year_tag = _tile_texts(completed, today)
    return {
        "received_text": _received_text(received, today),
        "visit_text": visit_text,
        "visit_year_tag": visit_year_tag,
        "completed_text": completed_text,
        "completed_year_tag": completed_year_tag,
        "visit_overdue_days": _visit_overdue_days(visit, completed, today),
    }
