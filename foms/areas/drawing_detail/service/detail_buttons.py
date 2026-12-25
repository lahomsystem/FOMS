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
    # 액션바 4버튼 상호배타 노출: 전달/전달취소=도면팀+관리자, 수정요청/수령확정=영업측+관리자(도면팀 제외).
    # is_drawing_team(정확히 team=='DRAWING' 리터럴 비교)은 is_drawing_workbench_participant
    # (워크벤치 접근 참여자 판정, 배정된 비도면팀 직원도 True인 더 넓은 개념)와 별개 축이다.
    is_admin = bool(current_user and current_user.role == 'ADMIN')
    is_drawing_team = bool(
        current_user and (getattr(current_user, 'team', None) or '').strip() == 'DRAWING'
    )
    # 전달 버튼 = 서버 전달 권한과 같은 술어(관리자 · 지정 도면 담당).
    # 담당 아닌 도면팀은 버튼 대신 "담당자만 전달할 수 있어요" 한 줄.
    # 생산·시공 단계는 도면팀 누구나 · 관리자(전달 API 와 같은 술어).
    # 고객컨펌 단계 최종 도면 올리기도 도면팀 누구나.
    can_transfer = can_send_drawing(current_user, order)
    # 전달 취소 표시는 도면팀+관리자로 한정(아래 최종 게이트) — 전달 버튼과 별개 축.
    is_transfer_authorized_team = bool(is_admin or is_drawing_team)
    show_transfer_assignee_only_hint = bool(is_drawing_team and not is_admin and not can_transfer)
    transfer_gated_by_revision_checklist = bool(
        drawing_status == 'RETURNED'
        and has_pending_unchecked_drawing_revision_requests(s_data)
    )
    can_open_transfer = bool(can_transfer and not transfer_gated_by_revision_checklist)
    can_toggle_revision_check = is_drawing_participant
    sales_side = is_sales_side(current_user, order, s_data)
    # 수정요청/수령확정=영업측 전용(도면팀에는 안 보임). 관리자는 예외로 무조건 통과.
    can_request_revision = sales_side
    # 고객컨펌 완료는 도면팀도 모든 주문에서 한다(서버 판정과 같은 잣대).
    can_confirm_receipt = bool(
        (sales_side or is_drawing_team) and drawing_status == 'TRANSFERRED'
    )
    # 수정요청 취소=영업측 전용(전달취소의 대칭축). 상태 게이트(RETURNED)는 템플릿에서 처리.
    can_cancel_revision_request = sales_side
    # 전달취소는 표시상 도면팀+관리자로 한정 — self-cancel 레거시 분기(by_user_id 일치)가
    # 팀 무관하게 통과시키던 문제를 최종 게이트로 봉합(과거 데이터 호환은 위 분기가 유지).
    # 서버(cancel-transfer)는 TRANSFERRED 에서만 받는다 — 수정요청(RETURNED)·확정(CONFIRMED)
    # 에서 버튼을 그리면 누르는 순간 400 이다. PC·모바일 두 표면이 이 값 하나만 본다.
    can_cancel_transfer = bool(
        _may_cancel_transfer(current_user, latest_transfer, can_transfer) and is_transfer_authorized_team and drawing_status == 'TRANSFERRED'
    )
    return DetailButtons(
        is_drawing_participant, is_admin, can_transfer, show_transfer_assignee_only_hint,
        transfer_gated_by_revision_checklist, can_open_transfer, can_toggle_revision_check,
        can_request_revision, can_confirm_receipt, can_cancel_revision_request, can_cancel_transfer,
    )
