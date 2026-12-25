"""AI 제안함 구역의 주소. 옛 주소마다 새 view 를 잇는다."""

from __future__ import annotations

from foms.areas.order_inbox.routes import api

__all__ = ["NEW_VIEWS"]

#: 옛 endpoint 이름 → 새 view.
NEW_VIEWS = {
    "erp_actions_api.erp_actions_badge": api.erp_actions_badge,
    "erp_actions_api.erp_actions_open": api.erp_actions_open,
    "erp_actions_api.erp_actions_inbox": api.erp_actions_inbox,
    "erp_actions_api.erp_actions_detail": api.erp_actions_detail,
    "erp_actions_api.erp_actions_approve": api.erp_actions_approve,
    "erp_actions_api.erp_actions_reject": api.erp_actions_reject,
    "erp_actions_api.erp_actions_snooze": api.erp_actions_snooze,
}
