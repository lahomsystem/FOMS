"""네이버 주문에 붙일 만한 우리 주문을 찾는다."""

from __future__ import annotations

import logging
from collections.abc import Iterator
from datetime import timedelta
from typing import Any, Optional

from sqlalchemy.orm import Query, Session

from foms.areas.naver.queries.attach_candidates import (
    attachable_orders,
    matching_any,
    orders_by_id,
    received_since,
    with_address_containing,
    with_name_containing,
    with_phone,
)
from foms.areas.naver.service.claim_aggregate import recommended_relation
from foms.areas.naver.service.household_facts import (
    CANDIDATE_LIMIT,
    CANDIDATE_WINDOW_DAYS,
    NAME_SCAN_CAP,
    SCORE_ADDRESS_ONLY,
    SCORE_NAME_ADDRESS,
    SCORE_NAME_ONLY,
    SCORE_ORDERER_PHONE,
    SCORE_RECIPIENT_PHONE,
    SEARCH_LIMIT,
    SEARCH_MIN_LEN,
    SEARCH_SCAN_CAP,
    _name_match_key,
    _snapshot_keys,
    household_facts,
)
from foms.areas.naver.service.origin_facts import _naver_facts
from foms.areas.naver.service.repay_marks import stage_label
from foms.areas.naver.service.repay_reconcile import deposit_guidance
from foms.services.common.address_query import match_key as address_match_key, unit_address_key as _unit_address_key
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_dashboard_search import erp_order_dashboard_search_predicate
from foms.services.erp_display import erp_deposit_amount_from_structured, erp_shipping_price_from_structured
from foms.services.order_payment_history import last_deposit_changes
from foms.services.orders.soft_delete import read_order_trash
from foms.services.phone_search import normalize_phone_digits
from models import ExternalOrderLink, Order

logger = logging.getLogger("foms.services.integrations.naver_commerce.order_candidates")


def _order_block(order: Order) -> dict[str, Any]:
    """후보 줄에서 우리 주문의 칸."""
    trash = read_order_trash(order)
    return {
        "order_id": int(order.id),
        "customer_name": order.customer_name,
        "manager_name": (getattr(order, "manager_name", None) or "").strip() or None,
        "phone": order.phone,
        "address": order.address,
        "product": order.product,
        "received_date": order.received_date,
        "status": order.status,
        "status_label": stage_label(order.status),
        # 휴지통 주문도 보여 주되 화면이 붙이기 단추를 닫는다. 서버도 거절한다.
        "trashed": trash["trashed"],
        "trashed_at": trash["trashed_at_text"],
        "payment_amount": order.payment_amount,
    }


def _naver_block(facts: dict[str, Any], *, current_claim_code: str) -> dict[str, Any]:
    """후보 줄에서 이미 붙어 있는 네이버 결제의 칸.

    승인할 집의 ``link_id`` 는 반드시 옛 집의 줄이다. 지금 집의 줄을 넘기면 살아 있는 결제가
    환불되고 되돌릴 수 없다.
    """
    claim_code = facts.get("claim_code") or ""
    return {
        "naver_claim_code": claim_code,
        "naver_claim_label": facts.get("claim_label") or "",
        "current_claim_code": str(current_claim_code or ""),
        "recommended_relation": recommended_relation(
            current_claim_code=current_claim_code, candidate_claim_code=claim_code),
        "naver_canceled_count": int(facts.get("canceled") or 0),
        "naver_pending_count": int(facts.get("pending") or 0),
        "naver_alive_count": int(facts.get("alive") or 0),
        "naver_alive_rows": list(facts.get("alive_rows") or []),
        "naver_cancel_approve_groups": list(facts.get("naver_cancel_approve_groups") or []),
        "naver_return_approve_groups": list(facts.get("naver_return_approve_groups") or []),
        "naver_cancel_reasons": list(facts.get("cancel_reasons") or []),
    }


