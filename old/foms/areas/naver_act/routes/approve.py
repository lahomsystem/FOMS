"""취소 승인 · 반품 승인 주소."""

from __future__ import annotations

from flask import session

from foms.areas.naver_act.routes.replies import answers_refusal, need_workbench
from foms.areas.naver_act.service.claim_send import send_approval
from foms.core.answers import done, refused
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_cancel_approve_enabled, is_naver_return_approve_enabled

__all__ = ["NEW_VIEWS"]


@answers_refusal
def _enqueue_claim_approve(link_id: int, *, kind: str):
    """취소 승인(``kind="cancel"``)이나 반품 승인(``"return"``)을 대기열에 넣는다.

    승인 스위치는 되돌릴 수 없는 환불을 바로 멈추려고 작업대 스위치와 따로 둔 것이다. 단추도 같은 조건으로 보인다.
    """
    is_cancel = kind == "cancel"
    label = "취소" if is_cancel else "반품"
    need_workbench(f"이 화면에서는 {label}을 승인할 수 없습니다.")
    enabled = is_naver_cancel_approve_enabled() if is_cancel else is_naver_return_approve_enabled()
    if not enabled:
        return refused(f"{label} 승인 기능이 아직 켜져 있지 않습니다.", 403)
    return done(send_approval(get_db(), link_id=link_id, is_cancel=is_cancel, user_id=session.get("user_id")))


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_cancel_approve(link_id: int):
    """구매자가 낸 취소 요청을 승인한다. 승인하면 바로 환불되고 되돌릴 수 없다.

    돈이 나가는 판단이라 관리자와 매니저만 한다. 우리 주문은 그대로 두며, 남은 주문은 폐기 단추로 따로 정리한다.
    """
    return _enqueue_claim_approve(link_id, kind="cancel")


@login_required
@role_required(["ADMIN", "MANAGER"])
def naver_ingest_return_approve(link_id: int):
    """고객이 먼저 낸 반품 요청을 승인한다. 승인하면 환불이 확정되고 되돌릴 수 없다."""
    return _enqueue_claim_approve(link_id, kind="return")


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_cancel_approve": naver_ingest_cancel_approve,
    "admin.naver_ingest_return_approve": naver_ingest_return_approve,
}
