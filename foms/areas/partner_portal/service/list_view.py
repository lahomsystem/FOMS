"""협력사 주문 목록의 줄 세우기와 꾸미기."""

from __future__ import annotations

import datetime
import re
from typing import Any

from foms.areas.partner_portal.queries.list_view import _drawing_times

SORTS = (("date", "시공일"), ("drawing", "도면 나온 순"), ("recent", "최근 등록 순"))
DEFAULT_SORT = "date"
SOON_DAYS = 5
_DOW = "월화수목금토일"
_DATE_RE = re.compile(r"^(\d{4})-(\d{2})-(\d{2})")


def pick_sort(value: Any) -> str:
    """요청 인자 → 정렬 키(모르는 값은 기본)."""
    value = str(value or "").strip()
    return value if value in dict(SORTS) else DEFAULT_SORT


def _date(text: Any) -> datetime.date | None:
    m = _DATE_RE.match(str(text or "").strip())
    if not m:
        return None
    try:
        return datetime.date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def date_cell(day: datetime.date | None, requested: bool, today: datetime.date) -> dict[str, Any]:
    """줄 왼쪽 날짜 칸. 지난 날은 D+몇, 5일 안은 soon(빨강), 희망은 req(주황)."""
    if day is None:
        return {"none": True}
    gap = (day - today).days
    return {
        "none": False, "md": f"{day.month}/{day.day:02d}", "dw": _DOW[day.weekday()],
        "dd": "오늘" if gap == 0 else (f"D-{gap}" if gap > 0 else f"D+{-gap}"),
        "req": requested, "soon": not requested and 0 <= gap <= SOON_DAYS,
    }


def decorate_rows(db, rows: list[dict[str, Any]], today: datetime.date) -> None:
    """줄마다 날짜 칸 · 정렬 값 · 도면 전달 시각을 채운다(그 자리에서 고친다)."""
    times = _drawing_times(db, [row["id"] for row in rows])
    for row in rows:
        ours = _date(row.get("construction_date"))
        wish = None if ours else _date(row.get("requested_construction"))
        row["sort_day"] = ours or wish
        row["date_cell"] = date_cell(ours or wish, ours is None and wish is not None, today)
        row["drawing_at"] = times.get(row["id"], "")


def sort_rows(rows: list[dict[str, Any]], sort: str) -> list[dict[str, Any]]:
    """정렬. 내 차례는 늘 위(그 안에서도 같은 정렬). 날짜 · 도면이 없는 줄은 아래(번호 큰 순)."""
    if sort == "date":
        key = lambda r: (not r["turn"], r["sort_day"] is None, r["sort_day"] or datetime.date.max, -r["id"])  # noqa: E731 — 차례 기준을 갈래마다 한 줄로 둔다
    elif sort == "drawing":
        key = lambda r: (not r["turn"], not r["drawing_at"], _neg(r["drawing_at"]), -r["id"])  # noqa: E731 — 차례 기준을 갈래마다 한 줄로 둔다
    else:
        key = lambda r: (not r["turn"], -r["id"])  # noqa: E731 — 차례 기준을 갈래마다 한 줄로 둔다
    return sorted(rows, key=key)


def _neg(text: str) -> tuple[int, ...]:
    """문자열 시각을 내림차순 정렬 키로(글자마다 음수)."""
    return tuple(-ord(c) for c in text)
