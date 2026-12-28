"""도면 상세 화면이 함께 보는 값과 머리 부분."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from foms.areas.drawing_base.service.confirm_drawing_gate import effective_drawing_status
from foms.areas.drawing_detail.queries.detail_page import users_by_id
from foms.areas.drawing_detail.service.detail_page import build_detail_history, detail_order_brief
from foms.areas.drawing_pen.service.final_pen_guard import mark_older_than_pen
from foms.areas.drawing_wizard.service.pending_versions import alive_pending_list
from foms.areas.drawing_workbench.service.tablet_pc_same import applies as drawing_tablet_pc_same
from foms.services.erp_display import _drawing_next_action_text, _drawing_status_label, _ensure_dict, _erp_get_stage
from foms.services.erp_permissions import can_edit_erp
from foms.services.erp_policy import get_assignee_ids
from foms.services.orders.manager_names import manager_label_from_parties

_TABS = ('timeline', 'requests', 'compare')


@dataclass(frozen=True)
class DetailAsk:
    """주소 뒤에 붙어 온 것. 어느 도면 · 어느 탭 · 어느 요청을 보려는지 적혀 있다."""

    drawing_key: str
    tab: str
    event_id: str
    target_no: int | None
    fix_id: str | None

    @property
    def wants_requests(self) -> bool:
        """요청 탭으로 바로 들어왔는지."""
        return self.tab == 'requests'


@dataclass(frozen=True)
class DetailDesk:
    """화면의 모든 부분이 함께 보는 주문 하나. ``history`` 는 화면용으로 만든 이력이다."""

    db: Any
    order: Any
    s_data: dict[str, Any]
    user: Any
    pending: list[Any]
    stage: Any
    drawing_status: str
    drawing_files: list[Any]
    history_raw: list[Any]
    history: list[dict[str, Any]]
    assignee_ids: list[int]


def read_ask(args: Mapping[str, str]) -> DetailAsk:
    """주소 뒤에 붙은 글자를 읽는다. 모르는 탭은 기록 탭으로, 못 읽는 번호는 없는 것으로 본다."""
    tab = (args.get('tab') or 'timeline').strip().lower()
    try:
        target_no = int(args.get('target_no') or 0) or None
    except (TypeError, ValueError):
        target_no = None
    return DetailAsk(
        drawing_key=(args.get('drawing_key') or '').strip(),
        tab=tab if tab in _TABS else 'timeline',
        event_id=(args.get('event_id') or '').strip(),
        target_no=target_no,
        fix_id=args.get('fix'),
    )


def open_desk(db: Any, order: Any, user: Any) -> DetailDesk:
    """주문 문서에서 화면이 함께 볼 값을 꺼낸다."""
    s_data = _ensure_dict(order.structured_data)
    stage = _erp_get_stage(order, s_data)
    drawing_status = effective_drawing_status(s_data, default='PENDING')
    drawing_files = list(s_data.get('drawing_current_files', []) or [])
    pending = mark_older_than_pen(alive_pending_list(s_data), drawing_files)
    history_raw = list(s_data.get('drawing_transfer_history', []) or [])
    return DetailDesk(
        db=db, order=order, s_data=s_data, user=user, pending=pending, stage=stage,
        drawing_status=drawing_status, drawing_files=drawing_files, history_raw=history_raw,
        history=build_detail_history(order.id, history_raw, drawing_files),
        assignee_ids=get_assignee_ids(order, 'DRAWING_DOMAIN'),
    )


def _assignee_text(desk: DetailDesk) -> str:
    """도면 담당자 이름. 지운 사람이나 이름이 빈 사람은 뺀다."""
    people = users_by_id(desk.db, desk.assignee_ids)
    found = [people[uid] for uid in desk.assignee_ids if uid in people]
    names = [person.name for person in found if person.name is not None]
    return ', '.join(names) if names else '미지정'


def head_context(desk: DetailDesk, unread_total: int) -> dict[str, Any]:
    """머리 부분: 주문 · 단계 · 담당 · 다음에 할 일 · 확인할 것."""
    order, s_data, has_assignee = desk.order, desk.s_data, bool(desk.assignee_ids)
    return {
        'order': order,
        'stage': desk.stage,
        'drawing_status': desk.drawing_status,
        'drawing_files': desk.drawing_files,
        'drawing_pending': desk.pending,
        'customer_name': (((s_data.get('parties') or {}).get('customer') or {}).get('name')) or '-',
        'manager_name': manager_label_from_parties(s_data.get('parties')) or (order.manager_name or '-') or '-',
        'assignee_text': _assignee_text(desk),
        'next_action': _drawing_next_action_text(desk.drawing_status, has_assignee),
        'drawing_status_label': _drawing_status_label(desk.drawing_status),
        'order_brief': detail_order_brief(order, s_data),
        'checklist': [
            {'label': '도면 담당자 지정', 'ok': has_assignee},
            {'label': '최신 전달본 확인', 'ok': bool(desk.drawing_files)},
            {'label': '요청사항 확인', 'ok': unread_total == 0},
        ],
    }


def viewer_context(user: Any) -> dict[str, Any]:
    """보는 사람."""
    return {
        'can_edit_erp': can_edit_erp(user),
        'dw_pc_same': drawing_tablet_pc_same(user),  # 도면팀 · 관리자의 태블릿은 PC 화면을 쓴다.
        'my_id': user.id if user else 0,
        'my_role': user.role if user else '',
        'my_team': user.team if user else '',
        'my_name': user.name if user else '',
    }
