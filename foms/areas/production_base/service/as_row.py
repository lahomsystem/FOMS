"""생산 첫 화면의 AS 주문 줄에 붙일 값."""

from __future__ import annotations

from typing import Any, Mapping

from foms.areas.production_base.service.as_shown_drawings import shown_as_drawings, team_as_files
from foms.areas.production_base.service.lang import KO, t
from foms.services.orders.as_content_text import as_reception_text, without_money
from foms.services.orders.schedule_row_kind import is_as_status


def as_drawing_label(count: int, content: str, lang: str = KO) -> str:
    """AS 주문의 도면 칸 글 — 도면이 있으면 'AS 도면 N장', 내용만 있으면 'AS: 내용', 둘 다 없으면 'AS 도면 없음'."""
    if count:
        return t('AS 도면 {n}장', lang, n=count)
    if content:
        return f"AS: {content}"
    return t('AS 도면 없음', lang)


def as_row_fields(order: Any, sd: Mapping, office_atts: list | None = None) -> dict[str, Any]:
    """AS 주문 줄에 붙일 값. AS 주문이 아니면 ``{'is_as': False}``.

    ``office_atts`` 는 사무실이 이 주문에 올린 AS 도면 첨부다.
    """
    if not is_as_status(order):
        return {'is_as': False}
    shown, atts = shown_as_drawings(sd, office_atts)
    count = len(atts) + len(team_as_files(shown))
    # 접수 내용만 보인다. 메모에는 입금 · 금액 글이 섞여 있어 공장에 보이지 않는다
    content = without_money(as_reception_text(sd if isinstance(sd, dict) else dict(sd or {}))) if not count else ''
    return {'is_as': True, 'as_drawing_count': count, 'as_content': content,
            'drawing_label': as_drawing_label(count, content)}
