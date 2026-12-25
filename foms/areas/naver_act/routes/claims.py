"""취소 · 반품 · 반품 거부 주소."""

from __future__ import annotations

from flask import session

from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, RETURN_REASONS
from foms.areas.naver.service.return_reject import RETURN_REJECT_REASON_MAX
from foms.areas.naver_act.routes.replies import answers_refusal, asked, asked_text, need_workbench
from foms.areas.naver_act.service.claim_ask import DETAIL_MAX, reason_code, wants_approval
from foms.areas.naver_act.service.claim_send import send_cancel, send_reject, send_return
from foms.areas.naver_desk.service.claim_scope import _claim_scope_or_error, _link_by_id
from foms.core.answers import done, refused
from foms.core.auth import login_required, role_required
from foms.core.db import get_db
from foms.services.feature_flags import is_naver_return_reject_enabled

__all__ = ["NEW_VIEWS"]


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_cancel(link_id: int):
    """판매자가 하는 취소를 대기열에 넣는다. 취소는 되돌릴 수 없다."""
    need_workbench("이 화면에서는 취소를 보낼 수 없습니다.")
    payload = asked()
    reason = reason_code(payload, CANCEL_REASONS, "취소 사유를 고르세요.")
    db = get_db()
    link = _link_by_id(db, link_id)
    ids, refusal = _claim_scope_or_error(db, link, link_id, payload)
    if refusal is not None:
        return refusal
    return done(send_cancel(db, link, link_id=link_id, reason=reason, ids=ids,
                            detail=asked_text(payload, "detail", DETAIL_MAX), user_id=session.get("user_id")))


@login_required
@role_required(["ADMIN", "MANAGER", "STAFF"])
@answers_refusal
def naver_ingest_return(link_id: int):
    """판매자가 하는 반품 접수를 대기열에 넣는다. 승인까지 고르면 환불도 확정된다.

    회수 방법은 받지 않는다. 다른 방법을 보내면 우리가 부르지 않은 택배차가 고객 집으로 간다.
    """
    need_workbench("이 화면에서는 반품을 접수할 수 없습니다.")
    payload = asked()
    reason = reason_code(payload, RETURN_REASONS, "반품 사유를 고르세요.")
    db = get_db()
    link = _link_by_id(db, link_id)
    ids, refusal = _claim_scope_or_error(db, link, link_id, payload)
    if refusal is not None:
        return refusal
    return done(send_return(db, link, link_id=link_id, reason=reason, approve=wants_approval(payload), ids=ids,
                            detail=asked_text(payload, "detail", DETAIL_MAX), user_id=session.get("user_id")))


@login_required
@role_required(["ADMIN", "MANAGER"])
@answers_refusal
def naver_ingest_return_reject(link_id: int):
    """고객이 낸 반품 요청을 거부하는 일을 대기열에 넣는다.

    사유 문장은 구매자에게 그대로 가고 분쟁이 될 수 있어서, 접수와 달리 관리자와 매니저만 쓴다. 단추도 같은
    사람에게만 보인다. 사유는 정해진 코드가 아니라 문장이라 비어 있는지만 본다.
    """
    need_workbench("이 화면에서는 반품을 거부할 수 없습니다.")
    if not is_naver_return_reject_enabled():
        return refused("반품 거부 기능이 아직 켜져 있지 않습니다.", 403)
    reason = asked_text(asked(), "reason", RETURN_REJECT_REASON_MAX)
    if not reason:
        return refused("거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다.", 400)
    return done(send_reject(get_db(), link_id=link_id, reason=reason, user_id=session.get("user_id")))


#: 주소 이름 → 새 주소 함수.
NEW_VIEWS = {
    "admin.naver_ingest_cancel": naver_ingest_cancel,
    "admin.naver_ingest_return": naver_ingest_return,
    "admin.naver_ingest_return_reject": naver_ingest_return_reject,
}
