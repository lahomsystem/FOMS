"""붙인 네이버 주문의 결제를 추가 결제로 적고 지운다."""

from __future__ import annotations

import copy
import hashlib
import logging
from collections.abc import Callable
from datetime import datetime
from typing import Any, Optional

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from foms.areas.naver.service.constants import LINKED_MARKER_KEY
from foms.areas.naver.service.link_summary import summarize_snapshot
from foms.areas.naver.service.order_fields import build_payment_info
from foms.services.erp_display import erp_deposit_amount_from_structured
from foms.services.orders.revision import execute_order_mutation
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.promotion")

#: 기존 주문에 붙일 수 있는 관계. ``NEW`` 는 붙이기가 아니라 주문 생성 경로다.
ATTACHABLE_RELATIONS = ("ADDON", "REPAY")

#: 추가결제 기록이 사는 자리. 기록만 하고 출고가와 잔금은 바꾸지 않는다.
EXTRA_PAYMENTS_KEY = "extra_payments"

#: 네이버 결제를 처음 붙이기 전에 있던 예약금. 네이버 창은 이 값에 네이버 결제액을 더해 예약금을 안내한다.
#: 이 값이 없으면 네이버 밖에서 받은 돈이 안내에서 빠진다.
NAVER_DEPOSIT_BASE_KEY = "naver_deposit_base"


def _extra_payment_entry(link: ExternalOrderLink, *, relation: str,
                         actor_user_id: Optional[int], now: datetime) -> dict[str, Any]:
    """링크 1건을 추가결제 기록 항목으로 만든다.

    Args:
        link: 붙이는 수집 링크.
        relation: ``ADDON`` 또는 ``REPAY``.
        actor_user_id: 누른 사람.
        now: 기록 시각(UTC naive).

    Returns:
        ``pricing.extra_payments`` 에 append 할 dict.
    """
    summary = summarize_snapshot(link.raw_snapshot)
    payment = build_payment_info(link.raw_snapshot or {})
    return {
        "external_id": link.external_id,
        "external_order_no": link.external_order_no,
        "relation": relation,
        "amount": summary["amount"] or 0,
        "product": summary["product"],
        "paid_at": payment["paid_at"][:16],
        "recorded_by": actor_user_id,
        "recorded_at": now.isoformat(),
    }


def _append_payments(existing: list[Any], links: list[ExternalOrderLink], *, relation: str,
                     actor_user_id: Optional[int], now: datetime) -> int:
    """아직 적지 않은 결제만 목록 뒤에 더하고, 더한 수를 돌려준다."""
    known = {str(row.get("external_id")) for row in existing if isinstance(row, dict)}
    added = 0
    for link in links:
        if str(link.external_id) in known:
            continue
        existing.append(_extra_payment_entry(link, relation=relation,
                                             actor_user_id=actor_user_id, now=now))
        known.add(str(link.external_id))
        added += 1
    return added


def _apply_extra_payments(order: Order, links: list[ExternalOrderLink], *, relation: str,
                          actor_user_id: Optional[int], now: datetime,
                          stamp_base: bool = False) -> int:
    """붙인 상품주문의 결제 금액을 주문 문서에 적는다. 같은 상품주문은 한 번만 적는다.

    Args:
        stamp_base: 네이버 결제가 처음 붙는가. 그러면 지금 예약금을 :data:`NAVER_DEPOSIT_BASE_KEY` 에
            한 번만 적는다. 다시 적으면 사람이 이미 올려 둔 예약금이 두 번 더해진다.

    Returns:
        새로 적은 결제 수.
    """
    data = copy.deepcopy(order.structured_data or {})
    pricing = data.get("pricing")
    if not isinstance(pricing, dict):
        pricing = {}
    existing = pricing.get(EXTRA_PAYMENTS_KEY)
    if not isinstance(existing, list):
        existing = []

    based = stamp_base and not isinstance(pricing.get(NAVER_DEPOSIT_BASE_KEY), int)
    if based:
        pricing[NAVER_DEPOSIT_BASE_KEY] = int(
            erp_deposit_amount_from_structured(order.structured_data or {}) or 0)

    added = _append_payments(existing, links, relation=relation,
                             actor_user_id=actor_user_id, now=now)
    if not (added or based):
        return 0

    pricing[EXTRA_PAYMENTS_KEY] = existing
    data["pricing"] = pricing
    order.structured_data = data
    flag_modified(order, "structured_data")
    return added


