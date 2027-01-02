"""생산 작업 시트의 AS 도면 장 — AS 주문이면 AS 도면을 도면 목록 맨 앞에 세운다(사장님 2026-12-07).

AS 도면은 보기만 한다(펜 · 메모 없음 → ``view_only``). 처음 도면 항목은 한 글자도 바꾸지 않고, 장 수(공정 분모) ·
수정 제작 고르기 · 진행률은 계속 처음 도면 기준이다. 확인 전 AS 도면도 공장에 보여 준다(사장님 결정).
AS 도면은 두 곳에 있다 — 사무실이 올린 첨부(``as_visit_drawings.office_as_drawings``, 부른 쪽이 읽어 넘긴다)와 도면팀 차수(structured_data).
사무실 것이 먼저다(첫 화면 AS 줄 · 폰 시공 탭과 같은 차례 — 12-22 정인숙 #6640: 첫 화면에는 있는데 시트에만 없었다). 여기서는 쿼리 0.
"""
from __future__ import annotations

import datetime
from typing import Any, Mapping

from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_content_text import as_factory_text
from foms.services.orders.schedule_row_kind import SHIPMENT_OPEN_STAGE_CODES, as_hides_main_flow, is_as_status
from foms.services.production.as_shown_drawings import shown_as_drawings, team_as_files
from foms.services.production.ship_dates import due_day
from foms.services.shipment_dashboard_helpers import extract_all_construction_dates, extract_as_visit_dates
from foms.services.shipment_read_model import as_row_days

_IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')


def as_sheet_fields(order: Any, sd: Mapping, office_atts: list | None = None) -> dict[str, Any]:
    """시트 dict 에 붙일 AS 칸 — ``is_as`` · ``as_content`` · ``as_drawing_count``.

    Args:
        order: 주문(``status`` 만 본다).
        sd: 이미 읽은 structured_data.
        office_atts: 사무실이 올린 AS 도면 첨부.

    Returns:
        AS 주문이 아니면 ``{'is_as': False, 'as_content': '', 'as_drawing_count': 0}``.
    """
    if not is_as_status(order):
        return {'is_as': False, 'as_content': '', 'as_drawing_count': 0}
    shown, atts = shown_as_drawings(sd, office_atts)
    content = as_factory_text(sd if isinstance(sd, dict) else dict(sd or {}))  # 첫 화면 AS 줄 사유와 같은 글 — 접수 내용, 비었으면 돈 글 뺀 메모(12-22)
    return {'is_as': True, 'as_content': content or '', 'as_drawing_count': len(atts) + len(team_as_files(shown))}


def _day(text: Any) -> datetime.date | None:
    try:
        return datetime.date.fromisoformat(str(text)[:10])
    except ValueError:
        return None


def as_sheet_day(order: Any, today: datetime.date) -> datetime.date | None:
    """시트의 시공일 자리에 쓸 AS 날 — 생산 첫 화면 AS 줄이 서는 날(``as_row_days``)과 같다.

    첫 화면은 '시공 내일 12/23'인데 시트는 '시공 미정'이던 것을 맞춘다(사장님 2026-12-22 "첫 화면과 똑같이 맞추기" · #6640).
    날이 여럿이면 일반 주문과 같은 :func:`ship_dates.due_day` — 내일 이후 가장 가까운 날, 없으면 가장 늦은 날.

    Args:
        order: 주문(일정 줄 ``schedule_dates`` 를 읽는다 — AS 주문만 쿼리 +1).
        today: KST 오늘.

    Returns:
        AS 날. AS 주문이 아니거나, AS 날이 없거나, 아직 안 끝난 본 시공일이 먼저면 ``None``(지금 글 그대로).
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
    """:func:`as_sheet_day` 의 날을 출고 칸(``ship_fields``) 위에 덮을 값 — 첫 화면 AS 줄과 같은 칸. 날이 없으면 빈 dict."""
    if day is None:
        return {}
    return {'ship_days': [day], 'ship_due': day, 'build_day': day, 'ship_mark': None, 'structured_data': {}}


def as_sheet_items(sd: Mapping, office_atts: list | None = None) -> list[dict[str, Any]]:
    """AS 도면 장들 — 시트 ``drawing_files`` 항목과 같은 모양 + ``as_no`` · ``cap`` · ``view_only``.

    Args:
        sd: 이미 읽은 structured_data.
        office_atts: 사무실이 올린 AS 도면 첨부 — 도면팀 차수보다 앞에 선다.

    Returns:
        AS 장 목록(없으면 빈 목록). ``no`` 는 AS 번호(1부터)이고 처음 도면 번호와 따로 센다.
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
