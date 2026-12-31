"""주문 문서에서 견적서에 실을 줄과 금액을 뽑는다."""

from __future__ import annotations

from foms.core.company import current_company
from foms.services.estimate_service import (
    _balance_after_payments,
    _extract_deposit_amount,
    _extract_discount_amount,
    _extract_free_input_amount,
    _extract_free_input_text,
    _item_price,
    _parse_free_input_lines,
    _parse_money_amount,
    resolve_manager_phone_from_measurement_settings,
)
from models import Order


def _format_spec_rows(item: dict) -> str:
    """규격이 여러 줄이면 줄마다 `가로x깊이x높이` 로 적는다."""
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
    """제2공장 계약이라 결제 계좌와 공급자를 따로 쓰는 주문인지."""
    flags = structured_data.get("flags") or {}
    if not isinstance(flags, dict):
        return False
    return _coerce_bool(flags.get("factory2"))


def _people(order: Order, structured_data: dict) -> dict:
    """견적서 머리에 싣는 손님 · 담당 · 시공일. 문서에 없으면 주문 칸의 값을 쓴다."""
    parties = structured_data.get("parties", {})
    customer = parties.get("customer", {})
    manager = parties.get("manager", {})
    manager_name = manager.get("name") or order.manager_name or ""
    # 실측 설정에 적힌 전화가 주문에 적힌 것보다 먼저다.
    manager_phone = resolve_manager_phone_from_measurement_settings(manager_name) or str(manager.get("phone") or "").strip()
    orderer_name = str(parties.get("orderer", {}).get("name") or "")
    return {
        "customer_name": customer.get("name") or order.customer_name or "",
        "customer_phone": customer.get("phone") or order.phone or "",
        "site_address": structured_data.get("site", {}).get("address_full") or order.address or "",
        "construction_date": (structured_data.get("schedule", {}).get("construction") or {}).get("date"),
        "manager_name": manager_name,
        "manager_phone": manager_phone,
        "is_lahom": current_company().brand_keyword in orderer_name,
    }


def _order_items(structured_data: dict) -> list[dict]:
    """주문 품목을 견적 줄로 바꾼다."""
    rows = []
    for item in structured_data.get("items") or []:
        if not isinstance(item, dict):
            continue
        quantity = int(item.get("quantity") or 1)
        unit_price = _item_price(item.get("price"))
        rows.append(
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
    return rows


def _free_input(structured_data: dict) -> tuple[list[dict], int]:
    """자유 입력 줄과 그 합. 줄의 합보다 큰 금액이 적혀 있으면 모자란 만큼을 '추가' 한 줄로 채운다."""
    lines = _parse_free_input_lines(_extract_free_input_text(structured_data))
    amount = _extract_free_input_amount(structured_data)
    lines_amount = sum(int(row.get("amount") or 0) for row in lines)
    if amount <= 0 and lines_amount > 0:
        amount = lines_amount
    elif amount > 0 and not lines:
        lines = [{"label": "추가", "amount": int(amount)}]
    elif amount > lines_amount > 0:
        lines.append({"label": "추가", "amount": int(amount - lines_amount)})
    return lines, amount


def _totals(structured_data: dict, items_subtotal: int, free_input_amount: int) -> dict:
    """출고가는 할인만 빼고, 잔금은 예약금까지 뺀다."""
    total_amount = items_subtotal + free_input_amount
    deposit_amount = _extract_deposit_amount(structured_data)
    discount_amount = _extract_discount_amount(structured_data)
    balance_amount = _balance_after_payments(total_amount, deposit_amount, discount_amount)
    return {
        "total_amount": total_amount,
        "shipping_price": max(0, total_amount - int(discount_amount or 0)),
        "deposit_amount": int(deposit_amount or 0),
        "discount_amount": int(discount_amount or 0),
        "balance_amount": balance_amount,
        "final_amount": balance_amount,
    }


def extract_estimate_data_from_order(order: Order) -> dict:
    """주문 하나로 견적서 한 장에 실을 값을 만든다."""
    structured_data = order.structured_data or {}
    items = _order_items(structured_data)
    manual_rows = _extract_estimate_manual_rows(structured_data, len(items))
    manual_total = sum(int(row.get("amount_value") or 0) for row in manual_rows if row.get("affects_total"))
    items_subtotal = sum(item["amount"] for item in items) + manual_total
    free_input_lines, free_input_amount = _free_input(structured_data)
    return {
        **_people(order, structured_data),
        "items": _merge_estimate_manual_rows(items, manual_rows),
        "estimate_preview": {"manual_rows": manual_rows},
        "items_subtotal": items_subtotal,
        "free_input_lines": free_input_lines,
        "free_input_amount": int(free_input_amount or 0),
        **_totals(structured_data, items_subtotal, free_input_amount),
        "factory2": is_factory2_order(structured_data),
    }
