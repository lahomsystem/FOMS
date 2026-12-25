"""휴대폰에서 지우고 되살리는 주소."""

from foms.areas.order_trash.service.mobile_delete import mobile_delete_order_response, mobile_restore_order_response
from foms.core.auth import login_required


@login_required
def mobile_delete_order(order_id: int):
    """모바일 주문 상세 단건 삭제(휴지통 이동). 정책 ORDER_SOFT_DELETE(MOBILE-DELETE-01)."""
    return mobile_delete_order_response(order_id)


@login_required
def mobile_restore_order(order_id: int):
    """모바일 삭제 직후 5초 되돌리기. 정책 ORDER_SOFT_DELETE(MOBILE-DELETE-01)."""
    return mobile_restore_order_response(order_id)
