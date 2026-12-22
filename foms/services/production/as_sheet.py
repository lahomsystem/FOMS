"""생산 작업 시트의 AS 도면 장 — AS 주문이면 AS 도면을 도면 목록 맨 앞에 세운다(사장님 2026-12-07).

AS 도면은 보기만 한다(펜 · 메모 없음 → ``view_only``). 처음 도면 항목은 한 글자도 바꾸지 않고, 장 수(공정 분모) ·
수정 제작 고르기 · 진행률은 계속 처음 도면 기준이다. 확인 전 AS 도면도 공장에 보여 준다(사장님 결정).
이미 읽은 주문 칸(structured_data)만 쓴다 — 쿼리 0.
"""
from __future__ import annotations

from typing import Any, Mapping

from foms.services.files.list_thumb import list_thumb_url
from foms.services.orders.as_content_text import as_reception_text
from foms.services.orders.as_drawing import as_drawing_files
from foms.services.orders.schedule_row_kind import is_as_status

_IMG_EXT = ('.png', '.jpg', '.jpeg', '.webp', '.gif', '.bmp')


def as_sheet_fields(order: Any, sd: Mapping) -> dict[str, Any]:
    """시트 dict 에 붙일 AS 칸 — ``is_as`` · ``as_content`` · ``as_drawing_count``.

    Args:
        order: 주문(``status`` 만 본다).
        sd: 이미 읽은 structured_data.

    Returns:
        AS 주문이 아니면 ``{'is_as': False, 'as_content': '', 'as_drawing_count': 0}``.
    """
    if not is_as_status(order):
        return {'is_as': False, 'as_content': '', 'as_drawing_count': 0}
    content = as_reception_text(sd if isinstance(sd, dict) else dict(sd or {}))  # 접수 내용 — 메모는 입금 · 금액 글이 섞여 공장에 안 보인다(12-22 시안 ①)
    return {'is_as': True, 'as_content': content or '', 'as_drawing_count': len(as_drawing_files(sd))}


def as_sheet_items(sd: Mapping) -> list[dict[str, Any]]:
    """AS 도면 장들 — 시트 ``drawing_files`` 항목과 같은 모양 + ``as_no`` · ``cap`` · ``view_only``.

    Args:
        sd: 이미 읽은 structured_data.

    Returns:
        AS 장 목록(없으면 빈 목록). ``no`` 는 AS 번호(1부터)이고 처음 도면 번호와 따로 센다.
    """
    out: list[dict[str, Any]] = []
    for n, f in enumerate(as_drawing_files(sd), 1):
        key = str(f.get('key') or '').strip()
        view = f"/api/files/view/{key}"
        name = str(f.get('filename') or key.rsplit('/', 1)[-1] or 'AS 도면')
        out.append({
            'no': n, 'key': key,
            'kind': 'image' if name.lower().endswith(_IMG_EXT) else 'file',
            'view': view, 'thumb': list_thumb_url(key) or view, 'download': f"/api/files/download/{key}",
            'label': name, 'title': '',
            'as_no': n, 'cap': f"AS {n}", 'view_only': True,
        })
    return out
