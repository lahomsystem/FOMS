"""단계를 건너뛰어 바꾸는 주소(한 건 · 여러 건)."""

from foms.areas.order_stage.service.override import bulk_stage_override_response, stage_override_response
from foms.core.auth import login_required


@login_required
def api_bulk_stage_override():
    """선택 주문 일괄 단계 역행·건너뛰기 (사유·confirm 필수). ADMIN/MANAGER만 성공."""
    return bulk_stage_override_response()


@login_required
def api_order_stage_override(order_id: int):
    """의도적 단계 역행·건너뛰기 (사유·confirm 필수). ADMIN/MANAGER만 성공."""
    return stage_override_response(order_id)
