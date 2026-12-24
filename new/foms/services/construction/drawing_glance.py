"""시공 화면 도면 칸 한 줄 — ``최종 도면 3장 · 12/15`` · ``도면 바뀜 · 12/15`` · ``최종 도면 없음``.

기사님 첫 화면 줄 · 상세(작업 화면) · 폰 카드가 같은 글을 쓴다. 쿼리 0 — 이미 읽은 주문 JSON 만 본다.

* 장 수 = 확정 도면 목록(:func:`~foms.services.drawing_confirm_cleanup.resolve_final_drawing_files`) 가운데 도면 파일인 것
  (시공 카드 도면 미리보기와 같은 거름 — ``construction_dashboard_display._is_drawing_file_entry``).
* 날짜 = 도면 이력(``drawing_transfer_history``)의 마지막 전달 시각을 한국 날짜 ``M/D`` 로.
* 바로 반영 = 생산 '바뀐 것'과 같은 판정(:func:`~foms.services.production_change_alerts.is_hotfix_transfer`) —
  도면팀이 생산 · 시공 단계에서 영업 확인 없이 바로 바꾼 도면. 한국 날짜로 :data:`HOTFIX_RECENT_DAYS` 일 안(오늘 포함)이면
  ``도면 바뀜 · M/D`` 로 바꿔 보인다(생산 '불량' · 묘비 탭과 같은 14일).
"""
from __future__ import annotations

import datetime
from typing import Any

from foms.services.construction_dashboard_display import _is_drawing_file_entry
from foms.services.datetime_kst import format_datetime_kst, get_today_kst
from foms.services.drawing_confirm_cleanup import resolve_final_drawing_files
from foms.services.production.change_entry_time import parse_entry_time
from foms.services.production.defect_board import WINDOW_DAYS
from foms.services.production_change_alerts import is_hotfix_transfer

__all__ = ["HOTFIX_RECENT_DAYS", "drawing_glance"]

#: 바로 반영을 '최근 바뀜'으로 보이는 날 수(오늘 포함).
HOTFIX_RECENT_DAYS = WINDOW_DAYS


def _kst_date(ts: datetime.datetime | None) -> datetime.date | None:
    """도면 이력 시각(naive UTC) → 한국 날짜."""
    text = format_datetime_kst(ts, "%Y-%m-%d") if ts is not None else None
    return datetime.date.fromisoformat(text) if text else None


def _md(day: datetime.date | None) -> str:
    return f"{day.month}/{day.day}" if day else ""


def drawing_glance(sd: Any, *, today: datetime.date | None = None) -> dict[str, Any]:
    """도면 칸 값.

    Args:
        sd: 주문 ``structured_data``(읽기만).
        today: 시험용 한국 오늘(기본 ``get_today_kst()``).

    Returns:
        ``{'text', 'missing', 'changed', 'count', 'date'}`` — ``changed`` 는 최근 바로 반영이 있을 때 참,
        ``date`` 는 ``M/D``(모르면 '').
    """
    data = sd if isinstance(sd, dict) else {}
    count = sum(1 for f in resolve_final_drawing_files(data) if _is_drawing_file_entry(f))
    hist = data.get("drawing_transfer_history")
    transfers = [e for e in (hist if isinstance(hist, list) else [])
                 if isinstance(e, dict) and str(e.get("action") or "").strip().upper() == "TRANSFER"]
    times = [t for t in (parse_entry_time(e) for e in transfers) if t is not None]
    last = _kst_date(max(times)) if times else _kst_date(parse_entry_time(data.get("last_drawing_transfer")))
    hotfix_times = [t for t in (parse_entry_time(e) for e in transfers if is_hotfix_transfer(e)) if t is not None]
    hotfix_day = _kst_date(max(hotfix_times)) if hotfix_times else None
    base = today or get_today_kst()
    changed = bool(count and hotfix_day and 0 <= (base - hotfix_day).days < HOTFIX_RECENT_DAYS)
    if not count:
        if last:
            # 확정 목록이 빈 옛 주문(전달 기록만 있음) — 빨간 '없음'으로 겁주지 않는다. 도면 단추가 첨부까지 보여 준다.
            date = _md(last)
            return {"text": f"도면 있음 · {date}", "missing": False, "changed": False, "count": 0, "date": date}
        return {"text": "최종 도면 없음", "missing": True, "changed": False, "count": 0, "date": ""}
    if changed:
        return {"text": f"도면 바뀜 · {_md(hotfix_day)}", "missing": False, "changed": True, "count": count,
                "date": _md(hotfix_day)}
    date = _md(last)
    return {"text": f"최종 도면 {count}장" + (f" · {date}" if date else ""), "missing": False, "changed": False,
            "count": count, "date": date}
