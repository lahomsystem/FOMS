"""주문 문서에서 견적서에 실을 줄과 금액을 뽑는다."""

from __future__ import annotations

from foms.services.estimate_service import (
    _balance_after_payments,
    _extract_deposit_amount,
    _extract_discount_amount,
    _extract_free_input_amount,
    _extract_free_input_text,
    _parse_free_input_lines,
    _parse_money_amount,
    resolve_manager_phone_from_measurement_settings,
)
from models import Order


def _format_spec_rows(item: dict) -> str:
    """Build a multiline spec string from ``spec_rows`` when present."""
    spec_rows = item.get("spec_rows") or []
    if not spec_rows:
        return item.get("spec") or ""

    lines = []
    for row in spec_rows:
        w = str(row.get("spec_width") or row.get("w") or "").strip()
        d = str(row.get("spec_depth") or row.get("d") or "").strip()
        h = str(row.get("spec_height") or row.get("h") or "").strip()
        parts = [part for part in [w, d, h] if part]
        if parts:
            lines.append("x".join(parts))

    return "\n".join(lines) if lines else (item.get("spec") or "")


def _coerce_manual_row_after_index(value, item_count: int) -> int:
    try:
        after_index = int(value)
    except (TypeError, ValueError):
        after_index = item_count - 1
    return max(-1, min(after_index, item_count - 1))


def _coerce_bool(value) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return value != 0
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "y", "on"}
    return False


def _extract_estimate_manual_rows(structured_data: dict, item_count: int) -> list[dict]:
    preview = structured_data.get("estimate_preview") or {}
    if not isinstance(preview, dict):
        return []
    raw_rows = preview.get("manual_rows") or []
    if not isinstance(raw_rows, list):
        return []

    rows = []
    for idx, raw_row in enumerate(raw_rows):
        if not isinstance(raw_row, dict):
            continue
        row_id = str(raw_row.get("id") or f"manual_{idx + 1}").strip() or f"manual_{idx + 1}"
        amount_raw = str(raw_row.get("amount") or "").strip()
        rows.append(
            {
                "id": row_id,
                "after_index": _coerce_manual_row_after_index(
                    raw_row.get("after_index"),
                    item_count,
                ),
                "product_name": str(raw_row.get("product_name") or "").strip(),
                "spec": str(raw_row.get("spec") or "").strip(),
                "color": str(raw_row.get("color") or "").strip(),
                "quantity": str(raw_row.get("quantity") or "").strip(),
                "amount": amount_raw,
                "amount_value": _parse_money_amount(amount_raw),
                "affects_total": _coerce_bool(raw_row.get("affects_total")),
            }
        )
    return rows


def _manual_row_to_estimate_item(row: dict) -> dict:
    return {
        "product_name": row.get("product_name") or "",
        "spec": row.get("spec") or "",
        "color": row.get("color") or "",
        "option_detail": "",
        "quantity": row.get("quantity") or "",
        "unit_price": int(row.get("amount_value") or 0),
        "amount": int(row.get("amount_value") or 0),
        "source": "manual",
        "manual_row_id": row.get("id") or "",
        "after_index": int(row.get("after_index", -1)),
        "affects_total": bool(row.get("affects_total")),
        "amount_raw": row.get("amount") or "",
    }


def _merge_estimate_manual_rows(estimate_items: list[dict], manual_rows: list[dict]) -> list[dict]:
    if not manual_rows:
        return estimate_items

    grouped: dict[int, list[dict]] = {}
    for row in manual_rows:
        grouped.setdefault(int(row.get("after_index", -1)), []).append(
            _manual_row_to_estimate_item(row)
        )

    merged = []
    merged.extend(grouped.get(-1, []))
    for idx, item in enumerate(estimate_items):
        merged.append(item)
        merged.extend(grouped.get(idx, []))
    return merged


def is_factory2_order(structured_data: dict) -> bool:
    """structured_data.flags.factory2 — 라홈시스템 계약 전용 결제계좌 사용 여부."""
    flags = structured_data.get("flags") or {}
    if not isinstance(flags, dict):
        return False
    return _coerce_bool(flags.get("factory2"))


