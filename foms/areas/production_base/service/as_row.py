"""as_row.py 에서 옮겨 온 것. 설명을 한 줄로 고쳐 적는다."""

from __future__ import annotations

from typing import Any, Mapping

from foms.areas.production_base.service.lang import KO, t
from foms.services.orders.as_content_text import as_reception_text, without_money
from foms.services.orders.as_drawing import as_drawing_files
from foms.services.orders.schedule_row_kind import is_as_status


def as_drawing_label(count: int, content: str, lang: str = KO) -> str:
    """AS 주문 도면 칸 글 — AS 도면 있음 'AS 도면 N장' · 없음+내용 'AS: 내용' · 둘 다 없음 'AS 도면 없음'."""
    if count:
        return t('AS 도면 {n}장', lang, n=count)
    if content:
        return f"AS: {content}"
    return t('AS 도면 없음', lang)


def as_row_fields(order: Any, sd: Mapping, office_atts: list | None = None) -> dict[str, Any]:
    """AS 주문이면 줄에 붙일 칸 묶음, 아니면 ``{'is_as': False}``(일반 줄은 다른 칸이 없다).

    Args:
        order: 주문(``status`` 만 본다).
        sd: 이미 읽은 structured_data.
        office_atts: 이 주문에 사무실이 올린 AS 도면 첨부.

    Returns:
        ``is_as`` · ``as_drawing_count`` · ``as_content``(평문 전체) · ``drawing_label``.
    """
    if not is_as_status(order):
        return {'is_as': False}
    count = len(office_atts or []) + len(as_drawing_files(sd))
    # 접수 내용 — 메모는 입금 · 금액 글이 섞여 공장에 안 보인다(12-22 시안 ①)
    content = without_money(as_reception_text(sd if isinstance(sd, dict) else dict(sd or {}))) if not count else ''
    return {'is_as': True, 'as_drawing_count': count, 'as_content': content,
            'drawing_label': as_drawing_label(count, content)}
