"""남은 주문 버리기 · 다시 결제 표시 주소."""

from __future__ import annotations

from flask import session

from foms.areas.naver_act.routes.replies import answers_refusal, asked, asked_text, need_workbench, viewer_is_admin
from foms.areas.naver_act.service.ghost import discard_ghost, ghost_to_discard, mark_repay_expected, mark_repay_settled
from foms.core.answers import done
from foms.core.auth import login_required, role_required
from foms.core.db import get_db

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_ghost_discard(order_id: int):
    """네이버 결제가 모두 취소된 주문을 휴지통에 보낸다. 접수를 지난 주문은 관리자가 사유를 적어야 한다."""
    need_workbench("이 화면에서는 취소 처리를 할 수 없습니다.")
    db = get_db()
    target = ghost_to_discard(db, order_id)
    return done(discard_ghost(db, target, order_id=order_id, note=asked_text(asked(), "reason", 500),
                              user_id=session.get("user_id"), is_admin=viewer_is_admin()))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_ghost_repay_expected(order_id: int):
    """손님이 다시 결제하기로 한 주문에 '재결제 예정' 표시를 켜고 끈다."""
    need_workbench("이 화면에서는 재결제 예정 표시를 할 수 없습니다.")
    payload = asked()
    return done(mark_repay_expected(get_db(), order_id, expected=bool(payload.get("expected")),
                                    note=asked_text(payload, "note", 200),
                                    user_id=session.get("user_id"), username=session.get("username")))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_ghost_repay_settled(order_id: int):
    """네이버 밖에서 돈을 받은 '재결제 예정' 주문을 끝내거나 되돌린다."""
    need_workbench("이 화면에서는 재결제 받음 처리를 할 수 없습니다.")
    payload = asked()
    return done(mark_repay_settled(get_db(), order_id, settled=bool(payload.get("settled")),
                                   note=asked_text(payload, "note", 200),
                                   user_id=session.get("user_id"), username=session.get("username")))


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.naver_ingest_ghost_discard": naver_ingest_ghost_discard,
    "admin.naver_ingest_ghost_repay_expected": naver_ingest_ghost_repay_expected,
    "admin.naver_ingest_ghost_repay_settled": naver_ingest_ghost_repay_settled,
}
