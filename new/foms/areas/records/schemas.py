"""주소에 적힌 거르기 조건과 쪽 번호를 읽는다."""

from __future__ import annotations

import datetime
from typing import TYPE_CHECKING, Any

from foms.core.clock import to_utc_naive

if TYPE_CHECKING:
    from werkzeug.datastructures import MultiDict

__all__ = ["file_access_filters", "page_number", "security_log_filters"]


def page_number(args: MultiDict[str, str]) -> int:
    """보려는 쪽. 적지 않았거나 숫자가 아니거나 1 보다 작으면 첫 쪽이다."""
    return max(args.get("page", 1, type=int) or 1, 1)


def security_log_filters(args: MultiDict[str, str]) -> dict[str, Any]:
    """보안 로그의 거르기 조건. 비워 둔 칸은 거르지 않는다."""
    return {
        **_texts(args, "search", "action", "target_type", "changed_field", "changed_value"),
        **_numbers(args, "target_id", "user_id"),
        **_period(args),
        "include_denied": bool(args.get("include_denied")),
    }


def file_access_filters(args: MultiDict[str, str]) -> dict[str, Any]:
    """파일 열람 기록의 거르기 조건. 비워 둔 칸은 거르지 않는다."""
    return {
        **_texts(args, "action", "storage_key"),
        **_numbers(args, "user_id", "order_id"),
        **_period(args),
        "include_legacy": bool(args.get("include_legacy")),
    }


def _texts(args: MultiDict[str, str], *names: str) -> dict[str, str]:
    return {name: (args.get(name) or "").strip() for name in names}


def _numbers(args: MultiDict[str, str], *names: str) -> dict[str, int | None]:
    return {name: args.get(name, type=int) for name in names}


def _period(args: MultiDict[str, str]) -> dict[str, Any]:
    """화면에 다시 채울 날짜 글자와, DB 와 견줄 시각을 함께 준다."""
    days = _texts(args, "date_from", "date_to")
    return {
        **days,
        "timestamp_from": _kst_date_bound_utc(days["date_from"], next_day=False),
        "timestamp_to": _kst_date_bound_utc(days["date_to"], next_day=True),
    }


def _kst_date_bound_utc(raw: str, *, next_day: bool) -> datetime.datetime | None:
    """한국 날짜(``YYYY-MM-DD``)가 시작하는 때를 DB 에 적힌 시각(UTC, 시간대 표시 없음)으로 바꾼다.

    기록 시각은 UTC 로 저장돼 있어 한국 날짜와 그대로 견주면 9시간이 밀린다.
    끝나는 날은 ``next_day`` 로 다음 날 0시를 얻어 그보다 이른 것까지 담아야 그날 하루가 다 들어온다.

    Returns:
        비었거나 날짜가 아니면 None. 그러면 거르지 않는다.
    """
    if not raw:
        return None
    try:
        day = datetime.date.fromisoformat(raw)
    except ValueError:
        return None
    if next_day:
        day += datetime.timedelta(days=1)
    return to_utc_naive(f"{day.isoformat()}T00:00:00+09:00")
