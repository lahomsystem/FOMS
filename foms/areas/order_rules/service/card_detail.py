"""휴대폰 주문 상세의 품목 · 금액 · 첨부를 만든다."""

from __future__ import annotations

from typing import Any

from foms.core.files import file_download_url
from foms.areas.order_rules.queries.card_files import detail_attachments
from foms.areas.order_rules.service.card_attachments import (
    attachment_full_view_url,
    attachment_small_url,
    attachment_thumbnail_url,
    group_attachments_by_item_index,
    mobile_attachment_categories,
)
from foms.areas.order_rules.service.display_fields import (
    erp_payment_amount_from_structured,
    erp_shipping_price_from_structured,
)
from foms.services.drawing_confirm_cleanup import load_structured_data_by_order
from foms.services.error_logging import log_handled_exception
from foms.services.estimate_service import (
    _balance_after_payments,
    _extract_deposit_amount,
    _extract_discount_amount,
    _extract_free_input_amount,
    _overpaid_after_payments,
)
from foms.services.orders.drawing_confirm_partial_view import cancel_label


def mobile_product_items(
    sd: dict,
    attachments: list[dict[str, Any]] | None = None,
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """휴대폰 주문 상세의 제품 줄(눌러서 펼친다)."""
    items = sd.get("items") or []
    if not isinstance(items, list):
        return []
    raw_items = [raw for raw in items[:limit] if isinstance(raw, dict)]
    item_count = len(raw_items)
    collapse_all = item_count > 1
    att_by_index, _common = group_attachments_by_item_index(
        attachments or [],
        item_count=item_count,
    )
    return [
        _product_row(idx, raw, att_by_index, collapse_all)
        for idx, raw in enumerate(raw_items)
    ]


def _product_row(
    idx: int, raw: dict, att_by_index: dict, collapse_all: bool
) -> dict[str, Any]:
    """품목 하나를 접었다 펴는 줄 하나로 만든다."""
    name = raw.get("product_name") or raw.get("name") or f"항목 {idx + 1}"
    spec = " × ".join(
        str(raw.get(k) or "").strip()
        for k in ("spec_width", "spec_depth", "spec_height", "width", "depth", "height")
        if raw.get(k)
    )
    price_label = _price_label(raw.get("price"))
    summary_bits = [p for p in (spec, price_label if price_label != "-" else None) if p]
    size_label = spec or str(
        raw.get("standard") or raw.get("spec") or raw.get("규격") or ""
    ).strip()
    return {
        "index": idx + 1,
        "title": str(name),
        "size": size_label or "-",
        "internal": raw.get("internal") or raw.get("interior") or "-",
        "color": raw.get("color") or "-",
        "option_detail": raw.get("option_detail") or raw.get("option") or "-",
        "handle": raw.get("handle") or "-",
        "misc": raw.get("misc") or raw.get("install_notes") or "-",
        "extra_input": str(raw.get("extra_input") or "").strip() or "-",
        "price_label": price_label,
        "cancel_label": cancel_label(raw),  # 취소 품목 배지
        "summary": " · ".join(summary_bits) if summary_bits else str(name),
        "collapsed_default": collapse_all,
        "attachments": att_by_index.get(idx, []),
        "attachment_categories": mobile_attachment_categories(att_by_index.get(idx, [])),
    }


def _price_label(price_raw: Any) -> str:
    """품목 금액 글. 비었으면 "-", 숫자로 못 읽으면 적힌 그대로."""
    if price_raw in (None, ""):
        return "-"
    try:
        return f"{int(float(price_raw)):,}원"
    except (TypeError, ValueError):
        return str(price_raw)


def mobile_amount_summary(sd: dict) -> dict[str, Any]:
    """Amount KV block for mobile detail (출고가, deposit, balance).

    읽기전용 요약이므로 표시 금액은 출고가(shipping_price = 품목합 + 자유입력 - 할인)로
    통일하고, 별도 '할인' 라인은 출고가에 흡수해 숨긴다(discount_label=None).

    잔금은 서버 계산식(orders/structured_form_projection.recompute_totals 의 ``max(0, ...)``)과
    **같은 규칙**으로 0 에서 자른다 — 저장 값이나 옛 값이 음수여도 화면에 음수 잔금을 내지 않는다.

    Args:
        sd: 주문 structured_data(JSONB) 딕셔너리.

    Returns:
        모바일 상세 금액 KV 블록 dict(출고가/예약금/할인/잔금 라벨).
        예약금이 출고가를 넘은 주문은 ``overpaid_label`` 에 넘친 금액이 담긴다(아니면 None).
    """
    totals = sd.get("totals") if isinstance(sd.get("totals"), dict) else {}
    pricing = sd.get("pricing") if isinstance(sd.get("pricing"), dict) else {}
    items_total = erp_payment_amount_from_structured(sd)
    shipping_price = erp_shipping_price_from_structured(sd)
    contract = pricing.get("contract_total") or pricing.get("total") or sd.get("contract_amount")
    deposit_val = _extract_deposit_amount(sd)
    discount_val = _extract_discount_amount(sd)
    free_input_val = _extract_free_input_amount(sd)
    final_raw = totals.get("final_amount")
    if final_raw is None:
        final_raw = totals.get("balance_amount")
    legacy_deposit = totals.get("deposit_amount") or totals.get("deposit") or pricing.get("deposit")
    legacy_balance = pricing.get("balance") or totals.get("balance") or sd.get("balance")

    items_label = _items_label(shipping_price, items_total, contract)
    deposit_label = _money_label(deposit_val) if deposit_val else _money_label(legacy_deposit)
    # 읽기전용 요약: 할인은 출고가에 흡수 — 별도 라인 숨김.
    discount_label = None
    balance_label = _amount_balance_label(
        final_raw, legacy_balance, items_total, free_input_val, deposit_val, discount_val
    )
    # 0 에 잘려 사라지는 돌려줄 돈은 따로 낸다. 화면에 보이는 출고가와 견준다(할인은 이미 들어 있다).
    # 출고가가 0 인 실측 전 주문은 총액이 아직 안 정해진 것이라 과입금이 아니다.
    overpaid = (
        _overpaid_after_payments(shipping_price, deposit_val or 0)
        if shipping_price is not None else 0
    )
    return {
        "items_total_label": items_label,
        "deposit_label": deposit_label,
        "discount_label": discount_label,
        "overpaid_label": (f"{overpaid:,}원" if overpaid else None),
        "balance_label": balance_label,
    }


def _amount_balance_label(
    final_raw: Any,
    legacy_balance: Any,
    items_total: int | None,
    free_input_val: Any,
    deposit_val: Any,
    discount_val: Any,
) -> str | None:
    """저장된 잔금을 먼저 쓰고, 없으면 품목합에서 다시 계산하고, 그것도 안 되면 옛 잔금 칸을 쓴다.

    **다만 파생 소스는 완료 대시보드·이력 시트와 다르다.** 그 둘은 저장 totals 를 무시하고
    매번 재파생하는데, 여기서는 저장된 ``totals.final_amount``/``balance_amount`` 를 먼저
    쓰고 없을 때만 재파생한다. totals 가 낡은 주문에서는 두 화면의 잔금이 갈릴 수 있다 —
    같아진 것은 클램프 규칙뿐이다.
    """
    balance_label = _balance_label(final_raw)
    if balance_label is None and items_total is not None:
        effective_total = int(items_total or 0) + int(free_input_val or 0)
        balance_label = f"{_balance_after_payments(effective_total, deposit_val, discount_val):,}원"
    elif balance_label is None:
        balance_label = _balance_label(legacy_balance)
    return balance_label


def _items_label(shipping_price: int | None, items_total: int | None, contract: Any) -> str:
    """출고가를 먼저 쓰고, 없으면 품목합, 그것도 없으면 계약금액을 쓴다."""
    if shipping_price is not None:
        return f"{shipping_price:,}원"
    if items_total is not None:
        return f"{items_total:,}원"
    return _money_label(contract) or "-"


def _money_label(value: Any) -> str | None:
    """금액 글. 비었으면 None, 숫자로 못 읽으면 적힌 그대로."""
    if value in (None, ""):
        return None
    try:
        return f"{int(float(value)):,}원"
    except (TypeError, ValueError):
        return str(value)


def _balance_label(value: Any) -> str | None:
    """잔금 라벨: 숫자로 읽히면 0 에서 클램프해 포맷한다(음수 잔금 표기 차단).

    옛 주문은 ``pricing.balance``/``totals.balance`` 가 문자열로 남아있다
    (예: ``"-1,229,000"``, ``"1,229,000원"``, ``"-1229000 "``). ``float()`` 는
    콤마·"원"·앞뒤 공백을 못 읽으므로, 그것만 벗기고 **부호는 보존한 채** 다시 숫자로
    읽어 같은 클램프를 태운다.

    ``erp_display._erp_coerce_item_price_krw`` 를 재사용하지 않는다 — 그 헬퍼는
    숫자만 남기고 부호까지 지운다. 잔금은 부호가 "과입금인가 아닌가"를 가르는 정보라,
    부호를 지우면 음수 잔금이 같은 크기의 양수로 둔갑한다.

    끝내 숫자로 못 읽는 값(예: ``"미정"``)은 숫자를 지어내지 않고 원문을 그대로 낸다 —
    다만 원문에 선행 부호(``-``)가 있으면 그것만 떼어 음수처럼 보이는 일은 막는다.

    Args:
        value: 잔금 원시값(숫자 또는 문자열).

    Returns:
        "1,229,000원" 형식 라벨. ``value`` 가 None/빈 문자열이면 None.
        숫자로 끝내 못 읽으면 원문(선행 부호만 제거)을 그대로 낸다.
    """
    if value in (None, ""):
        return None
    try:
        return f"{max(0, int(float(value))):,}원"
    except (TypeError, ValueError):
        pass
    if isinstance(value, str):
        cleaned = value.strip().replace(",", "").replace("원", "").replace(" ", "")
        try:
            return f"{max(0, int(float(cleaned))):,}원"
        except (TypeError, ValueError):
            pass
    text = str(value)
    return text[1:] if text.startswith("-") else text


def mobile_attachment_item_dict(att) -> dict[str, Any]:
    """OrderAttachment → 모바일 첨부 그리드 항목 dict (per-row·batch 공용)."""
    category_labels = {
        "measurement": "실측",
        "drawing": "도면",
        "construction": "시공",
        "as": "AS",
        "production": "생산",
    }
    cat = (att.category or "measurement").lower()
    label = att.filename or category_labels.get(cat, cat)
    thumb_url = attachment_thumbnail_url(att)
    view_url = attachment_full_view_url(att)
    storage_key = (getattr(att, "storage_key", None) or "").strip()
    download_url = file_download_url(storage_key) if storage_key else None
    return {
        "label": label,
        "category": cat,
        "id": att.id,
        "item_index": getattr(att, "item_index", None),
        "thumb_url": thumb_url,
        # 3열 칸(약 110px)의 <img src> — 그림이면 320px 작은 그림 길(흰 바탕 · 회전 반영), 아니면 옛 thumb_url.
        # 옛 300px 썸네일(thumb_)을 먼저 쓰지 않는다 — 투명 PNG 도면이 검정으로 나오고 폰 사진이 눕는다. 누르면 view_url(원본).
        "tile_url": attachment_small_url(att),
        "view_url": view_url,
        "download_url": download_url,
    }


def mobile_attachment_items(
    db, order_id: int, *, limit: int = 8, structured_data: Any = None
) -> list[dict[str, Any]]:
    """휴대폰 주문 상세에 보일 첨부 줄.

    새것으로 바뀐 옛 도면은 DB 에서 읽을 때 뺀다. 그래야 옛 도면이 limit 을 차지하지 않는다. ``structured_data`` 를
    주지 않으면 그 주문 것을 읽는다.
    """
    if structured_data is None:
        structured_data = load_structured_data_by_order(db, [order_id]).get(order_id)
    try:
        rows = detail_attachments(db, order_id, structured_data, limit)
    except Exception:  # noqa: BLE001 — 첨부를 못 읽어도 상세 화면은 연다
        log_handled_exception("상세 화면의 첨부를 읽다가 실패했다")
        return []

    return [mobile_attachment_item_dict(att) for att in rows]
