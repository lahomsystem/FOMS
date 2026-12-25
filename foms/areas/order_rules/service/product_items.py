"""주문의 품목 줄을 읽는다."""

from collections import defaultdict

from foms.areas.order_rules.queries.product_items import (
    add_measurement_photo,
    measurement_attachments_for_orders,
    product_item_rows,
)


def build_product_items_for_orders(db, orders):
    """Batch-build product items for many orders while avoiding N+1 attachment queries."""
    if not orders:
        return

    order_ids = [order.id for order in orders if hasattr(order, 'id') and order.id]
    if not order_ids:
        for order in orders:
            order.product_items = []
        return

    for order in orders:
        order.product_items = product_item_rows(order)

    order_attachments = defaultdict(list)
    for attachment in measurement_attachments_for_orders(db, order_ids):
        order_attachments[attachment.order_id].append(attachment)

    for order in orders:
        if not hasattr(order, 'id') or order.id not in order_attachments:
            continue

        product_items = order.product_items
        for attachment in order_attachments[order.id]:
            add_measurement_photo(product_items, attachment)