def _money_block(order: Order, *, old_amount: int, new_amount: int) -> dict[str, Any]:
    """후보 줄에서 금액을 견주는 칸. 견적이 없는 주문의 ``erp_total`` 은 ``None`` 이다."""
    document = order.structured_data if isinstance(order.structured_data, dict) else {}
    return {
        "naver_amount_total": old_amount,
        "new_amount_total": new_amount,
        "amount_delta": new_amount - old_amount,
        "erp_total": erp_shipping_price_from_structured(document),
        "erp_deposit": erp_deposit_amount_from_structured(document),
        # 누가 언제 예약금을 고쳤는지. :func:`_fill_deposit_changes` 가 채운다.
        "erp_deposit_changed": None,
    }


def _order_view(order: Order, *, score: int, reason: str,
                link_count: int, facts: Optional[dict[str, Any]] = None,
                new_amount: int = 0, current_claim_code: str) -> dict[str, Any]:
    """후보 주문 하나를 화면에 낼 표로 편다.

    Args:
        order: 후보 주문.
        score: 후보 점수. 직접 찾은 주문은 0 이다.
        reason: 무엇이 맞아서 걸렸는지.
        link_count: 이 주문에 붙어 있는 네이버 줄 수.
        facts: 그 줄들에서 모은 사실(:func:`_naver_facts`).
        new_amount: 붙이려는 집의 결제 금액 합.
        current_claim_code: 붙이려는 집의 클레임 집계 코드.
    """
    facts = facts or {}
    return {
        **_order_block(order),
        "score": score,
        "reason": reason,
        "naver_link_count": link_count,
        **_naver_block(facts, current_claim_code=current_claim_code),
        **_money_block(order, old_amount=int(facts.get("amount_total") or 0),
                       new_amount=int(new_amount or 0)),
    }


def _fill_deposit_changes(session: Session, views: list[dict[str, Any]]) -> None:
    """줄마다 예약금을 마지막으로 고친 사람과 때를 채운다."""
    changes = last_deposit_changes(session, [view["order_id"] for view in views])
    for view in views:
        view["erp_deposit_changed"] = changes.get(view["order_id"])


#: 후보 한 건: (주문 번호, 점수, 걸린 까닭).
Found = tuple[int, int, str]


def _found_by_phone(orders: Query, keys: dict[str, str], *, limit: int) -> Iterator[Found]:
    """받는 사람이나 주문한 사람의 전화가 같은 주문."""
    terms = [(keys["recipient_phone"], SCORE_RECIPIENT_PHONE, "수취인 전화 일치")]
    if keys["orderer_phone"] != keys["recipient_phone"]:
        terms.append((keys["orderer_phone"], SCORE_ORDERER_PHONE, "주문자 전화 일치"))
    for digits, score, reason in terms:
        if digits:
            for order in with_phone(orders, digits, limit=limit * 2):
                yield int(order.id), score, reason


def _found_by_name(orders: Query, keys: dict[str, str], *, link_id: Any) -> Iterator[Found]:
    """받는 사람 이름이 같은 주문. 주소까지 같으면 점수가 높다.

    DB 에서는 이름이 들어 있는 주문을 넓게 읽고, 다른 이름은 여기서 걸러 낸다.
    """
    name_key = _name_match_key(keys["name"])
    if not name_key:
        return
    same_name = [order for order in with_name_containing(orders, name_key, limit=NAME_SCAN_CAP)
                 if _name_match_key(order.customer_name) == name_key]
    if len(same_name) >= NAME_SCAN_CAP:
        logger.warning("[NAVER] 후보 이름 스캔 캡(%d) 도달 — link_id=%s name=%s",
                       NAME_SCAN_CAP, link_id, keys["name"])
    link_key = address_match_key(keys["address"])
    for order in same_name:
        if link_key and link_key == address_match_key(order.address):
            yield int(order.id), SCORE_NAME_ADDRESS, "이름·주소 일치"
        else:
            yield int(order.id), SCORE_NAME_ONLY, "수령인명만 일치"


