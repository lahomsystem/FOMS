"""반품을 판매자가 접수하고, 고르면 이어서 승인한다. 승인하면 환불이 확정된다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.cancel import EXCHANGE_REFUSAL_TEXT, claim_plan_or_refuse, plan_rows, refuse_rows
from foms.areas.naver.service.claim_calls import said, send_each
from foms.areas.naver.service.claim_guard import claim_guard, mark_failures, split_result
from foms.areas.naver.service.claim_phase import extract_claim, extract_claim_holdback
from foms.areas.naver.service.claim_reasons import (
    CANCEL_SCOPE_HOUSEHOLD,
    CANCEL_SCOPE_PARTIAL,
    RETURN_COLLECT_METHOD,
    RETURN_REASONS,
)
from foms.areas.naver.service.claim_state import (
    PURCHASE_DECIDED_BLOCK_TEXT,
    mark_return_failures,
    return_state,
    write_return_state,
    addon_return_gap,
    is_purchase_decided,
    is_return_pending,
    return_sendable,
)
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import group_links, claim_call_order, household_exchange_in_flight
from foms.areas.naver.service.link_state import FulfillmentError, naver_dispatched_at, triage_of
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 네이버 문서가 반품 승인의 출발점으로 적은 클레임 상태.
RETURN_APPROVABLE_STATUSES_DOCUMENTED = ("RETURN_REQUEST", "RETURN_REQUESTED")

#: 문서에는 없지만 실제로 거쳐 가는 상태. 수거할 물건이 없는 반품은 접수하자마자 수거 완료로 넘어가기도
#: 해서, 이 상태를 막으면 승인할 수 있는 반품이 막힌다. 근거가 달라 위의 값과 섞지 않는다.
RETURN_APPROVABLE_STATUSES_OBSERVED = ("COLLECTING", "COLLECT_DONE")

#: 반품 승인을 보낼 수 있는 클레임 상태. 이 밖이면 네이버를 부르지 않는다.
RETURN_APPROVABLE_STATUSES = (RETURN_APPROVABLE_STATUSES_DOCUMENTED
                              + RETURN_APPROVABLE_STATUSES_OBSERVED)


def request_return(session: Session, client: Any, *, link_id: int, reason: str, detail: Optional[str] = None,
                   actor_user_id: Optional[int] = None, now: Optional[datetime] = None, approve: bool = False,
                   product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집의 반품을 접수한다. 구매자에게 바로 보이고 되돌릴 수 없다. FOMS 주문은 고치지 않는다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        reason: 반품 사유 코드.
        detail: 상세 사유.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.
        approve: 접수한 것을 이어서 승인할지.
        product_order_ids: 반품할 상품주문번호. 없으면 집 전체이고 빈 목록은 거절한다.

    Raises:
        FulfillmentError: 접수하면 안 되는 집이거나, 하나라도 접수나 승인이 되지 않았을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in RETURN_REASONS:
        raise FulfillmentError(f"반품 사유 코드가 올바르지 않습니다 ({reason}).")
    links = group_links(session, link_id)
    plan = claim_plan_or_refuse(links, action="return", product_order_ids=product_order_ids)
    _refuse_unreturnable(session, links, stamp)
    todo, blocked = (_return_household_scope(session, links, stamp=stamp) if product_order_ids is None
                     else (_return_scope(session, links, plan=plan, stamp=stamp), {}))
    scope = {"scope": CANCEL_SCOPE_HOUSEHOLD if product_order_ids is None else CANCEL_SCOPE_PARTIAL,
             "auto_added": plan["auto_added"]}
    if not todo:
        return {"returned": [], "skipped": [row.external_id for row in links], **scope}
    _refuse_addon_gap(session, links, todo, blocked, stamp)
    claim_guard(session, links, action="return", stamp=stamp, scope=todo)  # 앞에서 걸렀어도 부르기 앞에 다시 본다

    by_id = {str(row.external_id): row for row in todo}
    ok_ids, refused = send_each(by_id, lambda pid: client.request_return_product_order(
        pid, reason=code, collect_method=RETURN_COLLECT_METHOD, detail=detail), what="반품 접수", link_id=link_id)
    failures = {**blocked, **refused}
    approved: list[str] = []
    if approve and ok_ids:
        approved = approve_returns(client, by_id, ok_ids, stamp=stamp, actor_user_id=actor_user_id, link_id=link_id)
    _mark_blocked(links, blocked, stamp)
    _record_requested(session, by_id, ok_ids, failures, code=code, actor_user_id=actor_user_id, stamp=stamp)
    unapproved = mark_unapproved(by_id, ok_ids if approve else [], approved, stamp=stamp)
    session.flush()
    _raise_unfinished(failures, unapproved)
    logger.info("[NAVER] 반품 접수 link=%s 성공=%d 실패=%d 승인=%d", link_id, len(ok_ids), len(failures), len(approved))
    return {"returned": ok_ids, "approved": approved, "skipped": list(failures), **scope}


def _refuse_unreturnable(session: Session, links: list[ExternalOrderLink], stamp: datetime) -> None:
    """하나도 보내지 않은 집과, 구매확정이 되어 접수할 줄이 남지 않은 집을 막는다."""
    if not any(triage_of(row).get("dispatched_at") or naver_dispatched_at(row) for row in links):
        refuse_rows(session, links, "아직 발송처리가 안 된 주문입니다 — 반품이 아니라 취소로 처리해야 합니다.",
                     action="return", stamp=stamp)
    decided = [row for row in links if is_purchase_decided(row)]
    if decided and not any(is_return_pending(row) for row in links):
        refuse_rows(session, decided, PURCHASE_DECIDED_BLOCK_TEXT, action="return", stamp=stamp)


def _return_household_scope(session: Session, links: list[ExternalOrderLink], *,
                            stamp: datetime) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """집 전체를 접수할 때 보낼 줄을 고른다. 이미 보낸 물건만, 추가구성상품부터 접수한다.

    클레임이 걸린 줄은 뺀다. 뺀 줄도 부른 쪽이 까닭을 적고 실패로 알려야 사람이 놓치지 않는다.

    Returns:
        ``(보낼 줄, {뺀 상품주문번호: 까닭})``. 접수할 것이 없으면 둘 다 비어 있다.

    Raises:
        FulfillmentError: 교환이 진행 중인 집이거나, 클레임이 걸린 줄만 남았을 때.
    """
    pending = claim_call_order([row for row in links if is_return_pending(row)])
    if not pending:
        return [], {}
    # 교환은 본품과 추가구성상품이 함께 움직여서 한 줄만 교환 중이어도 집 전체를 막는다.
    if household_exchange_in_flight(links):
        refuse_rows(session, pending, EXCHANGE_REFUSAL_TEXT["return"], action="return", stamp=stamp)
    todo = [row for row in pending if return_sendable(row)]
    reason = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 반품 접수를 보내지 "
              "않았습니다. 판매자센터에서 상태를 확인하세요.")
    if not todo:
        refuse_rows(session, pending, reason, action="return", stamp=stamp, return_axis=True)
    return todo, {str(row.external_id): reason for row in pending if row not in todo}


def _mark_blocked(links: list[ExternalOrderLink], blocked: dict[str, str], stamp: datetime) -> None:
    """뺀 줄의 까닭을 적는다.

    먼저 적으면 네이버가 답하는 동안 이 집의 줄을 잡고 있게 되므로, 더 물을 것이 없을 때 부른다.
    """
    rows = {str(row.external_id): row for row in links}
    mark_failures(rows, blocked, action="return", stamp=stamp)
    mark_return_failures(rows, blocked, stamp=stamp)


def _return_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  stamp: datetime) -> list[ExternalOrderLink]:
    """사람이 고른 상품주문만 접수할 때 보낼 줄을 준다. 모두 이미 접수했으면 비어 있다.

    직접 고른 것이라 하나라도 보낼 수 없으면 조용히 빼지 않고 한 건도 보내지 않는다.

    Raises:
        FulfillmentError: 교환이 진행 중인 집이거나 보낼 수 없는 줄을 골랐을 때.
    """
    todo = plan_rows(links, plan["todo"])
    blocked = plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    if household_exchange_in_flight(links):
        refuse_rows(session, todo + blocked, EXCHANGE_REFUSAL_TEXT["return"],
                     action="return", stamp=stamp, return_axis=True)
    if blocked:
        refuse_rows(session, blocked, plan["message"], action="return", stamp=stamp,
                     return_axis=True)
    return todo


def _refuse_addon_gap(session: Session, links: list[ExternalOrderLink], todo: list[ExternalOrderLink],
                      blocked: dict[str, str], stamp: datetime) -> None:
    """본품과 함께 반품해야 할 추가구성상품이 빠졌으면 한 건도 보내지 않는다. 이미 뺀 줄의 까닭(``blocked``)도 적는다.

    그대로 보내면 다른 줄은 접수되고 본품만 거절되어 되돌릴 수 없다.
    """
    gap = addon_return_gap(links, todo)
    if not gap:
        return
    gap_ids = ", ".join(str(row.external_id) for row in gap)
    _mark_blocked(links, blocked, stamp)
    refuse_rows(session, todo,
                 ("함께 반품해야 하는 추가구성상품 "
                  f"{len(gap)}건이 대상에서 빠졌습니다({gap_ids}) — 네이버는 본상품보다 "
                  "그 추가구성상품을 먼저 처리하라고 요구합니다. 반품 접수를 보내지 "
                  "않았습니다. 판매자센터에서 처리하세요."),
                 action="return", stamp=stamp, return_axis=True)


def _record_requested(session: Session, by_id: dict[str, ExternalOrderLink], ok_ids: list[str],
                      failures: dict[str, str], *, code: str, actor_user_id: Optional[int],
                      stamp: datetime) -> None:
    """접수한 줄에는 접수한 기록을, 못 한 줄에는 까닭을 적는다. 접수되면 앞서 실패한 기록을 지운다."""
    for pid in ok_ids:
        write_return_state(by_id[pid], {
            "requested_at": stamp.isoformat(), "requested_by": actor_user_id, "reason": code,
            "collect_method": RETURN_COLLECT_METHOD, "failed_at": "", "failed_reason": ""})
    mark_return_failures(by_id, failures, stamp=stamp)
    mark_failures(by_id, failures, action="return", stamp=stamp)
    session.flush()


def mark_unapproved(by_id: dict[str, ExternalOrderLink], pids: list[str], approved: list[str], *,
                     stamp: datetime) -> dict[str, str]:
    """승인하려다 못 한 줄의 까닭을 화면이 읽는 실패 칸에도 적고 ``{상품주문번호: 까닭}`` 으로 준다.

    접수는 되어 있으므로 반품 칸에는 실패로 적지 않는다. 적으면 사람이 접수를 다시 보낸다.
    """
    failures = {
        pid: str(return_state(by_id[pid]).get("approve_skipped_reason") or "승인되지 않았습니다.")[:500]
        for pid in pids if pid not in approved
    }
    mark_failures(by_id, failures, action="return-approve", stamp=stamp)
    return failures


def _raise_unfinished(failures: dict[str, str], unapproved: dict[str, str]) -> None:
    """하나라도 안 됐으면 오류를 낸다. 접수 실패와 승인 실패는 다음에 할 일이 달라 나누어 알린다."""
    parts = [f"{title} — {said(found)}"
             for title, found in (("접수 실패", failures), ("승인 안 됨", unapproved)) if found]
    if parts:
        raise FulfillmentError("반품 처리가 완료되지 않았습니다. " + " / ".join(parts))


def approve_returns(client: Any, by_id: dict[str, ExternalOrderLink],
                     pids: list[str], *, stamp: datetime,
                     actor_user_id: Optional[int], link_id: int) -> list[str]:
    """반품을 추가구성상품부터 승인한다. 환불이 확정되므로 지금 상태를 다시 읽고, 못 읽으면 보내지 않는다.

    네이버 상태가 아직 넘어오지 않았어도 기다리지 않는다. 까닭을 적어 두고 사람이 승인만 다시 누른다.

    Args:
        client: 커머스API 클라이언트.
        by_id: 상품주문번호마다의 연결 줄.
        pids: 승인할 상품주문번호.
        stamp: 적을 시각.
        actor_user_id: 누른 사람.
        link_id: 로그에 적을 연결 줄.

    Returns:
        승인된 상품주문번호. 안 된 줄에는 까닭이 적혀 있다.
    """
    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 — 까닭이 무엇이든 상태를 모르면 승인하지 않는다
        logger.error("[NAVER] 승인 전 재조회 실패 link=%s: %s", link_id, exc, exc_info=True)
        for pid in pids:
            write_return_state(by_id[pid],
                                {"approve_skipped_reason": f"상태를 다시 읽지 못했습니다: {exc}"[:500]})
        return []

    by_pid = {extract_external_id(d): d for d in (details or []) if isinstance(d, dict)}
    done = {"approved_at": stamp.isoformat(), "approved_by": actor_user_id, "approve_skipped_reason": ""}
    marks: list[tuple[str, dict[str, Any]]] = []  # 다 묻고 나서 적는다
    for row in claim_call_order([by_id[pid] for pid in pids]):
        pid = str(row.external_id)
        marks.extend(_approve_one(client, by_id, pid, by_pid.get(pid), done=done, link_id=link_id))
    for pid, patch in marks:
        write_return_state(by_id[pid], patch)
    return [pid for pid, patch in marks if patch is done]


def _approve_one(client: Any, by_id: dict[str, ExternalOrderLink], pid: str, detail: Optional[dict[str, Any]], *,
                 done: dict[str, Any], link_id: int) -> list[tuple[str, dict[str, Any]]]:
    """한 건을 승인하고 반품 칸에 적을 것을 ``(상품주문번호, 적을 것)`` 으로 준다. 승인되면 적을 것은 ``done`` 이다."""
    held = _approval_hold(detail)
    if held:
        if "holdback_status" in held:
            logger.warning("[NAVER] 보류 걸린 건이라 승인 안 함 link=%s pid=%s status=%s",
                           link_id, pid, held["holdback_status"])
        return [(pid, held)]
    status = extract_claim(detail).get("status")
    if status in RETURN_APPROVABLE_STATUSES_OBSERVED:
        # 문서에 없는 상태에서도 승인이 되는지 나중에 확인할 수 있게 남긴다.
        logger.info("[NAVER] 관측 근거 상태에서 반품 승인 link=%s pid=%s status=%s", link_id, pid, status)
    try:
        response = client.approve_return_product_order(pid)
    except Exception as exc:  # noqa: BLE001 — 까닭을 사람에게 그대로 보여 주고 다음 건을 보낸다
        logger.error("[NAVER] 반품 승인 실패 link=%s pid=%s: %s", link_id, pid, exc, exc_info=True)
        return [(pid, {"approve_skipped_reason": f"승인 실패: {exc}"[:500]})]
    # 우리 주문에 없는 번호의 거절로 멈추면 앞에서 환불된 제품의 승인 기록까지 사라진다.
    ok, refused = split_result(response, [pid], known=by_id)
    return [*((done_pid, done) for done_pid in ok),
            *((refused_pid, {"approve_skipped_reason": f"승인 실패: {why}"[:500]}) for refused_pid, why in refused.items())]


def _approval_hold(detail: Optional[dict[str, Any]]) -> dict[str, Any]:
    """지금 승인하면 안 되는 줄이면 반품 칸에 적을 까닭을 준다. 승인해도 되면 비어 있다.

    네이버가 건 보류는 풀지 않는다. 풀 수 없는 반품이 있고, 풀면 반품비가 0원이 되기도 해서 사람이 정한다.
    """
    if detail is None:
        return {"approve_skipped_reason": "승인 전 상태를 읽지 못했습니다."}
    holdback = extract_claim_holdback(detail)
    if holdback.get("holdback_status"):
        return {
            "approve_skipped_reason": (
                f"네이버가 보류를 걸어 둔 건입니다({holdback['holdback_status']}) — "
                "판매자센터에서 처리하세요. 보류 해제는 FOMS 가 하지 않습니다."),
            "holdback_status": holdback["holdback_status"],
            "holdback_block": holdback.get("holdback_block"),
        }
    status = str(extract_claim(detail).get("status") or "")
    if status not in RETURN_APPROVABLE_STATUSES:
        return {"approve_skipped_reason": (
            f"승인할 수 있는 상태가 아닙니다(지금 {status or '알 수 없음'}) — "
            "잠시 뒤 다시 승인하세요.")}
    return {}
