"""도면 마법사에 쓸 자료를 DB 에서 읽는다."""

from foms.services.erp_product_items import build_product_items_for_order
from foms.services.files.list_thumb import list_thumb_url
from models import OrderAttachment

# 실측 사진으로 치는 첨부 종류. 주문 상세의 실측 사진과 같은 세 가지다.
_MEASURE_PHOTO_CATEGORIES = ('measurement', 'measure_photo', 'photo')


def reload_order(db, order) -> None:
    """잠근 주문을 DB 에서 다시 읽는다. 잠그기를 기다리는 사이 남이 저장한 것까지 보려고 부른다."""
    db.refresh(order)


def _build_measure_photos(db, order) -> list[dict]:
    """마법사 옆에 띄울 실측 사진 [{key, filename, item_index, thumb_url}] 을 새것부터 준다.

    ``item_index`` 가 없거나 제품 수를 벗어나면 어느 제품의 것도 아닌 공통 사진(``None``)으로 친다. 주문
    상세도 같은 규칙이다. ``thumb_url`` 은 작은 칸에 보일 그림이다. 원본이 그림이면 320px 로 줄인 그림의
    주소이고, 아니면 ``thumbnail_key``(없으면 ``storage_key``)를 여는 주소다. 도면에 넣을 때는 ``key`` 로
    원본을 복사하므로 실측 원본은 바뀌지 않는다.
    """
    order_id = getattr(order, 'id', None)
    if not order_id:
        return []
    product_count = len(build_product_items_for_order(db, order))
    photos = []
    for att in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(list(_MEASURE_PHOTO_CATEGORIES)),
    ).order_by(OrderAttachment.created_at.desc()).all():
        raw_index = getattr(att, 'item_index', None)
        try:
            item_index = int(raw_index) if raw_index is not None else None
        except (TypeError, ValueError):
            item_index = None
        if item_index is not None and not (0 <= item_index < product_count):
            item_index = None
        thumb_source = att.thumbnail_key or att.storage_key
        photos.append({
            'key': att.storage_key,
            'filename': att.filename,
            'item_index': item_index,
            'thumb_url': list_thumb_url(att.storage_key) or f'/api/files/view/{thumb_source}',
        })
    return photos