def _found_by_address(orders: Query, keys: dict[str, str]) -> Iterator[Found]:
    """동호수까지 같은 집의 주문. 건물번호만 같으면 남의 집이 걸린다."""
    unit_key = _unit_address_key(keys["address"])
    if not unit_key:
        return
    # 도로명은 띄어쓰기가 제각각이라 앞마디로만 읽고 여기서 다시 견준다.
    for order in with_address_containing(orders, unit_key[0], limit=NAME_SCAN_CAP):
        if _unit_address_key(order.address) == unit_key:
            yield int(order.id), SCORE_ADDRESS_ONLY, "주소(동·호)만 일치"


def find_order_candidates(session: Session, link: ExternalOrderLink, *,
                          limit: int = CANDIDATE_LIMIT,
                          window_days: int = CANDIDATE_WINDOW_DAYS) -> list[dict[str, Any]]:
    """이 결제를 붙일 만한 기존 주문을 점수가 높은 것부터 준다. 고르는 것은 사람이다.

    Args:
        session: DB 세션.
        link: 붙이려는 네이버 연결 줄.
        limit: 돌려줄 후보 수.
        window_days: 최근 며칠 안에 만든 주문을 볼지.

    Returns:
        :func:`_order_view` 목록. 점수가 같으면 휴지통에 없는 주문, 최근 주문이 먼저다.
    """
    keys = _snapshot_keys(link.raw_snapshot)
    if not any(keys.values()):
        return []
    recent = received_since(attachable_orders(session, except_order_id=link.order_id),
                            now_utc_naive() - timedelta(days=window_days))
    scored: dict[int, tuple[int, str]] = {}
    # 점수가 높은 단서부터 찾으므로 먼저 걸린 까닭이 남는다.
    for found in (_found_by_phone(recent, keys, limit=limit),
                  _found_by_name(recent, keys, link_id=getattr(link, "id", None)),
                  _found_by_address(recent, keys)):
        for order_id, score, reason in found:
            scored.setdefault(order_id, (score, reason))
    if not scored:
        return []

    orders = orders_by_id(session, list(scored))
    facts = _naver_facts(session, list(scored), with_approve=True)
    current = household_facts(session, link)
    views = [
        _order_view(orders[order_id], score=score, reason=reason,
                    link_count=int(facts.get(order_id, {}).get("link_count") or 0),
                    facts=facts.get(order_id), new_amount=current["amount_total"],
                    current_claim_code=current["claim_code"])
        for order_id, (score, reason) in scored.items()
        if order_id in orders
    ]
    _fill_deposit_changes(session, views)
    views.sort(key=lambda row: (-row["score"], row["trashed"], -row["order_id"]))
    return views[:limit]


def _search_reason(order: Order, *, text: str, digits: str) -> str:
    """직접 찾은 주문이 무엇이 맞아서 걸렸는지 말한다.

    Args:
        order: 찾은 주문.
        text: 사람이 친 글.
        digits: 그 글에서 뽑은 숫자.
    """
    if digits and str(order.id) == digits:
        return "주문번호 일치"
    order_digits = (order.erp_phone_digits or normalize_phone_digits(order.phone) or "")
    if digits and digits in order_digits:
        return "전화 일치"
    needle = text.casefold()
    if needle and needle in (order.customer_name or "").casefold():
        return "이름 일치"
    if needle and needle in (order.address or "").casefold():
        return "주소 일치"
    # 주문 문서 쪽에서 걸리면 어느 칸인지 모른다. 모르는 것을 지어내지 않는다.
    return "검색 일치"


