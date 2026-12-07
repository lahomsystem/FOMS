"""생산 첫 화면 줄의 AS 표시 — AS 주문 줄에 'AS' 칩과 도면 칸(AS 도면 장수 · 없으면 AS 접수 내용)을 붙인다.

사장님 2026-12-07 "AS 는 별도로 표시해 줘 · 도면도 AS 도면을 보여 줘 · AS 도면이 없으면 AS 내용을 도면 자리에".
이미 읽은 주문 칸(structured_data)만 쓴다 — 쿼리 0. 영어 보기는 :func:`as_drawing_label` 을 같은 줄 값으로 다시 부른다.
"""
from __future__ import annotations

from typing import Any, Mapping

from foms.services.orders.as_drawing import as_drawing_files
from foms.services.orders.schedule_row_kind import is_as_status
from foms.services.production.lang import KO, t


def as_drawing_label(count: int, content: str, lang: str = KO) -> str:
    """AS 주문 도면 칸 글 — AS 도면 있음 'AS 도면 N장' · 없음+내용 'AS: 내용' · 둘 다 없음 'AS 도면 없음'."""
    if count:
        return t('AS 도면 {n}장', lang, n=count)
    if content:
        return f"AS: {content}"
    return t('AS 도면 없음', lang)


def as_row_fields(order: Any, sd: Mapping) -> dict[str, Any]:
    """AS 주문이면 줄에 붙일 칸 묶음, 아니면 ``{'is_as': False}``(일반 줄은 다른 칸이 없다).

    Args:
        order: 주문(``status`` 만 본다).
        sd: 이미 읽은 structured_data.

    Returns:
        ``is_as`` · ``as_drawing_count`` · ``as_content``(평문 전체) · ``drawing_label``.
    """
    if not is_as_status(order):
        return {'is_as': False}
    # 지연 import: 출고 표시 모듈이 무거워 읽기 모델 import 순환을 피한다.
    from foms.services.shipment_dashboard_display import shipment_as_content_text

    count = len(as_drawing_files(sd))
    content = shipment_as_content_text(sd if isinstance(sd, dict) else dict(sd or {})) if not count else ''
    return {'is_as': True, 'as_drawing_count': count, 'as_content': content,
            'drawing_label': as_drawing_label(count, content)}
