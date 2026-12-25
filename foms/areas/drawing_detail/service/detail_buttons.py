"""도면 상세 화면에서 어떤 단추를 보일지 정한다."""

from __future__ import annotations

from typing import Any, NamedTuple

from foms.areas.drawing_base.service.sales_side_rights import is_sales_side
from foms.areas.drawing_fix.service.transfer import can_send_drawing
from foms.services.erp_policy import has_pending_unchecked_drawing_revision_requests, is_drawing_workbench_participant


class DetailButtons(NamedTuple):
    """보는 사람이 이 주문에서 할 수 있는 일. 앞의 둘은 화면에 넘기지 않는다."""

    is_drawing_participant: bool
    is_admin: bool
    can_transfer: bool
    show_transfer_assignee_only_hint: bool
    transfer_gated_by_revision_checklist: bool
    can_open_transfer: bool
    can_toggle_revision_check: bool
    can_request_revision: bool
    can_confirm_receipt: bool
    can_cancel_revision_request: bool
    can_cancel_transfer: bool

    def for_page(self) -> dict[str, bool]:
        """템플릿에 넘기는 값."""
        return dict(list(self._asdict().items())[2:])


def _may_cancel_transfer(current_user: Any, latest_transfer: Any, can_transfer: bool) -> bool:
    """마지막 전달을 취소할 수 있는 사람인지. 관리자 · 전달할 수 있는 사람 · 그 전달을 한 본인이다."""
    if not latest_transfer:
        return False
    if (current_user is not None and current_user.role == 'ADMIN') or can_transfer:
        return True
    current_user_id = current_user.id if current_user else None
    try:
        by_user_raw = latest_transfer.get('by_user_id')
        return by_user_raw is not None and current_user_id is not None and int(by_user_raw) == int(current_user_id)
    except Exception:  # noqa: BLE001 — 번호를 못 읽으면 취소할 수 없는 것으로 둔다
        return False  # failopen: intentional: 전달한 사람을 알 수 없으면 단추를 감춘다


def _detail_button_permissions(
    current_user: Any, order: Any, s_data: dict[str, Any], drawing_status: str, latest_transfer: Any,
) -> DetailButtons:
    """상세 화면 단추 권한 판정 — 값만 읽는다."""
    is_drawing_participant = bool(
        current_user and is_drawing_workbench_participant(current_user, order)
    )
    # 전달 · 전달 취소는 도면팀과 관리자, 수정 요청 · 수정 요청 취소는 영업과 관리자의 단추다.
    # 도면 작업 참여자는 도면팀이 아니어도 담당으로 적힌 직원까지 넣는 더 넓은 말이라 따로 본다.
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    is_drawing_team = bool(
        current_user and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING'
    )
    # 전달을 받는 주소와 같은 잣대를 쓴다. 담당이 아닌 도면팀에게는 단추 대신 "담당자만 전달할 수 있어요" 한 줄을 보인다.
    can_transfer = can_send_drawing(current_user, order)
    is_transfer_authorized_team = bool(is_admin or is_drawing_team)
    show_transfer_assignee_only_hint = bool(is_drawing_team and not is_admin and not can_transfer)
    transfer_gated_by_revision_checklist = bool(
        drawing_status == 'RETURNED'
        and has_pending_unchecked_drawing_revision_requests(s_data)
    )
    can_open_transfer = bool(can_transfer and not transfer_gated_by_revision_checklist)
    can_toggle_revision_check = is_drawing_participant
    sales_side = is_sales_side(current_user, order, s_data)
    can_request_revision = sales_side
    # 고객컨펌 완료는 도면팀도 모든 주문에서 한다(서버 판정과 같은 잣대).
    can_confirm_receipt = bool(
        (sales_side or is_drawing_team) and drawing_status == 'TRANSFERRED'
    )
    # 수정 요청을 받은 상태일 때만 보이는 것은 템플릿이 가린다.
    can_cancel_revision_request = sales_side
    # 전달한 본인이라도 도면팀이나 관리자가 아니면 보이지 않는다.
    # 서버는 전달한 상태에서만 취소를 받으므로, 다른 상태에서 단추를 보이면 눌러도 거절된다.
    can_cancel_transfer = bool(
        _may_cancel_transfer(current_user, latest_transfer, can_transfer)
        and is_transfer_authorized_team and drawing_status == 'TRANSFERRED'
    )
    return DetailButtons(
        is_drawing_participant, is_admin, can_transfer, show_transfer_assignee_only_hint,
        transfer_gated_by_revision_checklist, can_open_transfer, can_toggle_revision_check,
        can_request_revision, can_confirm_receipt, can_cancel_revision_request, can_cancel_transfer,
    )