def _search_clauses(text: str) -> tuple[list[Any], str, bool]:
    """사람이 친 글을 찾을 조건으로 바꾼다.

    주문 화면의 찾기와 같은 조건을 쓰되 이름 · 전화 · 주소만 본다. 담당자나 품목까지 열면
    상관없는 주문이 붙일 후보로 뜬다.

    Returns:
        ``(조건, 숫자, 너무 짧은지)``. 너무 짧으면 조건이 비어 있고 찾지 않는다.
    """
    # 네 자리가 넘는 숫자는 전화로만 찾으므로 주문번호를 따로 더한다. 앞의 # 은 떼고 읽는다.
    bare = text.lstrip("#").strip()
    order_no = int(bare) if bare.isdigit() and len(bare) <= 10 else 0
    if not 0 < order_no <= 2_000_000_000:
        order_no = 0
    if len(text) < SEARCH_MIN_LEN and not order_no:
        # 한 글자로 찾으면 주문을 모두 훑게 된다. 주문번호는 정확히 하나만 찾아 괜찮다.
        return [], "", True

    clauses: list[Any] = []
    if len(text) >= SEARCH_MIN_LEN:
        clauses.append(erp_order_dashboard_search_predicate(f"%{text}%",
                                                            customer_contact_only=True,
                                                            raw_query=text))
    if order_no:
        clauses.append(Order.id == order_no)
    return clauses, (normalize_phone_digits(text) or ""), False


def _search_views(session: Session, link: ExternalOrderLink, orders: list[Order], *,
                  text: str, digits: str) -> list[dict[str, Any]]:
    """찾은 주문을 후보와 같은 꼴로 편다. 예약금 안내(``deposit``)가 더 붙는다.

    Args:
        session: DB 세션.
        link: 붙이려는 네이버 연결 줄.
        orders: 화면에 낼 주문.
        text: 사람이 친 글.
        digits: 그 글에서 뽑은 숫자.
    """
    facts = _naver_facts(session, [int(order.id) for order in orders], with_approve=True)
    current = household_facts(session, link)
    new_amount = current["amount_total"]
    views = []
    for order in orders:
        view = _order_view(order, score=0,
                           reason=_search_reason(order, text=text, digits=digits),
                           link_count=int(facts.get(int(order.id), {}).get("link_count") or 0),
                           facts=facts.get(int(order.id)), new_amount=new_amount,
                           current_claim_code=current["claim_code"])
        view["deposit"] = {
            relation: deposit_guidance(order, new_amount=new_amount, relation=relation,
                                       current_claim_code=current["claim_code"])
            for relation in ("REPAY", "ADDON")
        }
        views.append(view)
    _fill_deposit_changes(session, views)
    return views


def search_orders_for_attach(session: Session, link: ExternalOrderLink, *, query: str,
                             limit: int = SEARCH_LIMIT) -> dict[str, Any]:
    """붙일 주문을 사람이 직접 찾는다. 읽기만 하고 붙이지는 않는다.

    Args:
        session: DB 세션.
        link: 붙이려는 네이버 연결 줄.
        query: 사람이 친 글(이름 · 전화 · 주문번호).
        limit: 돌려줄 주문 수.

    Returns:
        ``{"query", "rows", "truncated", "too_short"}``. ``rows`` 는 후보와 같은 꼴이다.
        ``too_short`` 는 글이 짧아 아예 찾지 않았다는 뜻이다.
    """
    text = str(query or "").strip()
    clauses, digits, too_short = _search_clauses(text)
    if too_short:
        return {"query": text, "rows": [], "truncated": False, "too_short": True}
    found = matching_any(attachable_orders(session, except_order_id=link.order_id), clauses,
                         limit=SEARCH_SCAN_CAP)  # perf-ok: 사람이 한 번 누르는 찾기
    if not found:
        return {"query": text, "rows": [], "truncated": False, "too_short": False}
    # 주문번호를 그대로 쳤으면 그 주문이 첫 줄이다. 나머지는 최근 차례 그대로 둔다.
    found.sort(key=lambda order: not (digits and str(order.id) == digits))
    shown = found[:limit]
    return {"query": text, "rows": _search_views(session, link, shown, text=text, digits=digits),
            "truncated": len(found) > len(shown), "too_short": False}
