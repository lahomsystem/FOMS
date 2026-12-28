"""도면 작업실 목록 주소에 적힌 것을 읽는 규칙."""

from __future__ import annotations

from dataclasses import dataclass

from werkzeug.datastructures import MultiDict

from foms.areas.drawing_workbench.service.production import PRODUCTION_TAB_STATUS


@dataclass(frozen=True)
class ListAsk:
    """목록 주소로 고른 것. ``*_raw`` 는 화면의 입력 칸에 그대로 돌려줄 글이다."""

    q_raw: str
    status: str
    mine_only: bool
    partner_org: str
    unread_only: bool
    due_today_only: bool
    overdue_only: bool
    dday3_only: bool
    pending_only: bool
    include_confirmed: bool
    assignee_raw: str
    sort_raw: str
    page: int
    focus_order_id: int | None

    @property
    def q(self) -> str:
        """견줄 때 쓰는 소문자 검색어."""
        return self.q_raw.lower()

    @property
    def sort_by(self) -> str:
        """견줄 때 쓰는 정렬 이름."""
        return self.sort_raw.strip().lower()

    @property
    def production_tab(self) -> bool:
        """'생산 중' 칸인지."""
        return self.status == PRODUCTION_TAB_STATUS

    def shown_filters(self) -> dict[str, str]:
        """화면이 지금 고른 것을 표시할 때 쓰는 값. 켜진 것은 '1', 꺼진 것은 빈 글이다."""
        return {
            'q': self.q_raw,
            'status': self.status,
            'mine': _mark(self.mine_only),
            'unread': _mark(self.unread_only),
            'due_today': _mark(self.due_today_only),
            'overdue': _mark(self.overdue_only),
            'assignee': self.assignee_raw,
            'dday3': _mark(self.dday3_only),
            'pending': _mark(self.pending_only),
            'include_confirmed': _mark(self.include_confirmed),
        }


def _mark(on: bool) -> str:
    return '1' if on else ''


def read_list_ask(args: MultiDict[str, str], *, q_raw: str, mine_only: bool, partner_org: str) -> ListAsk:
    """주소 인자를 읽는다. 검색어 · '내 것만' · 협력사는 쿠키까지 보는 공통 함수가 읽은 값을 받는다."""
    def is_on(name: str) -> bool:
        return (args.get(name) or '').strip() == '1'

    status = (args.get('status') or '').strip().upper()
    return ListAsk(
        q_raw=q_raw,
        status=status,
        mine_only=mine_only,
        partner_org=partner_org,
        unread_only=is_on('unread'),
        due_today_only=is_on('due_today'),
        # 시공일이 지났는데 아직 전달하지 않은 것. 오늘 마감(due_today)과는 다른 조건이다.
        overdue_only=is_on('overdue'),
        dday3_only=is_on('dday3'),
        pending_only=is_on('pending'),
        # 수령 확정한 주문은 평소에 뺀다. '완료' 칸을 고르거나 검색어를 넣으면 저절로 넣는다.
        # 목록에 불러온 주문 안에서만 거르고 찾으므로, 넣지 않으면 늘 0건이 나온다.
        include_confirmed=is_on('include_confirmed') or status == 'CONFIRMED' or bool(q_raw),
        assignee_raw=(args.get('assignee') or '').strip(),
        sort_raw=args.get('sort') or '',
        page=max(1, args.get('page', type=int) or 1),
        focus_order_id=args.get('focus_order', type=int),
    )
