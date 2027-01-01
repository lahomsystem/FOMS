"""한 집이나 고른 상품주문의 취소를 네이버에 요청하고 결과를 연결 줄에 적는다."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any, NoReturn, Optional

from sqlalchemy.orm import Session

from foms.areas.naver.service.claim_guard import claim_guard, mark_failures, split_result
from foms.areas.naver.service.claim_plan import clean_product_order_ids, plan_claim_scope
from foms.areas.naver.service.claim_reasons import CANCEL_REASONS, CANCEL_SCOPE_HOUSEHOLD, CANCEL_SCOPE_PARTIAL
from foms.areas.naver.service.claim_state import mark_return_failures, addon_return_gap, cancel_sendable
from foms.areas.naver.service.household import group_links, household_exchange_in_flight
from foms.areas.naver.service.link_state import (
    FulfillmentError,
    naver_dispatched_at,
    triage_of,
    write_cancel_axis_state,
    write_link_state,
)
from foms.areas.naver.service.return_reject import buyer_claim_superseded
from foms.services.datetime_kst import now_utc_naive
from models import ExternalOrderLink

logger = logging.getLogger("foms.services.integrations.naver_commerce.fulfillment")

#: 집 전체를 취소할 때 클레임이 걸려 뺀 상품주문에 적는 까닭.
CANCEL_BLOCKED_TEXT = ("이미 취소·반품·교환이 걸린 상품주문입니다 — 취소를 보내지 않았습니다. "
                       "판매자센터에서 상태를 확인하세요.")

#: 교환이 진행 중인 집에 취소 · 반품을 보내지 않을 때의 까닭.
EXCHANGE_REFUSAL_TEXT = {
    "cancel": ("같은 주문에 진행 중인 교환이 있습니다 — 취소를 보내지 않았습니다. "
               "판매자센터에서 처리하세요."),
    "return": ("같은 주문에 진행 중인 교환이 있습니다 — 반품 접수를 보내지 "
               "않았습니다. 판매자센터에서 처리하세요."),
}


def cancel_order(session: Session, client: Any, *, link_id: int, reason: str,
                 detail: Optional[str] = None, actor_user_id: Optional[int] = None,
                 now: Optional[datetime] = None,
                 product_order_ids: Optional[list[str]] = None) -> dict[str, Any]:
    """한 집이나 고른 상품주문을 판매자가 직접 취소한다. 되돌릴 수 없고, 우리 주문은 건드리지 않는다.

    Args:
        session: DB 세션. commit 은 부른 쪽이 한다.
        client: 커머스API 클라이언트.
        link_id: 그 집의 연결 줄 하나.
        reason: 취소 사유 코드(:data:`CANCEL_REASONS`).
        detail: 자세한 사유. 500자까지만 적는다.
        actor_user_id: 누른 사람.
        now: 적을 시각. 없으면 지금이다.
        product_order_ids: ``None`` 이면 집 전체, 목록이면 그 상품주문만 취소한다. 빈 목록은 거절한다.
            본품을 고르면 남은 추가구성상품도 함께 취소한다.

    Returns:
        ``canceled`` · ``skipped`` · ``auto_added`` 는 상품주문번호 목록, ``scope`` 는 ``partial`` / ``household``.

    Raises:
        FulfillmentError: 사유나 대상이 잘못됐거나, 취소하면 안 되는 집이거나, 하나라도 취소하지 못했을 때.
    """
    stamp = now or now_utc_naive()
    code = str(reason or "").strip().upper()
    if code not in CANCEL_REASONS:
        raise FulfillmentError(f"취소 사유 코드가 올바르지 않습니다 ({reason}).")

    links = group_links(session, link_id)
    partial = product_order_ids is not None
    scope_name = CANCEL_SCOPE_PARTIAL if partial else CANCEL_SCOPE_HOUSEHOLD
    plan = claim_plan_or_refuse(links, action="cancel", product_order_ids=product_order_ids)
    todo, held = _cancel_scope(session, links, plan=plan, partial=partial, stamp=stamp)
    done: list[str] = []
    if todo:
        done, failures = _send(client, todo, link_id=link_id, reason=code, detail=detail)
        failures = _record(client, todo, done, failures, link_id=link_id, stamp=stamp,
                           sent={"canceled_at": stamp.isoformat(), "canceled_by": actor_user_id,
                                 "cancel_reason": code, "cancel_detail": (detail or "")[:500],
                                 "cancel_scope": scope_name})
        # 먼저 적으면 네이버가 답하는 동안 이 집의 줄을 잡고 있게 된다.
        mark_failures({str(row.external_id): row for row in links}, held, action="cancel", stamp=stamp)
        session.flush()
        _raise_failures({**failures, **held}, link_id=link_id)
        logger.info("[NAVER] 취소 완료 link=%s 건수=%d scope=%s", link_id, len(done), scope_name)
    return {"canceled": done,
            "skipped": [row.external_id for row in links if row not in todo],
            "scope": scope_name, "auto_added": plan["auto_added"]}


def plan_rows(links: list[ExternalOrderLink], ids: list[str]) -> list[ExternalOrderLink]:
    """상품주문번호 목록을 연결 줄로 바꾼다. 네이버를 부르는 차례이므로 ``ids`` 의 차례를 지킨다."""
    by_id = {str(row.external_id): row for row in links}
    return [by_id[pid] for pid in ids if pid in by_id]


def refuse_rows(session: Session, rows: list[ExternalOrderLink], reason: str, *,
                 action: str, stamp: datetime, return_axis: bool = False) -> NoReturn:
    """줄마다 까닭을 적고 :class:`FulfillmentError` 를 낸다. 네이버를 부르기 전에 거절할 때 쓴다.

    누른 사람은 이미 "요청했습니다"를 보았으므로 거절한 까닭도 화면에 실패로 떠야 한다.

    Args:
        session: DB 세션.
        rows: 까닭을 적을 줄.
        reason: 사람에게 그대로 보여 줄 까닭.
        action: ``cancel`` / ``return``. 화면의 다시 시도가 이 값을 읽는다.
        stamp: 적을 시각.
        return_axis: 반품 기록에도 실패를 남길지.

    Raises:
        FulfillmentError: 늘 낸다.
    """
    by_id = {str(row.external_id): row for row in rows}
    failures = {pid: reason for pid in by_id}
    mark_failures(by_id, failures, action=action, stamp=stamp)
    if return_axis:
        mark_return_failures(by_id, failures, stamp=stamp)
    session.flush()
    raise FulfillmentError(reason)


def claim_plan_or_refuse(links: list[ExternalOrderLink], *, action: str,
                          product_order_ids: Optional[list[str]]) -> dict[str, Any]:
    """보낼 대상을 정한다. 고른 것이 없거나 이 집에 없는 번호가 섞였으면 줄에 아무것도 적지 않고 거절한다.

    Args:
        links: 한 집의 연결 줄 전부.
        action: ``cancel`` / ``return``.
        product_order_ids: ``None`` 이면 집 전체, 목록이면 그 상품주문만.

    Returns:
        :func:`plan_claim_scope` 결과.

    Raises:
        FulfillmentError: 고른 것이 없거나 이 집에 없는 번호가 섞였을 때.
    """
    if product_order_ids is not None and not clean_product_order_ids(product_order_ids):
        raise FulfillmentError("대상 상품주문을 고르세요.")
    plan = plan_claim_scope(links, action=action, product_order_ids=product_order_ids)
    if plan["unknown"]:
        raise FulfillmentError(plan["message"])
    return plan


def _cancel_scope(session: Session, links: list[ExternalOrderLink], *, plan: dict[str, Any],
                  partial: bool, stamp: datetime) -> tuple[list[ExternalOrderLink], dict[str, str]]:
    """취소를 보낼 줄을 정하고, 보내면 안 되는 집이면 막는다.

    사람이 고른 것 가운데 하나라도 보낼 수 없으면 한 건도 보내지 않는다. 집 전체를 취소할 때는 막힌 줄을
    빼고 나머지를 보내되, 뺀 줄은 부른 쪽이 까닭을 적고 실패로 센다.

    Returns:
        ``(보낼 줄, {뺀 상품주문번호: 까닭})``. 보낼 줄은 네이버를 부를 차례대로다.
    """
    todo = plan_rows(links, plan["todo"])
    if partial:
        blocked = plan_rows(links, [row["external_id"] for row in plan["blocked"]])
    else:
        _refuse_dispatched_for_cancel(session, links, stamp=stamp)
        blocked = [row for row in links
                   if not triage_of(row).get("canceled_at") and not cancel_sendable(row)]
    if household_exchange_in_flight(links):
        refuse_rows(session, todo + blocked, EXCHANGE_REFUSAL_TEXT["cancel"],
                     action="cancel", stamp=stamp)
    if blocked and (partial or not todo):
        refuse_rows(session, blocked, plan["message"] if partial else CANCEL_BLOCKED_TEXT,
                     action="cancel", stamp=stamp)
    held = {str(row.external_id): CANCEL_BLOCKED_TEXT for row in blocked}
    if todo:
        _refuse_missing_addons(session, links, todo, stamp=stamp)
        # 보낼 줄만 본다. 집 전체를 보면 이미 취소가 끝난 형제 때문에 남은 상품주문도 취소하지 못한다.
        claim_guard(session, links, action="cancel", stamp=stamp, scope=todo)
    return todo, held


def _refuse_dispatched_for_cancel(session: Session, links: list[ExternalOrderLink], *,
                                  stamp: datetime) -> None:
    """이미 발송한 상품주문이 있는 집이면 막는다. 나간 물건은 취소가 아니라 반품이다.

    판매자센터에서 직접 보낸 집은 우리 기록에 없으므로 네이버의 발송 시각도 함께 본다. 까닭은 발송한 줄에만 적는다.
    """
    dispatched = [row for row in links
                  if triage_of(row).get("dispatched_at") or naver_dispatched_at(row)]
    if dispatched:
        refuse_rows(session, dispatched,
                     "이미 발송처리한 주문입니다 — 취소가 아니라 반품으로 처리해야 합니다"
                     "(판매자센터).", action="cancel", stamp=stamp)


def _refuse_missing_addons(session: Session, links: list[ExternalOrderLink], todo: list[ExternalOrderLink],
                           *, stamp: datetime) -> None:
    """본품과 함께 취소해야 하는 추가구성상품이 빠졌으면 막는다.

    그대로 보내면 네이버가 본품만 거절하고, 함께 보낸 추가구성상품은 취소되어 되돌릴 수 없다.
    """
    gap = addon_return_gap(links, todo)
    if gap:
        gap_ids = ", ".join(str(row.external_id) for row in gap)
        refuse_rows(session, todo,
                     f"함께 취소해야 하는 추가구성상품 {len(gap)}건이 대상에서 빠졌습니다({gap_ids}) "
                     "— 네이버는 본상품보다 그 추가구성상품을 먼저 처리하라고 요구합니다. "
                     "취소를 보내지 않았습니다. 판매자센터에서 처리하세요.",
                     action="cancel", stamp=stamp)


def _send(client: Any, todo: list[ExternalOrderLink], *, link_id: int, reason: str,
          detail: Optional[str]) -> tuple[list[str], dict[str, str]]:
    """상품주문을 하나씩 취소하고 ``(취소된 번호, {실패한 번호: 까닭})`` 을 준다. 하나가 실패해도 나머지를 보낸다."""
    done: list[str] = []
    failures: dict[str, str] = {}
    sent = {str(row.external_id) for row in todo}
    for row in todo:
        pid = str(row.external_id)
        try:
            response = client.request_cancel_product_order(pid, reason=reason, detail=detail)
        except Exception as exc:  # noqa: BLE001 — 어떤 오류든 까닭을 남기고 나머지를 보내야 한다
            logger.warning("[NAVER] 취소 실패 link=%s po=%s: %s", link_id, pid, exc)
            failures[pid] = str(exc)[:500]
            continue
        # 우리 주문에 없는 번호의 거절로 멈추면 앞에서 취소된 상품의 기록까지 사라진다.
        succeeded, failed = split_result(response, [pid], known=sent)
        failures.update(failed)
        done.extend(succeeded)
    return done, failures


def _record(client: Any, todo: list[ExternalOrderLink], done: list[str], failures: dict[str, str], *,
            link_id: int, stamp: datetime, sent: dict[str, Any]) -> dict[str, str]:
    """취소된 줄에는 ``sent`` 를, 실패한 줄에는 까닭을 적고 실패로 남은 것을 준다.

    고객이 먼저 취소를 요청했으면 네이버가 우리 취소를 거절한다. 이때는 승인만 하면 되므로 실패로 세지 않는다.
    우리가 취소한 것도 아니어서 취소 요청 기록에만 적는다.
    """
    by_id = {str(row.external_id): row for row in todo}
    superseded = buyer_claim_superseded(client, failures)
    for pid in done:
        write_link_state(by_id[pid], {**sent, "last_error": "", "last_error_at": "", "last_error_action": ""})
    for pid, status in superseded.items():
        write_cancel_axis_state(by_id[pid], {
            "superseded_at": stamp.isoformat(),
            "superseded_status": status,
            "superseded_note": failures[pid][:500],
            "superseded_our_reason": sent["cancel_reason"],
        })
    left = {pid: why for pid, why in failures.items() if pid not in superseded}
    mark_failures(by_id, left, action="cancel", stamp=stamp)
    if superseded:
        logger.info("[NAVER] 취소 호출이 고객 클레임에 밀렸다 link=%s 건수=%d (승인이 남았다)",
                    link_id, len(superseded))
    return left


def _raise_failures(failures: dict[str, str], *, link_id: int) -> None:
    """취소하지 못한 상품주문이 있으면 번호와 까닭을 모두 담아 오류를 낸다. 취소된 줄의 기록은 그대로 남는다."""
    if failures:
        logger.warning("[NAVER] 취소 부분 실패 link=%s 실패=%d", link_id, len(failures))
        detail_text = "; ".join(f"{pid}: {why}" for pid, why in failures.items())
        raise FulfillmentError(f"취소 일부가 실패했습니다: {detail_text}")
