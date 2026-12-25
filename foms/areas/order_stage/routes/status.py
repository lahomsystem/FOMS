"""주문 단계를 바꾸는 주소(한 건 · 여러 건)."""

from foms.areas.order_stage.service.status import update_order_status_response
from foms.areas.order_stage.service.status_bulk import bulk_update_order_status_response
from foms.core.auth import login_required
from foms.services.erp_display import get_today_kst
from foms.web.auth import role_required


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def update_order_status():
    """수도권 대시보드에서 주문 상태 직접 변경."""
    return update_order_status_response(get_today_kst_func=get_today_kst)


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
def bulk_update_order_status():
    """다중 선택 주문 상태 변경."""
    return bulk_update_order_status_response(get_today_kst_func=get_today_kst)
