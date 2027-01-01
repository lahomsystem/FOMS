"""고객이 낸 취소 요청과 반품 요청을 승인한다. 승인하면 환불이 확정되고 되돌릴 수 없다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_calls import mark_stale, said, send_each
from foms.areas.naver.service.claim_guard import mark_failures
from foms.areas.naver.service.claim_phase import extract_claim, extract_claim_holdback
from foms.areas.naver.service.claim_state import return_state
from foms.areas.naver.service.household import group_links, claim_call_order
from foms.areas.naver.service.link_state import FulfillmentError, cancel_axis_state, write_cancel_axis_state
from foms.areas.naver.service.place_order import clear_settled_failures
from foms.areas.naver.service.return_reject import stale_scope_guard
from foms.areas.naver.service.return_request import (
    RETURN_APPROVABLE_STATUSES,
    approve_returns,
    mark_unapproved,
)
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 취소 승인을 보낼 수 있는 클레임 상태. 환불이 끝나지 않아 취소 처리 중에 머문 건도 다시 승인할 수 있다.
CANCEL_APPROVABLE_STATUSES = ("CANCEL_REQUEST", "CANCEL_REQUESTED", "CANCELING")


def is_cancel_approvable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 취소 승인을 보낼지 가린다. 화면이 세는 건수와 서버가 보내는 건수가 같도록 함께 쓴다.

    취소 요청이 걸려 있고, 네이버가 보류하지 않았고, 우리가 아직 승인하지 않은 줄만 보낸다.
    """
    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in CANCEL_APPROVABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    return not cancel_axis_state(link).get("approved_at")


def is_return_approvable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 승인을 보낼지 가린다. 화면이 세는 건수와 서버가 보내는 건수가 같도록 함께 쓴다.

    고객이 낸 반품에는 우리가 접수한 기록이 없어 네이버 상태로 가린다. 네이버가 보류했거나 우리가 이미
    승인하거나 거부한 줄은 보내지 않는다.
    """
    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in RETURN_APPROVABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    state = return_state(link)
    return not (state.get("approved_at") or state.get("rejected_at"))


def approve_cancel(session: Session, client: Any, *, link_id: int,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 취소 요청을 추가구성상품부터 승인한다. 바로 환불되고 되돌릴 수 없다. FOMS 주문은 고치지 않는다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.

    Raises:
        FulfillmentError: 승인할 줄이 없거나 하나라도 승인하지 못했을 때.
    """
    stamp = now or now_utc_naive()
    todo = claim_call_order([row for row in group_links(session, link_id) if is_cancel_approvable(row)])
    if not todo:
        raise FulfillmentError(
            "승인할 취소 요청이 없습니다 — 이미 승인됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    rows = {str(row.external_id): row for row in todo}
    stale = stale_scope_guard(client, rows, CANCEL_APPROVABLE_STATUSES, what="취소 승인")
    by_id = {pid: row for pid, row in rows.items() if pid not in stale}
    ok_ids, refused = send_each(by_id, client.approve_cancel_product_order, what="취소 승인", link_id=link_id, known=by_id)
    for pid, why in stale.items():
        write_cancel_axis_state(rows[pid], {"approve_skipped_reason": why[:500]})
    mark_stale(session, rows, stale, action="cancel-approve", stamp=stamp)
    failures = {**stale, **refused}
    cleared_link_ids = _record_cancel_approved(by_id, ok_ids, failures, actor_user_id=actor_user_id, stamp=stamp)
    session.flush()
    if failures:
        raise FulfillmentError(f"취소 승인이 실패했습니다 — {said(failures)}")
    logger.info("[NAVER] 취소 승인 link=%s 성공=%d 실패=%d", link_id, len(ok_ids), len(failures))
    return {"approved": ok_ids, "skipped": list(failures), "cleared_link_ids": cleared_link_ids}


def _record_cancel_approved(by_id: dict[str, ExternalOrderLink], ok_ids: list[str], failures: dict[str, str], *,
                            actor_user_id: Optional[int], stamp: datetime) -> list[int]:
    """취소를 승인한 줄과 못 한 줄에 결과를 적고, 옛 실패를 지운 연결 줄 번호를 준다."""
    for pid in ok_ids:
        write_cancel_axis_state(by_id[pid], {"approved_at": stamp.isoformat(), "approved_by": actor_user_id,
                                              "approve_skipped_reason": ""})
    cleared = clear_settled_failures([by_id[pid] for pid in ok_ids], approve_action="cancel-approve", stamp=stamp)
    for pid, why in failures.items():
        # 그사이 상태가 바뀐 줄은 보내지 않아 여기 없다. 멈추면 이미 환불된 줄의 승인 기록까지 사라진다.
        if pid in by_id:
            write_cancel_axis_state(by_id[pid], {"approve_skipped_reason": f"승인 실패: {why}"[:500]})
    # 화면의 실패 알림은 처리 상태 칸만 읽으므로 그 칸에도 적는다.
    mark_failures(by_id, failures, action="cancel-approve", stamp=stamp)
    return cleared


def approve_return(session: Session, client: Any, *, link_id: int,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 반품 요청을 추가구성상품부터 승인한다. 환불이 확정되고 되돌릴 수 없다.

    승인은 걸려 있는 클레임을 끝내는 일이라, 클레임이 걸렸는지 보고 막는 검사는 하지 않는다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.

    Raises:
        FulfillmentError: 승인할 줄이 없거나 하나라도 승인하지 못했을 때.
    """
    stamp = now or now_utc_naive()
    links = group_links(session, link_id)
    pids = [str(row.external_id) for row in claim_call_order([row for row in links if is_return_approvable(row)])]
    if not pids:
        raise FulfillmentError(
            "승인할 반품 요청이 없습니다 — 이미 승인·거부됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    by_id = {str(row.external_id): row for row in links}
    approved = approve_returns(client, by_id, pids, stamp=stamp,
                                actor_user_id=actor_user_id, link_id=link_id)
    cleared_link_ids = clear_settled_failures([by_id[pid] for pid in approved],
                                               approve_action="return-approve", stamp=stamp)
    failures = mark_unapproved(by_id, pids, approved, stamp=stamp)
    session.flush()
    if failures:
        raise FulfillmentError(f"반품 승인이 실패했습니다 — {said(failures)}")
    logger.info("[NAVER] 반품 승인(독립) link=%s 성공=%d 실패=%d", link_id, len(approved), len(failures))
    return {"approved": approved, "skipped": list(failures), "cleared_link_ids": cleared_link_ids}
