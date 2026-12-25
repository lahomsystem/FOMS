"""도면 마법사 화면의 규칙."""

from typing import Any

from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from models import Order


def _save_send_config(current_user: Any, order: Order) -> dict:
    """[저장] 창이 칸을 잠그고 숨기는 데 쓰는 값. 화면에 보여 주려는 것이고, 권한은 저장하고 보낼 때 다시 검사한다.

    ``can_set_factory`` 는 장마다 공장을 정할 수 있는지다. 도면팀과 관리자가 된다.
    """
    return {
        'user_id': int(getattr(current_user, 'id', 0) or 0),
        # 도면을 보내는 주소와 같은 규칙으로 정한다. 생산 · 시공 단계와 고객컨펌 단계의 최종 도면은 도면팀 누구나 보낸다.
        'can_transfer': bool(current_user and can_send_drawing(current_user, order)),
        'hotfix_stage': bool(is_drawing_hotfix_stage(order)),
        'is_partner': bool(getattr(order, 'partner_org_id', None)),
        'can_set_factory': bool(current_user and can_set_sheet_factory(current_user)),
    }
