"""기록마다 붙은 사진을 찾는다."""

from foms.core.files import file_view_url as build_file_view_url
from foms.services.attachment_sort import attachment_sort_key
from models import OrderAttachment


def _as_attachments_by_log_id(db, order_id: int) -> dict:
    """AS 첨부를 as_log 항목 id 로 묶어 돌려준다 (AS-FRESH-01 T4).

    회차 차트가 기록 줄마다 썸네일을 그리려면 항목별 첨부가 필요한데, 항목마다 조회하면
    N+1 이다. 주문 단위 **1쿼리**로 읽어 메모리에서 묶는다(hot path 규칙).
    결합되지 않은 첨부(as_log_id NULL, T1 이전 업로드)는 기존 첨부 모달 소관이라 제외한다.

    Args: db 세션, order_id 대상 주문 PK.
    Returns:
        ``{as_log_id: [{id, filename, is_image, as_kind, view_url, thumb_url}, ...]}`` (as_kind 'drawing' = AS 도면, None = 사진).
    """

    rows = (
        db.query(OrderAttachment)
        .filter(
            OrderAttachment.order_id == order_id,
            OrderAttachment.category == 'as',
            OrderAttachment.as_log_id.isnot(None),
        )
        .all()
    )
    rows.sort(key=attachment_sort_key)
    grouped: dict = {}
    for att in rows:
        if not att.storage_key:
            continue
        grouped.setdefault(str(att.as_log_id), []).append({
            'id': att.id,
            'filename': att.filename or 'file',
            'is_image': (att.file_type or 'image') == 'image',
            'as_kind': att.as_kind,
            'view_url': build_file_view_url(att.storage_key),
            'thumb_url': build_file_view_url(att.thumbnail_key or att.storage_key),
        })
    return grouped
