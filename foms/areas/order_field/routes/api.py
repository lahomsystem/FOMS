"""목록 줄에서 칸 하나를 바로 고치는 주소."""

from foms.areas.order_field.service.field_update import update_order_field_response
from foms.core.auth import login_required
from foms.services.erp_display import clean_dict_like_name


@login_required
def update_order_field():
    """주문 필드 업데이트 (수도권 및 지방 대시보드용)."""

    return update_order_field_response(clean_dict_like_name=clean_dict_like_name)
