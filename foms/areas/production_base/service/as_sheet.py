"""생산 시트에 얹을 AS 주문의 내용 · 날짜 · 도면."""

from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.areas.production_base.service.as_shown_drawings import shown_as_drawings, team_as_files
from foms.areas.production_base.service.ship_dates import due_day
from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_content_text import as_factory_text
from foms.services.orders.schedule_row_kind import (
    SHIPMENT_OPEN_STAGE_CODES,
    as_hides_main_flow,
    is_as_status,
)
from foms.services.shipment_dashboard_helpers import (
    extract_all_construction_dates,
    extract_as_visit_dates,
)
from foms.services.shipment_read_model import as_row_days

_IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')


def as_sheet_fields(order: Any, sd: Mapping, office_atts: list | None = None) -> dict[str, Any]:
    """시트에 붙일 AS 값 — ``is_as`` · ``as_content`` · ``as_drawing_count``.

    ``office_atts`` 는 사무실이 올린 AS 도면 첨부다. AS 주문이 아니면 빈 값을 준다.
    """
    if not is_as_status(order):
        return {'is_as': False, 'as_content': '', 'as_drawing_count': 0}
    shown, atts = shown_as_drawings(sd, office_atts)
    content = as_factory_text(sd if isinstance(sd, dict) else dict(sd or {}))  # 첫 화면 AS 줄과 같은 글
    return {'is_as': True, 'as_content': content or '', 'as_drawing_count': len(atts) + len(team_as_files(shown))}


def _day(text: Any) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def as_sheet_day(order: Any, today: datetime.date) -> datetime.date | None:
    """시트의 시공일 자리에 쓸 AS 날. 생산 첫 화면의 AS 줄이 서는 날(``as_row_days``)과 같아야 한다.

    날이 여럿이면 :func:`ship_dates.due_day` 처럼 내일 이후 가장 가까운 날, 없으면 가장 늦은 날이다.
    AS 주문이 아니거나, AS 날이 없거나, 아직 안 끝난 본 시공일이 먼저면 None 이다.
    """
    if not is_as_status(order):
        return None
    builds = {str(d)[:10] for d in extract_all_construction_dates(order)}
    visits = set(as_row_days(order, builds | {str(d)[:10] for d in extract_as_visit_dates(order)}))
    if not visits:
        return None
    main = set() if as_hides_main_flow(order, SHIPMENT_OPEN_STAGE_CODES) else builds
    day = due_day(filter(None, map(_day, visits | main)), today)
    return day if day is not None and day.isoformat() in visits else None


def as_day_fields(day: datetime.date | None) -> dict[str, Any]:
    """:func:`as_sheet_day` 의 날로 출고 칸(``ship_fields``)을 덮을 값. 날이 없으면 빈 dict."""
    if day is None:
        return {}
    return {'ship_days': [day], 'ship_due': day, 'build_day': day, 'ship_mark': None, 'structured_data': {}}


def as_sheet_items(sd: Mapping, office_atts: list | None = None) -> list[dict[str, Any]]:
    """AS 도면 목록 — 시트 ``drawing_files`` 항목과 같은 모양에 ``as_no`` · ``cap`` · ``view_only`` 를 더한다.

    사무실이 올린 도면이 도면팀 차수보다 앞에 선다. ``no`` 는 AS 도면끼리 1부터 세는 번호다.
    """
    out: list[dict[str, Any]] = []
    shown, atts = shown_as_drawings(sd, office_atts)
    office = [{'key': a.storage_key, 'filename': a.filename, 'thumb_key': a.thumbnail_key, 'image': a.file_type == 'image'}
              for a in atts]
    for n, f in enumerate([*office, *team_as_files(shown)], 1):
        key = str(f.get('key') or '').strip()
        view = f"/api/files/view/{key}"
        small = f"/api/files/view/{f['thumb_key']}" if f.get('thumb_key') else view
        name = str(f.get('filename') or key.rsplit('/', 1)[-1] or 'AS 도면')
        out.append({
            'no': n, 'key': key,
            'kind': 'image' if f.get('image') or name.lower().endswith(_IMG_EXT) else 'file',
            'view': view, 'thumb': list_thumb_url(key) or small, 'download': f"/api/files/download/{key}",
            'label': name, 'title': '',
            'as_no': n, 'cap': f"AS {n}", 'view_only': True,
        })
    return out
