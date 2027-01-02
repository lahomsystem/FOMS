"""생산 첫 화면 줄의 AS 표시 — AS 주문 줄에 'AS' 칩과 도면 칸(AS 도면 장수 · 없으면 AS 접수 내용)을 붙인다.

사장님 2026-12-07 "AS 는 별도로 표시해 줘 · 도면도 AS 도면을 보여 줘 · AS 도면이 없으면 AS 내용을 도면 자리에".
AS 도면 = 사무실이 올린 첨부(부른 쪽이 모아 읽어 넘긴다) + 도면팀 차수(structured_data). 여기서는 쿼리 0. 영어 보기는 :func:`as_drawing_label` 을 같은 줄 값으로 다시 부른다.
"""
from __future__ import annotations

from typing import Any, Mapping

from foms.services.orders.as_content_text import as_reception_text, without_money
from foms.services.orders.schedule_row_kind import is_as_status
from foms.services.production.as_shown_drawings import shown_as_drawings, team_as_files
from foms.services.production.lang import KO, t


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
    shown, atts = shown_as_drawings(sd, office_atts)
    count = len(atts) + len(team_as_files(shown))
    # 접수 내용 — 메모는 입금 · 금액 글이 섞여 공장에 안 보인다(12-22 시안 ①)
    content = without_money(as_reception_text(sd if isinstance(sd, dict) else dict(sd or {}))) if not count else ''
    return {'is_as': True, 'as_drawing_count': count, 'as_content': content,
            'drawing_label': as_drawing_label(count, content)}
