"""목록 줄마다 보는 사람이 그 주문에서 할 수 있는 일을 가르는 규칙."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from foms.areas.drawing_fix.service.transfer import can_upload_final_drawing
from foms.areas.drawing_workbench.queries.read_model import is_unassigned_for
from foms.services.erp_display import _can_modify_sales_domain
from foms.services.erp_permissions import is_order_related_to_user
from foms.services.erp_policy import can_transfer_drawing, get_assignee_ids


@dataclass(frozen=True)
class RowRights:
    """한 주문에서 보는 사람의 자리와 할 수 있는 일.

    Attributes:
        has_assignee: 도면 담당이 정해진 주문인지.
        is_drawing_assignee: 보는 사람이 도면 담당인지.
        is_sales_owner: 보는 사람이 영업 담당인지.
        include_for_mine: '내 것만'에 드는지.
        can_sales: 영업 몫의 일을 할 수 있는지.
        can_review: 수령 확정과 수정 요청을 할 수 있는지. 도면 상태는 보지 않는다.
        can_transfer: 도면을 전달할 수 있는지.
        can_confirm: 지금 고객컨펌 완료를 누를 수 있는지.
    """

    has_assignee: bool
    is_drawing_assignee: bool
    is_sales_owner: bool
    include_for_mine: bool
    can_sales: bool
    can_review: bool
    can_transfer: bool
    can_confirm: bool

    def has_todo(self, drawing_status: str) -> bool:
        """지금 보는 사람이 할 차례인지."""
        if drawing_status in ('PENDING', 'RETURNED'):
            return self.is_drawing_assignee
        return drawing_status == 'TRANSFERRED' and self.is_sales_owner


def row_rights(o: Any, sd: Mapping[str, Any], current_user: Any, mine_scope: Any, drawing_status: str) -> RowRights:
    """주문 하나에서 보는 사람이 할 수 있는 일을 가른다. 상세 화면과 서버가 쓰는 판정과 같다."""
    assignee_ids = get_assignee_ids(o, 'DRAWING_DOMAIN')
    user_id = current_user.id if current_user else None
    is_sales_owner = is_order_related_to_user(o, current_user, scope='sales')
    include_for_mine = is_order_related_to_user(o, current_user, scope=mine_scope) or is_unassigned_for(current_user, sd, assignee_ids)
    can_sales = _can_modify_sales_domain(current_user, o, sd, False, None)
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    # 도면팀은 뺀다. 빼지 않으면 상세 화면에서는 숨는 단추가 태블릿 목록에만 보인다.
    is_drawing_team = bool(current_user and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING')
    return RowRights(
        has_assignee=bool(assignee_ids),
        is_drawing_assignee=bool(user_id and user_id in assignee_ids),
        is_sales_owner=is_sales_owner,
        include_for_mine=include_for_mine,
        can_sales=can_sales,
        can_review=bool(is_admin or (can_sales and not is_drawing_team)),
        can_transfer=can_transfer_drawing(current_user, o) or can_upload_final_drawing(current_user, o),
        can_confirm=bool(can_sales and drawing_status == 'TRANSFERRED'),
    )
