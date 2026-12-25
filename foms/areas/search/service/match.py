"""주문 한 건이 검색어에 맞는지 가린다(이름 · 전화 · 주소 · 초성)."""

from __future__ import annotations

from typing import Any

from foms.areas.search.schemas.terms import _compact, _search_tokens, _to_chosung, is_chosung_query
from foms.services.erp_display import _ensure_dict, _normalize_for_search
from foms.services.phone_search import extract_phone_digit_query, normalize_phone_digits
from models import Order


def matches_query(haystack: str | None, query: str) -> bool:
    """Substring or chosung-prefix match."""
    if not query.strip():
        return False
    compact_h = _compact(haystack)
    compact_q = _compact(query)
    if not compact_h or not compact_q:
        return False
    if is_chosung_query(query):
        return _to_chosung(compact_h).startswith(compact_q)
    return compact_q in compact_h


def _order_customer_name(order: Order) -> str:
    sd = _ensure_dict(order.structured_data)
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    for candidate in (customer.get("name"), order.customer_name):
        text = _normalize_for_search(candidate)
        if text:
            return text
    return _normalize_for_search(order.customer_name)


def _order_phone(order: Order) -> str:
    sd = _ensure_dict(order.structured_data)
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    customer = parties.get("customer") if isinstance(parties.get("customer"), dict) else {}
    return _normalize_for_search(customer.get("phone") or order.phone)


def _order_address(order: Order) -> str:
    """Display address from structured_data site paths, then Order column."""
    sd = _ensure_dict(order.structured_data)
    site = sd.get("site") if isinstance(sd.get("site"), dict) else {}
    for candidate in (
        site.get("address_full"),
        site.get("address_main"),
        order.address,
    ):
        text = _normalize_for_search(candidate)
        if text and text not in {"-", "ERP Order"}:
            return text[:120]
    return ""


def _format_contact_subtitle(phone: str, address: str) -> str:
    """Single-line fallback subtitle: phone · address."""
    parts = [part for part in (phone, address) if part]
    return " · ".join(parts)


def _matches_phone(phone: str | None, erp_phone_digits: str | None, query: str) -> bool:
    """Match formatted phone text or indexed digit column."""
    if matches_query(phone, query):
        return True
    digits_q = extract_phone_digit_query(query)
    if not digits_q:
        return False
    digits_h = erp_phone_digits or normalize_phone_digits(phone)
    return bool(digits_h and digits_q in digits_h)


def _order_extra_text_fields(order: Order) -> list[str]:
    """
    structured_data 가시 경로 텍스트 — SQL 후보(erp_order_dashboard_search_predicate)와
    분류기 필드 폭을 일치시킨다.

    SQL은 SD parties.manager/orderer/buyer·site 주소·items 상품명·일정 날짜까지 후보로
    뽑지만 분류기가 레거시 컬럼만 보면 SD에만 값이 있는 ERP 주문이 조용히 탈락한다.
    """
    sd = _ensure_dict(order.structured_data)
    parties = sd.get("parties") if isinstance(sd.get("parties"), dict) else {}
    site = sd.get("site") if isinstance(sd.get("site"), dict) else {}
    schedule = sd.get("schedule") if isinstance(sd.get("schedule"), dict) else {}
    manager = parties.get("manager") if isinstance(parties.get("manager"), dict) else {}
    orderer = parties.get("orderer") if isinstance(parties.get("orderer"), dict) else {}
    buyer = parties.get("buyer") if isinstance(parties.get("buyer"), dict) else {}
    measurement = schedule.get("measurement") if isinstance(schedule.get("measurement"), dict) else {}
    construction = schedule.get("construction") if isinstance(schedule.get("construction"), dict) else {}
    fields: list[Any] = [
        manager.get("name"),
        orderer.get("name"),
        buyer.get("name"),
        buyer.get("phone"),
        site.get("address_full"),
        site.get("address_main"),
        measurement.get("date"),
        construction.get("date"),
    ]
    items = sd.get("items") if isinstance(sd.get("items"), list) else []
    for item in items:
        if isinstance(item, dict):
            fields.append(item.get("product_name"))
            fields.append(item.get("name"))
    return [str(value) for value in fields if value]


def _all_words_in(words: list[str], fields: list[str], *, phone_of: Order | None = None) -> bool:
    """낱말마다 맞는 칸이 하나라도 있는지. ``phone_of`` 를 주면 그 주문의 전화번호도 칸으로 친다."""
    return all(
        any(matches_query(field, word) for field in fields)
        or (phone_of is not None and _matches_phone(_order_phone(phone_of), phone_of.erp_phone_digits, word))
        for word in words
    )


def _has_drawing(order: Order) -> bool:
    """도면 단계이거나 도면 자료가 붙은 주문인지."""
    stage = (order.erp_stage_code or order.status or "").upper()
    if stage == "D. 도면" or "DRAWING" in stage:
        return True
    return bool(order.blueprint_image_url or _ensure_dict(order.structured_data).get("drawing"))


def _classify_order_hit(order: Order, query: str) -> set[str]:
    """주문이 걸리는 묶음(customer · order · drawing). 하나도 맞지 않으면 빈 집합.

    낱말이 여럿이면 한 묶음이 보는 칸들 안에 모든 낱말이 있어야 하고, 낱말의 차례는 따지지 않는다.
    화면에 보이는 칸만 본다. 주문 문서를 통째로 뒤지면 시각이나 금액 같은 숫자에 엉뚱한 주문이 걸린다.
    """
    words = _search_tokens(query) or [query]
    customer = _order_customer_name(order)
    number = str(order.id)
    goods = [order.product, *_order_extra_text_fields(order)]
    order_fields = [number, order.address, order.manager_name, *goods]
    groups: set[str] = set()
    if _all_words_in(words, [customer], phone_of=order):
        groups.add("customer")
    if _all_words_in(words, order_fields):
        groups.add("order")
    if _has_drawing(order) and (_all_words_in(words, [customer, number]) or _all_words_in(words, goods)):
        groups.add("drawing")
    # "이름 + 주소" 처럼 낱말이 서로 다른 묶음의 칸에 걸리면 위에서는 빠진다. 모든 칸을 한데 놓고 다시 본다.
    if not groups and len(words) > 1 and _all_words_in(words, [customer, *order_fields], phone_of=order):
        groups.add("customer")
    return groups