def _stamp_link_marker(order: Optional[Order]) -> bool:
    """주문에 네이버 결제가 붙어 있다는 표시를 켠다. 이 표시가 있어야 주문 화면에 네이버 창이 나온다.

    주문이 어디서 들어왔는지를 뜻하는 ``source`` 는 건드리지 않는다. 직접 등록한 주문이 네이버에서
    들어온 주문으로 둔갑한다.

    Returns:
        이번에 새로 켰으면 True.
    """
    if order is None:
        return False
    data = order.structured_data
    if isinstance(data, dict) and data.get(LINKED_MARKER_KEY):
        return False
    updated = copy.deepcopy(data) if isinstance(data, dict) else {}
    updated[LINKED_MARKER_KEY] = True
    order.structured_data = updated
    flag_modified(order, "structured_data")
    logger.info("[NAVER] 네이버 도크 게이트 각인 order=%s", getattr(order, "id", None))
    return True


def _drop_extra_payments(order: Optional[Order], links: list[ExternalOrderLink]) -> int:
    """붙이기를 되돌릴 때 적어 둔 결제를 주문 문서에서 지우고, 지운 수를 돌려준다."""
    if order is None:
        return 0
    data = copy.deepcopy(order.structured_data or {})
    pricing = data.get("pricing")
    if not isinstance(pricing, dict):
        return 0
    rows = pricing.get(EXTRA_PAYMENTS_KEY)
    if not isinstance(rows, list) or not rows:
        return 0

    drop = {str(link.external_id) for link in links}
    kept = [row for row in rows
            if not (isinstance(row, dict) and str(row.get("external_id")) in drop)]
    removed = len(rows) - len(kept)
    if not removed:
        return 0

    pricing[EXTRA_PAYMENTS_KEY] = kept
    data["pricing"] = pricing
    order.structured_data = data
    flag_modified(order, "structured_data")
    return removed


def _mutation_hashes(*parts: Any) -> str:
    """주문 변경 기록에 남길 sha256 값을 만든다."""
    raw = "|".join(str(part) for part in parts)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _change_order(session: Session, order_id: int, *, actor_user_id: Optional[int],
                  policy_id: str, scope_hash: str, request_hash: str,
                  change: Callable[[Order], int]) -> int:
    """주문을 잠그고 ``change`` 로 고친 뒤 변경 기록을 남긴다. ``change`` 가 센 수를 돌려준다."""
    counts: list[int] = []

    def _mutate(sess: Session, orders: list[Order]) -> dict[int, list[str]]:
        target = orders[0]
        counts.append(change(target))
        sess.flush()
        return {target.id: [f"ORDER_DETAIL:{target.id}", "ORDERS_INDEX"]}

    execute_order_mutation(
        session,
        actor_user_id=int(actor_user_id or 0),
        policy_id=policy_id,
        order_ids=[int(order_id)],
        scope_hash=scope_hash,
        request_hash=request_hash,
        mutation=_mutate,
    )
    return counts[-1] if counts else 0


def _external_ids(links: list[ExternalOrderLink]) -> str:
    """상품주문번호를 차례대로 이은 글."""
    return ",".join(sorted(str(row.external_id) for row in links))


def _record_extra_payments(session: Session, *, order_id: int,
                           links: list[ExternalOrderLink], relation: str,
                           actor_user_id: Optional[int], now: datetime,
                           stamp_base: bool = False) -> int:
    """붙인 결제를 주문에 적고 변경 기록을 남긴다. commit 은 부른 쪽이 한다.

    Args:
        stamp_base: 네이버 결제가 처음 붙는가(:func:`_apply_extra_payments`).

    Returns:
        새로 적은 결제 수.
    """
    return _change_order(
        session, order_id,
        actor_user_id=actor_user_id,
        policy_id="NAVER_EXTRA_PAYMENT_RECORD",
        scope_hash=_mutation_hashes("naver-attach", order_id),
        request_hash=_mutation_hashes(order_id, relation, _external_ids(links)),
        change=lambda order: _apply_extra_payments(
            order, links, relation=relation, actor_user_id=actor_user_id, now=now,
            stamp_base=stamp_base),
    )


def _erase_extra_payments(session: Session, *, order_id: Optional[int],
                          links: list[ExternalOrderLink],
                          actor_user_id: Optional[int]) -> int:
    """붙일 때 적은 결제를 지우고 변경 기록을 남긴다. commit 은 부른 쪽이 한다.

    Returns:
        지운 결제 수. 붙어 있던 주문이 없으면 0.
    """
    if not order_id:
        return 0
    return _change_order(
        session, order_id,
        actor_user_id=actor_user_id,
        policy_id="NAVER_EXTRA_PAYMENT_ERASE",
        scope_hash=_mutation_hashes("naver-detach", order_id),
        request_hash=_mutation_hashes(order_id, _external_ids(links)),
        change=lambda order: _drop_extra_payments(order, links),
    )
