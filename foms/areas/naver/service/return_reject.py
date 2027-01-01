"""고객이 낸 반품 요청을 거부하고, 되돌릴 수 없는 일을 보내기 앞서 네이버의 지금 상태를 다시 확인한다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_calls import mark_stale, said, send_each
from foms.areas.naver.service.claim_guard import mark_failures
from foms.areas.naver.service.claim_phase import extract_claim, extract_claim_holdback
from foms.areas.naver.service.claim_state import return_state, write_return_state
from foms.areas.naver.service.detail import extract_external_id
from foms.areas.naver.service.household import group_links, dispatch_call_order
from foms.areas.naver.service.link_state import FulfillmentError
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 고객이 먼저 낸 취소가 걸려 있어 우리 취소가 거절된 것으로 보는 클레임 상태. 반품과 교환은 취소된 것이
#: 아니라서 넣지 않는다.
BUYER_CLAIM_SUPERSEDES: tuple[str, ...] = ("CANCEL_REQUEST", "CANCEL_REQUESTED",
                                           "CANCELING", "CANCEL_DONE")


def buyer_claim_superseded(client: Any, failures: dict[str, str]) -> dict[str, str]:
    """취소에 실패한 상품주문 가운데 고객이 먼저 취소를 요청해 둔 것을 가려낸다.

    이런 건은 실패가 아니라 취소 요청을 승인하면 끝난다. 지금 상태를 읽지 못하면 실패로 남겨 사람이 보게 한다.

    Args:
        client: 커머스API 클라이언트.
        failures: 상품주문번호마다의 실패 까닭.

    Returns:
        ``{상품주문번호: 지금 클레임 상태}``. 고객의 취소가 걸린 것만 담는다.
    """
    if not failures:
        return {}
    fresh, err = fresh_claim_statuses(client, sorted(failures))
    if err:
        logger.warning("[NAVER] 취소 실패 재분류용 재조회 실패(전건 실패로 남긴다): %s", err)
        return {}
    return {pid: fresh[pid] for pid in failures
            if fresh.get(pid) in BUYER_CLAIM_SUPERSEDES}


def fresh_claim_statuses(client: Any, pids: list[str]) -> tuple[dict[str, str], str]:
    """네이버에 지금 클레임 상태를 다시 묻는다.

    저장해 둔 상태는 수집한 때의 것이라, 그사이 고객이 철회했을 수 있다. 되돌릴 수 없는 일은 이 값을 보고 정한다.

    Args:
        client: 커머스API 클라이언트.
        pids: 확인할 상품주문번호.

    Returns:
        ``({상품주문번호: 상태}, 못 읽은 까닭)``. 읽었으면 까닭이 비어 있고, 못 읽었으면 상태가 비어 있다.
        네이버의 답에 없는 번호는 담지 않는다. 부른 쪽은 모르는 건으로 보고 보내지 않아야 한다.
    """
    if not pids:
        return {}, ""
    try:
        details = client.get_product_orders(pids)
    except Exception as exc:  # noqa: BLE001 — 까닭이 무엇이든 못 읽었다고 알려 보내지 않게 한다
        logger.error("[NAVER] 불가역 호출 전 재조회 실패 pids=%s: %s", pids, exc,
                     exc_info=True)
        return {}, f"네이버에서 지금 상태를 읽지 못했습니다: {exc}"[:500]

    out: dict[str, str] = {}
    for detail in (details or []):
        if not isinstance(detail, dict):
            continue
        pid = str(extract_external_id(detail) or "")
        if not pid:
            continue
        out[pid] = str(extract_claim(detail).get("status") or "").upper()
    return out, ""


def stale_scope_guard(client: Any, by_id: dict[str, ExternalOrderLink],
                       allowed: tuple[str, ...], *, what: str) -> dict[str, str]:
    """지금 상태를 다시 읽어 보내면 안 되는 줄을 가려낸다. 부른 쪽은 이를 실패로 알려야 한다.

    Args:
        client: 커머스API 클라이언트.
        by_id: 보내려는 상품주문번호마다의 연결 줄.
        allowed: 보내도 되는 클레임 상태.
        what: 까닭에 적을 일 이름.

    Returns:
        ``{상품주문번호: 까닭}``. 모두 보내도 되면 비어 있고, 상태를 못 읽으면 모두 담는다.
    """
    fresh, error = fresh_claim_statuses(client, list(by_id))
    if error:
        return {pid: f"{what} 호출을 보내지 않았습니다 — {error}" for pid in by_id}
    blocked: dict[str, str] = {}
    for pid in by_id:
        status = fresh.get(pid)
        if status is None:
            blocked[pid] = (f"{what} 호출을 보내지 않았습니다 — 네이버 응답에 이 "
                            "상품주문이 없습니다. 판매자센터에서 상태를 확인하세요.")
            continue
        if status not in allowed:
            blocked[pid] = (f"{what} 호출을 보낼 수 있는 상태가 아닙니다(지금 "
                            f"{status or '알 수 없음'}) — 수집 이후 상태가 바뀌었습니다.")
    return blocked


#: 반품 거부를 보낼 수 있는 클레임 상태. 네이버 문서는 반품 요청과 수거 중에서만 거부할 수 있다고 적었다.
#: 그래서 승인과 달리 수거 완료는 넣지 않는다.
RETURN_REJECTABLE_STATUSES = ("RETURN_REQUEST", "RETURN_REQUESTED", "COLLECTING")

#: 거부 문장의 최대 글자 수. 네이버 문서에는 제한이 없어 우리가 정한 값이다.
RETURN_REJECT_REASON_MAX = 500

#: 자주 쓰는 거부 문장. 누르면 입력칸에 들어가고 보내기 전에 고칠 수 있다.
RETURN_REJECT_FILLS = (
    {"label": "제작 착수",
     "text": "주문하신 상품은 고객님 치수에 맞춰 이미 제작에 들어가 재판매가 불가능하여 "
             "반품이 어렵습니다."},
    {"label": "시공 완료",
     "text": "시공이 완료된 건으로 원상 복구가 불가능하여 반품이 어렵습니다."},
    {"label": "사용·파손",
     "text": "제품에 사용·파손 흔적이 확인되어 반품 조건에 해당하지 않습니다."},
    {"label": "기간 경과",
     "text": "반품 가능 기간이 지나 단순 변심에 의한 반품이 어렵습니다."},
    {"label": "실측 후",
     "text": "실측 방문이 완료된 건으로 방문 비용이 발생하여 단순 변심에 의한 반품이 "
             "어렵습니다."},
)


def is_return_rejectable(link: ExternalOrderLink) -> bool:
    """이 상품주문에 반품 거부를 보낼지 가린다. 화면이 세는 건수와 서버가 보내는 건수가 같도록 함께 쓴다.

    반품 요청이 걸려 있고, 네이버가 보류하지 않았고, 우리가 아직 승인하거나 거부하지 않은 줄만 보낸다.
    """
    snapshot = link.raw_snapshot or {}
    status = str(extract_claim(snapshot).get("status") or "")
    if status not in RETURN_REJECTABLE_STATUSES:
        return False
    if extract_claim_holdback(snapshot).get("holdback_status"):
        return False
    state = return_state(link)
    return not (state.get("rejected_at") or state.get("approved_at"))


def reject_return(session: Session, client: Any, *, link_id: int, reason: str,
                  actor_user_id: Optional[int] = None,
                  now: Optional[datetime] = None) -> dict[str, Any]:
    """고객이 낸 반품 요청을 거부한다. 문장이 구매자에게 그대로 가고 되돌릴 수 없다. FOMS 주문은 고치지 않는다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        reason: 구매자에게 보낼 거부 문장.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.

    Raises:
        FulfillmentError: 문장이 비었거나, 거부할 줄이 없거나, 하나라도 거부하지 못했을 때.
    """
    stamp = now or now_utc_naive()
    text = str(reason or "").strip()[:RETURN_REJECT_REASON_MAX]
    if not text:
        raise FulfillmentError("거부 사유 문장을 입력하세요 — 구매자에게 그대로 전달됩니다.")
    # 네이버 문서에 거부하는 차례는 없다. 요청을 되돌리는 일이라 발송처리처럼 본품부터 보낸다.
    todo = dispatch_call_order([row for row in group_links(session, link_id) if is_return_rejectable(row)])
    if not todo:
        raise FulfillmentError(
            "거부할 반품 요청이 없습니다 — 이미 처리됐거나, 네이버가 보류를 걸어 둔 "
            "건입니다(보류는 판매자센터에서 처리하세요).")

    rows = {str(row.external_id): row for row in todo}
    stale = stale_scope_guard(client, rows, RETURN_REJECTABLE_STATUSES, what="반품 거부")
    by_id = {pid: row for pid, row in rows.items() if pid not in stale}
    ok_ids, refused = send_each(by_id, lambda pid: client.reject_return_product_order(pid, reason=text),
                                what="반품 거부", link_id=link_id)
    mark_stale(session, rows, stale, action="return-reject", stamp=stamp)
    failures = {**stale, **refused}
    for pid in ok_ids:
        # 분쟁이 나면 무엇을 보냈는지 확인해야 하므로 문장을 그대로 남긴다.
        write_return_state(by_id[pid], {"rejected_at": stamp.isoformat(), "rejected_by": actor_user_id,
                                         "reject_reason": text})
    mark_failures(by_id, failures, action="return-reject", stamp=stamp)
    session.flush()
    if failures:
        raise FulfillmentError(f"반품 거부가 실패했습니다 — {said(failures)}")
    logger.info("[NAVER] 반품 거부 link=%s 성공=%d 실패=%d", link_id, len(ok_ids), len(failures))
    return {"rejected": ok_ids, "skipped": list(failures)}
