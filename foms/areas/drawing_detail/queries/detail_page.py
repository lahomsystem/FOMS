"""도면 작업판에 쓸 자료를 DB 에서 읽는다."""

from models import OrderAttachment


def _common_measure_photos(db, order_id, product_items):
    """도면 상세 전용: 공통 실측 이미지(항목에 매핑되지 않은 첨부) 수집 — 쿼리 1번."""
    common_measure_photos = []
    for att in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(['measurement', 'measure_photo', 'photo'])
    ).order_by(OrderAttachment.created_at.desc()).all():
        item_index_raw = getattr(att, 'item_index', None)
        try:
            item_index = int(item_index_raw) if item_index_raw is not None else None
            if item_index is not None and item_index < 0:
                item_index = None
        except (TypeError, ValueError):
            item_index = None
        if item_index is None or item_index < 0 or item_index >= len(product_items):
            common_measure_photos.append({
                'filename': att.filename,
                'view_url': f'/api/files/view/{att.storage_key}',
                'download_url': f'/api/files/download/{att.storage_key}',
                'key': att.storage_key,
                'item_index': item_index,
            })
    return common_measure_photos