def extract_estimate_data_from_order(order: Order) -> dict:
    """Extract estimate-friendly data from an order's structured data."""
    sd = order.structured_data or {}
    parties = sd.get("parties", {})
    customer = parties.get("customer", {})
    manager = parties.get("manager", {})
    site = sd.get("site", {})
    schedule = sd.get("schedule", {})

    customer_name = customer.get("name") or order.customer_name or ""
    customer_phone = customer.get("phone") or order.phone or ""
    site_address = site.get("address_full") or order.address or ""
    construction_date = (schedule.get("construction") or {}).get("date")
    manager_name = manager.get("name") or order.manager_name or ""
    manager_phone = str(manager.get("phone") or "").strip()
    resolved_phone = resolve_manager_phone_from_measurement_settings(manager_name)
    if resolved_phone:
        manager_phone = resolved_phone

    orderer = parties.get("orderer", {})
    orderer_name = str(orderer.get("name") or "")
    is_lahom = "라홈" in orderer_name

    raw_items = sd.get("items") or []
    estimate_items = []
    for item in raw_items:
        if not isinstance(item, dict):
            continue
        quantity = int(item.get("quantity") or 1)
        unit_price = int(item.get("price") or 0)
        estimate_items.append(
            {
                "product_name": item.get("product_name") or "",
                "spec": _format_spec_rows(item),
                "color": item.get("color") or "상담",
                "option_detail": item.get("option_detail") or "",
                "quantity": quantity,
                "unit_price": unit_price,
                "amount": unit_price * quantity,
            }
        )

    manual_rows = _extract_estimate_manual_rows(sd, len(estimate_items))
    manual_total = sum(
        int(row.get("amount_value") or 0)
        for row in manual_rows
        if row.get("affects_total")
    )
    merged_items = _merge_estimate_manual_rows(estimate_items, manual_rows)

    items_subtotal = sum(item["amount"] for item in estimate_items) + manual_total
    free_input_text = _extract_free_input_text(sd)
    free_input_lines = _parse_free_input_lines(free_input_text)
    free_input_amount = _extract_free_input_amount(sd)
    lines_amount = sum(int(row.get("amount") or 0) for row in free_input_lines)
    if free_input_amount <= 0 and lines_amount > 0:
        free_input_amount = lines_amount
    elif free_input_amount > 0 and not free_input_lines:
        free_input_lines = [{"label": "추가", "amount": int(free_input_amount)}]
    elif free_input_amount > lines_amount > 0:
        free_input_lines.append(
            {
                "label": "추가",
                "amount": int(free_input_amount - lines_amount),
            }
        )
    total_amount = items_subtotal + free_input_amount
    deposit_amount = _extract_deposit_amount(sd)
    discount_amount = _extract_discount_amount(sd)
    balance_amount = _balance_after_payments(total_amount, deposit_amount, discount_amount)
    # 출고가(grand total): 품목합 + 자유입력(배송 등) - 할인. 예약금은 빼지 않는다.
    # total_amount == items_subtotal + free_input_amount 이므로 아래는 SPEC 공식과 동일.
    shipping_price = max(0, total_amount - int(discount_amount or 0))

    return {
        "customer_name": customer_name,
        "customer_phone": customer_phone,
        "site_address": site_address,
        "construction_date": construction_date,
        "manager_name": manager_name,
        "manager_phone": manager_phone,
        "is_lahom": is_lahom,
        "items": merged_items,
        "estimate_preview": {"manual_rows": manual_rows},
        "items_subtotal": items_subtotal,
        "free_input_lines": free_input_lines,
        "free_input_amount": int(free_input_amount or 0),
        "total_amount": total_amount,
        "shipping_price": shipping_price,
        "deposit_amount": int(deposit_amount or 0),
        "discount_amount": int(discount_amount or 0),
        "balance_amount": balance_amount,
        "final_amount": balance_amount,
        "factory2": is_factory2_order(sd),
    }
