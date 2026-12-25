"""도면 마법사 화면의 규칙."""

from typing import Any

from foms.areas.drawing_base.service.transfer import is_drawing_hotfix_stage
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.services.orders.erp_policy_permissions import can_set_sheet_factory
from models import Order


def _save_send_config(current_user: Any, order: Order) -> dict:
    """[저장] 창(save-send.js)이 칸을 잠그고 숨기는 데 쓰는 값 — 화면 표시용이다. 전달·PUSH 권한은 서버가 다시 검사한다.

    설계서 ``docs/specs/2026-11-05-wizard-save-send-options_SPEC.md`` §5. ``can_set_factory`` = 장의 공장 지정 권한(도면팀 누구나
    + 관리자 — 설계서 2026-11-23 §5-1, 서버 API 가 같은 술어로 다시 검사한다).
    """
    return {
        'user_id': int(getattr(current_user, 'id', 0) or 0),
        # 생산·시공 단계는 도면팀 누구나 · 관리자(설계서 2026-11-25 §4-1 — 전달 API 와 같은 술어).
        # 고객컨펌 단계 최종 도면도 도면팀 누구나(12-20).
        'can_transfer': bool(current_user and can_send_drawing(current_user, order)),
        'hotfix_stage': bool(is_drawing_hotfix_stage(order)),
        'is_partner': bool(getattr(order, 'partner_org_id', None)),
        'can_set_factory': bool(current_user and can_set_sheet_factory(current_user)),
    }
