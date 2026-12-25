"""주문의 품목 줄을 읽는다 — DB 를 읽고 쓰는 곳."""

import json

from models import OrderAttachment

#: 실측 사진으로 보는 첨부 갈래.
_MEASUREMENT_CATEGORIES = ['measurement', 'measure_photo', 'photo']


def _document_dict(data):
    """문자열로 저장된 문서도 dict 로 풀어 낸다(풀 수 없으면 빈 dict)."""
    if not data:
        return {}
    if isinstance(data, dict):
        return data
    if isinstance(data, str):
        try:
            return json.loads(data)
        except Exception:  # noqa: BLE001 — 깨진 문서 한 건 때문에 화면이 멈추면 안 된다
            return {}
    return {}


def product_item_rows(order):
    """주문 문서의 품목을 화면에서 쓰는 줄 목록으로 옮긴다(사진 칸은 비워 둔다)."""
    s_data = _document_dict(order.structured_data)
    raw = s_data.get('items') or s_data.get('products') or s_data.get('product_items') or []
    if isinstance(raw, dict):
        raw = [raw]
    product_items = []
    for item_data in list(raw):
        if not isinstance(item_data, dict):
            continue
        item = dict(item_data)
        item['width'] = item.get('width') or item.get('spec_width') or ''
        item['depth'] = item.get('depth') or item.get('spec_depth') or ''
        item['height'] = item.get('height') or item.get('spec_height') or ''
        item['measurement_images'] = []
        product_items.append(item)
    return product_items


def _item_index_of(attachment):
    """첨부가 가리키는 품목 자리(숫자가 아니거나 음수면 ``None``)."""
    item_index_raw = getattr(attachment, 'item_index', None)
    try:
        item_index = int(item_index_raw) if item_index_raw is not None else None
    except (TypeError, ValueError):
        return None
    if item_index is not None and item_index < 0:
        return None
    return item_index


def add_measurement_photo(product_items, attachment):
    """첨부 사진을 가리키는 품목 줄에 단다(자리가 맞지 않으면 버린다)."""
    item_index = _item_index_of(attachment)
    photo = {
        'filename': attachment.filename,
        'view_url': f'/api/files/view/{attachment.storage_key}',
        'download_url': f'/api/files/download/{attachment.storage_key}',
        'key': attachment.storage_key,
        'item_index': item_index,
    }
    if item_index is not None and 0 <= item_index < len(product_items):
        product_items[item_index].setdefault('measurement_images', []).append(photo)


def measurement_attachments_for_orders(db, order_ids):
    """여러 주문의 실측 사진 첨부를 한 번에 읽는다(주문마다 새것부터)."""
    return db.query(OrderAttachment).filter(
        OrderAttachment.order_id.in_(order_ids),
        OrderAttachment.category.in_(_MEASUREMENT_CATEGORIES)
    ).order_by(OrderAttachment.order_id, OrderAttachment.created_at.desc()).all()


def build_product_items_for_order(db, order):
    """Build normalized product items for one order and map measurement attachments."""
    if not order:
        return []
    product_items = product_item_rows(order)

    order_id = getattr(order, 'id', None)
    if not order_id:
        return product_items

    for attachment in db.query(OrderAttachment).filter(
        OrderAttachment.order_id == order_id,
        OrderAttachment.category.in_(_MEASUREMENT_CATEGORIES)
    ).order_by(OrderAttachment.created_at.desc()).all():
        add_measurement_photo(product_items, attachment)

    return product_items
