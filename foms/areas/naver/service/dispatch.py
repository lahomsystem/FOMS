"""한 집의 상품주문을 네이버에 발송처리하고 결과를 연결 줄에 적는다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import _cancel_guard, _claim_guard, _mark_failures, _split_result
from foms.areas.naver.service.claim_reasons import CLOSE_NOW_RELATIONS, DIRECT_DELIVERY
from foms.areas.naver.service.claim_state import claim_blocked_rows, is_partial_canceled
from foms.areas.naver.service.household import _links_of_group, dispatch_call_order, is_dispatch_pending
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    _dispatch_timestamp,
    _naver_dispatched_at,
    _naver_dispatched_text,
    _state,
    _write_state,
)
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")


def dispatch_order(session: Session, client: Any, *, link_id: int,
                   delivery_method: str = DIRECT_DELIVERY,
                   actor_user_id: Optional[int] = None,
                   now: Optional[datetime] = None) -> dict[str, Any]:
    """한 집을 발송처리한다. 구매자에게 "배송 시작"으로 보이고 되돌릴 수 없다.

    일부만 취소한 줄과 클레임이 걸린 줄은 빼고 나머지를 보낸다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        delivery_method: 배송방법 코드.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.

    Returns:
        상품주문번호 목록 셋. ``dispatched`` 는 보낸 것, ``skipped`` 는 보내지 않은 것 전부,
        ``claim_skipped`` 는 그 가운데 클레임 때문에 뺀 것이다.

    Raises:
        FulfillmentError: 줄이 없거나, 보내면 안 되는 집이거나, 네이버가 하나라도 받지 않았을 때.
    """
    stamp = now or now_utc_naive()
    links = _links_of_group(session, link_id)
    claimed = claim_blocked_rows(links)
    held = [*_refuse_locked(session, links, claimed, stamp), *claimed]
    _refuse_unconfirmed(session, links, held, stamp)

    sent_elsewhere = [row for row in links
                      if not _state(row).get("dispatched_at") and _naver_dispatched_at(row)]
    todo = dispatch_call_order([row for row in links if is_dispatch_pending(row) and row not in held])
    done: list[str] = []
    if todo:
        if sent_elsewhere:
            logger.info("[NAVER] 발송처리에서 네이버 기록분 제외 link=%s 제외=%d건 발송=%d건",
                        link_id, len(sent_elsewhere), len(todo))
        _refuse_leaked_claims(todo, claimed)
        response = _send(session, client, todo, link_id=link_id, delivery_method=delivery_method, stamp=stamp)
        done = _record(session, todo, response, link_id=link_id, stamp=stamp,
                       sent={"dispatched_at": stamp.isoformat(), "dispatched_by": actor_user_id,
                             "delivery_method": delivery_method})
    elif sent_elsewhere:
        _refuse_sent_elsewhere(session, sent_elsewhere, link_id=link_id, stamp=stamp)
    return {"dispatched": done,
            "skipped": [row.external_id for row in links if row not in todo],
            "claim_skipped": [str(row.external_id) for row in claimed]}


def _refuse_locked(session: Session, links: list[ExternalOrderLink], claimed: list[ExternalOrderLink],
                   stamp: datetime) -> list[ExternalOrderLink]:
    """클레임이나 우리가 낸 취소 때문에 집 전체를 막아야 하면 막는다. 아니면 일부만 취소해서 뺄 줄을 준다.

    보낼 줄이 하나도 없을 때만 클레임이 걸린 줄을 검사에 넘겨 거절한다. 모두 우리가 일부 취소로 취소한
    집은 검사할 줄이 없어 조용히 지나간다. 이때 집 전체를 넘기면 화면에 실패로 잘못 뜬다.
    """
    rest = [row for row in links if not is_partial_canceled(row) and row not in claimed]
    _claim_guard(session, links, action="dispatch", stamp=stamp, scope=rest or claimed)
    return _cancel_guard(session, links, action="dispatch", stamp=stamp)


def _refuse_unconfirmed(session: Session, links: list[ExternalOrderLink], held: list[ExternalOrderLink],
                        stamp: datetime) -> None:
    """발주확인을 하지 않은 상품주문이 있으면 막는다. 출고 전에 보내면 구매확정과 정산 날짜가 먼저 돌아간다.

    추가결제만 있는 집은 따로 나갈 물건이 없어 확인 없이 보낸다. 한 줄이라도 다른 관계면 확인이 먼저다.
    ``held`` 는 발주확인을 할 수 없는 줄이라 보지 않는다. 까닭은 막힌 줄에만 적는다.
    """
    if all((row.relation or "").upper() in CLOSE_NOW_RELATIONS for row in links):
        return
    waiting = [row for row in links
               if row not in held
               and not (_state(row).get("place_confirmed_at")
                        or (row.place_order_status or "").upper() == "OK")]
    if not waiting:
        return
    reason = "발주확인이 먼저입니다(발주확인 전 상품주문이 있습니다)."
    _mark_failures({str(row.external_id): row for row in waiting},
                   {str(row.external_id): reason for row in waiting},
                   action="dispatch", stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def _refuse_sent_elsewhere(session: Session, rows: list[ExternalOrderLink], *, link_id: int,
                           stamp: datetime) -> None:
    """판매자센터에서 이미 보낸 집임을 알린다. 조용히 끝내면 화면이 그대로라 사람이 다시 누른다.

    까닭은 판매자센터에서 보낸 줄에만, 줄마다 제 발송 시각으로 적는다.
    """
    reasons = {
        str(row.external_id):
            ("네이버에 이미 발송 기록이 있습니다"
             f"({_naver_dispatched_text(_naver_dispatched_at(row))}) — "
             "발송처리를 보내지 않았습니다. 판매자센터에서 확인하세요.")
        for row in rows
    }
    _mark_failures({str(row.external_id): row for row in rows}, reasons, action="dispatch", stamp=stamp)
    session.flush()
    logger.warning("[NAVER] 발송처리 생략 link=%s 네이버 기록=%d건", link_id, len(rows))
    raise FulfillmentError(reasons[str(rows[0].external_id)])


def _refuse_leaked_claims(todo: list[ExternalOrderLink], claimed: list[ExternalOrderLink]) -> None:
    """네이버를 부르기 바로 앞에서 클레임이 걸린 줄이 섞이지 않았는지 한 번 더 본다."""
    claimed_ids = {str(row.external_id) for row in claimed}
    leaked = [str(row.external_id) for row in todo if str(row.external_id) in claimed_ids]
    if leaked:
        raise FulfillmentError(
            f"클레임이 걸린 상품주문이 발송 대상에 섞였습니다({', '.join(leaked)}) — "
            "보내지 않았습니다.")


def _send(session: Session, client: Any, todo: list[ExternalOrderLink], *, link_id: int,
          delivery_method: str, stamp: datetime) -> Any:
    """네이버에 발송처리를 보내고 답을 준다. 부르다 실패하면 보내려던 줄 모두에 까닭을 적고 오류를 낸다."""
    payload = [{"productOrderId": str(row.external_id),
                "deliveryMethod": delivery_method,
                "dispatchDate": _dispatch_timestamp(stamp)}
               for row in todo]
    try:
        return client.dispatch_product_orders(payload)
    except Exception as exc:  # noqa: BLE001 — 어떤 오류든 까닭을 남겨야 화면이 실패를 알린다
        _mark_failures({str(row.external_id): row for row in todo},
                       {str(row.external_id): str(exc)[:500] for row in todo},
                       action="dispatch", stamp=stamp)
        session.flush()
        logger.warning("[NAVER] 발송처리 실패 link=%s: %s", link_id, exc)
        raise FulfillmentError(f"발송처리에 실패했습니다: {exc}") from exc


def _record(session: Session, todo: list[ExternalOrderLink], response: Any, *, link_id: int,
            stamp: datetime, sent: dict[str, Any]) -> list[str]:
    """네이버가 받은 줄에는 ``sent`` 를, 받지 않은 줄에는 까닭을 적고 받은 번호를 준다.

    Raises:
        FulfillmentError: 받지 않은 줄이 하나라도 있을 때. 받은 줄의 기록은 그대로 남는다.
    """
    by_id = {str(row.external_id): row for row in todo}
    done, failures = _split_result(response, [str(row.external_id) for row in todo])
    _mark_failures(by_id, failures, action="dispatch", stamp=stamp)
    for pid in done:
        _write_state(by_id[pid], {**sent, "last_error": "", "last_error_at": "", "last_error_action": ""})
    session.flush()
    if failures:
        logger.warning("[NAVER] 발송처리 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail = "; ".join(f"{pid}: {reason}" for pid, reason in failures.items())
        raise FulfillmentError(f"발송처리 일부가 실패했습니다: {detail}")
    logger.info("[NAVER] 발송처리 완료 link=%s 건수=%d", link_id, len(done))
    return done


def record_task_failure(session: Session, *, link_id: int, action: str, reason: str,
                        now: Optional[datetime] = None) -> None:
    """작업이 서비스 밖에서 멈췄을 때 그 집의 모든 줄에 까닭을 남긴다(클라이언트를 못 만듦 · 인증 만료 등).

    누른 사람은 이미 "요청했습니다"를 보았으므로, 여기서 적는 까닭이 실패를 알리는 하나뿐인 길이다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        link_id: 그 집의 연결 줄 하나.
        action: ``confirm`` / ``dispatch`` / ``cancel``.
        reason: 사람에게 그대로 보여 줄 까닭.
        now: 적을 시각. 없으면 지금이다.
    """
    stamp = now or now_utc_naive()
    try:
        links = _links_of_group(session, link_id)
    except FulfillmentError:
        # 화면에 남길 줄이 없으니 까닭을 로그에라도 남긴다.
        logger.warning("[NAVER] 실패 사유 기록 실패(집을 못 찾음) link=%s action=%s 사유=%s",
                       link_id, action, str(reason)[:200], exc_info=True)
        return
    _mark_failures({str(row.external_id): row for row in links},
                   {str(row.external_id): str(reason)[:500] for row in links},
                   action=action, stamp=stamp)
