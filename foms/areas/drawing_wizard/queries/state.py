"""도면 마법사에 쓸 자료를 DB 에서 읽는다."""

from foms.services.erp_product_items import build_product_items_for_order
from foms.services.files.list_thumb import list_thumb_url
from models import OrderAttachment

# 실측 사진 사이드 참조 — 첨부 category(주문 상세 실측 이미지와 동일 3종)
_MEASURE_PHOTO_CATEGORIES = ('measurement', 'measure_photo', 'photo')


def _build_measure_photos(db, order) -> list[dict]:
    """실측 사진 사이드 참조 소스 [{key, filename, item_index, thumb_url}] 를 구성한다.

    주문 실측 첨부(``measurement``/``measure_photo``/``photo``)를 최신순으로 모아,
    ``item_index`` 가 제품 범위를 벗어나거나 음수·None 이면 공통(``item_index=None``)으로
    정규화한다(주문 상세의 common_measure_photos 규칙과 동일). ``thumb_url`` 은 64px 칸 · V2 점수 매기기(48px
    캔버스)용 작은 그림 — 원본이 그림이면 320px 작은 그림 길(SPEC 2026-11-19, 흰 바탕 · 회전 반영 · 30일 캐시),
    아니면 지금처럼 ``thumbnail_key`` 우선(없으면 ``storage_key``)의 ``/api/files/view/`` 경로다. 눌러 넣기는
    ``key`` 로 원본을 복사한다(``import-attachment``). 실측 원본은 읽기만 하며 변경하지 않는다.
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
