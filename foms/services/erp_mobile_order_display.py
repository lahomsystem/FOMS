"""ERP mobile v2 display helpers — mockup queue cards & order detail."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from foms.api.files.routes import build_file_download_url, build_file_view_url
from foms.services.drawing_confirm_cleanup import (
    discount_superseded_drawing_rows,
    drop_superseded_drawing_rows,
    exclude_superseded_drawing_rows,
    load_structured_data_by_order,
)
from foms.services.erp_display import (
    _ensure_dict,
    _erp_alerts,
    _erp_get_stage,
    _erp_has_media,
    erp_payment_amount_from_structured,
    erp_shipping_price_from_structured,
)
from foms.services.erp_policy import STAGE_LABELS, STAGE_NAME_TO_CODE
from foms.services.erp_quest_display import (
    build_current_quest_payload,
    load_assignee_user_map,
    load_assignee_user_map_batch,
    resolve_order_role_assignees,
)
from foms.services.error_logging import log_handled_exception
from foms.services.files.list_thumb import list_thumb_url
from foms.services.estimate_service import (
    _balance_after_payments,
    _overpaid_after_payments,
    _extract_deposit_amount,
    _extract_discount_amount,
    _extract_free_input_amount,
    build_measurement_manager_phone_map,
    resolve_manager_phone_from_map,
    resolve_manager_phone_from_measurement_settings,
)
from foms.services.orders.board_state_display import build_board_state, production_run_ids_for
from foms.services.orders.drawing_confirm_partial_view import cancel_label
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.order_event_display import (
    format_timeline_meta,
    translate_event_type_to_korean,
)

__all__ = [
    "stage_badge_modifier",
    "stage_badge_label",
    "resolve_queue_card_schedule",
    "format_queue_card_schedule_summary",
    "product_subtitle_from_sd",
    "build_mobile_queue_order_row",
    "MobileQueueBatchContext",
    "build_mobile_queue_batch_context",
    "resolve_manager_phone_for_queue",
    "mobile_timeline_events",
    "mobile_attachment_items",
    "mobile_attachment_categories",
    "batch_resolve_queue_attachment_urls",
    "batch_resolve_queue_attachment_preview_items",
    "mobile_product_items",
    "mobile_amount_summary",
    "drawing_attachment_counts",
]

# 실측이 끝난 단계(도면·컨펌)부터는 지난 실측일보다 앞으로 올 시공일이 카드에 유용하다
# (2026-09-17 사용자 결정: 컨펌·도면 둘 다 시공일 우선). 실측일은 시공일이 없을 때만 대체.
_MEASUREMENT_PRIORITY_STAGE_CODES = frozenset({"RECEIVED", "HAPPYCALL", "MEASURE"})
_CONSTRUCTION_PRIORITY_STAGE_CODES = frozenset(
    {"DRAWING", "CONFIRM", "PRODUCTION", "CONSTRUCTION", "CONSTRUCTING", "SHIPMENT"}
)

_MOBILE_ATTACHMENT_CATEGORY_ORDER: tuple[tuple[str, str], ...] = (
    ("measurement", "실측"),
    ("drawing", "도면"),
    ("construction", "시공"),
    ("as", "AS"),
)

_IMAGE_SUFFIXES = (".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp")
# Soft cap: gallery must hydrate all previewable images (card chrome still shows 5+N).
# Align with detail `_batch_mobile_attachment_items` default (50).
_MAX_QUEUE_PREVIEW_COUNT = 50
_QUEUE_DRAWING_CATEGORIES = frozenset({"drawing"})



def _mobile_timeline_event_dict(ev) -> dict[str, Any]:
    """OrderEvent → 모바일 타임라인 항목 dict (per-row·batch 공용)."""
    payload = ev.payload if isinstance(ev.payload, dict) else {}
    event_type = ev.event_type or ""
    created_by = getattr(ev, "created_by", None)
    actor_name = str(created_by.name) if created_by and getattr(created_by, "name", None) else None
    return {
        "title": translate_event_type_to_korean(event_type),
        "meta": format_timeline_meta(
            event_type,
            payload,
            actor_name=actor_name,
            created_at=getattr(ev, "created_at", None),
        ),
        "done": True,
    }


def mobile_timeline_events(db, order_id: int, *, limit: int = 12) -> list[dict[str, Any]]:
    """Recent OrderEvent rows for mobile detail timeline (newest first)."""
    try:
        from models import OrderEvent

        rows = (
            db.query(OrderEvent)
            .filter(OrderEvent.order_id == order_id)
            .order_by(OrderEvent.created_at.desc())
            .limit(limit)
            .all()
        )
    except Exception:
        return []

    return [_mobile_timeline_event_dict(ev) for ev in rows]


def _is_image_filename(filename: str | None) -> bool:
    name = (filename or "").strip().lower()
    return bool(name) and name.endswith(_IMAGE_SUFFIXES)


def _attachment_thumbnail_url(attachment) -> str | None:
    """Small generated thumb (typically max 300px) — queue cards only."""
    thumb_key = (getattr(attachment, "thumbnail_key", None) or "").strip()
    if thumb_key:
        return build_file_view_url(thumb_key)
    return None


def _attachment_full_view_url(attachment) -> str | None:
    """Full-resolution image view URL for grid tiles and modal preview."""
    storage_key = (getattr(attachment, "storage_key", None) or "").strip()
    if not storage_key:
        return None
    file_type = (getattr(attachment, "file_type", None) or "").strip().lower()
    filename = getattr(attachment, "filename", None)
    if file_type == "image" or _is_image_filename(filename):
        return build_file_view_url(storage_key)
    return None


def _attachment_small_url(attachment) -> str | None:
    """작은 칸(40~110px) 그림 주소 — 그림이면 320px 작은 그림 길, 아니면 만들어 둔 ``thumbnail_key``.

    옛 300px 썸네일(``thumb_``)을 먼저 쓰지 않는다 — 원본 보기 길(no-store 302)로 나가 브라우저가 기억하지 못해
    탭에 다시 들어갈 때마다 또 받는다(2026-11-19 스테이징 실측: 생산 70칸 · 시공 15칸). 작은 그림 길은 30일 캐시.
    주소는 원본 key 에서 계산만 한다(조회 없음).
    """
    small = list_thumb_url(getattr(attachment, "storage_key", None)) if _attachment_full_view_url(attachment) else None
    return small or _attachment_thumbnail_url(attachment)


def _attachment_image_url(attachment) -> str | None:
    """Resolve preview URL for queue cards (prefer thumbnail for bandwidth)."""
    return _attachment_thumbnail_url(attachment) or _attachment_full_view_url(attachment)


def _queue_preview_item_from_attachment(att) -> dict[str, str] | None:
    """Thumb + full view + download for one queue-card attachment."""
    view_url = _attachment_full_view_url(att)
    if not view_url:
        return None
    thumb_url = _attachment_small_url(att) or view_url
    filename = (getattr(att, "filename", None) or "").strip()
    cat = (getattr(att, "category", None) or "measurement").strip().lower()
    category_labels = {
        "measurement": "실측",
        "drawing": "도면",
        "construction": "시공",
        "as": "AS",
        "production": "생산",
    }
    label = filename or category_labels.get(cat, "첨부")
    storage_key = (getattr(att, "storage_key", None) or "").strip()
    download_url = build_file_download_url(storage_key) if storage_key else view_url
    return {
        "thumb": thumb_url,
        "view": view_url,
        "download": download_url,
        "label": label,
    }


def batch_resolve_queue_attachment_preview_items(
    db,
    order_ids: list[int],
    *,
    limit_per_order: int = _MAX_QUEUE_PREVIEW_COUNT,
    categories: frozenset[str] | None = None,
    structured_data_by_order: Mapping[int, Any] | None = None,
) -> dict[int, list[dict[str, str]]]:
    """Batch-resolve thumb + full-view preview items for mobile v2 queue cards.

    교체된 옛 도면 행(수령 확정이 지우지 않게 된 뒤 남는 행)은 뺀다 — 생산 목록·출고·시공
    카드가 이 미리보기를 쓴다(:func:`drop_superseded_drawing_rows`).

    Args:
        categories: When set, only include attachments whose category is in the set
            (e.g. ``frozenset({\"drawing\"})`` for 시공/출고 도면 전용 미리보기).
        structured_data_by_order: 호출자가 이미 가진 ``{order_id: structured_data}``.
            없는 주문은 세션 identity map → ``in_`` 1회로 읽는다(도면 행이 있을 때만).
    """
    if not order_ids:
        return {}
    try:
        from models import OrderAttachment
        from sqlalchemy import func

        q = db.query(OrderAttachment).filter(OrderAttachment.order_id.in_(order_ids))
        if categories is not None:
            q = q.filter(
                func.lower(OrderAttachment.category).in_(sorted(categories))
            )
        rows = q.order_by(
            OrderAttachment.order_id.asc(), OrderAttachment.created_at.desc()
        ).all()
    except Exception:
        return {}
    rows = drop_superseded_drawing_rows(
        db, rows, structured_data_by_order=structured_data_by_order
    )

    out: dict[int, list[dict[str, str]]] = {oid: [] for oid in order_ids}
    for att in rows:
        if categories is not None:
            cat = (getattr(att, "category", None) or "").strip().lower()
            if cat not in categories:
                continue
        oid = int(att.order_id)
        bucket = out.get(oid)
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        item = _queue_preview_item_from_attachment(att)
        if item:
            bucket.append(item)
    return out


def batch_resolve_queue_attachment_urls(
    db,
    order_ids: list[int],
    *,
    limit_per_order: int = _MAX_QUEUE_PREVIEW_COUNT,
) -> dict[int, list[str]]:
    """Batch-resolve full-view image URLs for mobile v2 queue cards (legacy list API)."""
    items_by_order = batch_resolve_queue_attachment_preview_items(
        db, order_ids, limit_per_order=limit_per_order
    )
    return {
        oid: [item["view"] for item in items if item.get("view")]
        for oid, items in items_by_order.items()
    }


def _group_attachments_by_item_index(
    attachments: list[dict[str, Any]],
    *,
    item_count: int,
) -> tuple[dict[int, list[dict[str, Any]]], list[dict[str, Any]]]:
    """Split attachment rows into per-item buckets and common (unlinked) rows."""
    by_index: dict[int, list[dict[str, Any]]] = {}
    common: list[dict[str, Any]] = []
    for att in attachments:
        raw_idx = att.get("item_index")
        if raw_idx is None:
            common.append(att)
            continue
        try:
            idx = int(raw_idx)
        except (TypeError, ValueError):
            common.append(att)
            continue
        if idx < 0 or idx >= item_count:
            common.append(att)
            continue
        by_index.setdefault(idx, []).append(att)
    if item_count == 1:
        by_index.setdefault(0, []).extend(common)
        common = []
    return by_index, common


def mobile_attachment_categories(attachments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Non-empty attachment buckets by ERP category (mobile detail tabs)."""
    buckets: dict[str, list[dict[str, Any]]] = {key: [] for key, _ in _MOBILE_ATTACHMENT_CATEGORY_ORDER}
    for att in attachments:
        cat = str(att.get("category") or "measurement").strip().lower()
        if cat not in buckets:
            cat = "measurement"
        buckets[cat].append(att)
    return [
        {"key": key, "label": label, "items": buckets[key]}
        for key, label in _MOBILE_ATTACHMENT_CATEGORY_ORDER
        if buckets[key]
    ]


def mobile_product_items(
    sd: dict,
    attachments: list[dict[str, Any]] | None = None,
    *,
    limit: int = 8,
) -> list[dict[str, Any]]:
    """Product accordion rows for mobile order detail (C14 markup)."""
    items = sd.get("items") or []
    if not isinstance(items, list):
        return []
    raw_items = [raw for raw in items[:limit] if isinstance(raw, dict)]
    item_count = len(raw_items)
    collapse_all = item_count > 1
    att_by_index, _common = _group_attachments_by_item_index(
        attachments or [],
        item_count=item_count,
    )
    rows: list[dict[str, Any]] = []
    for idx, raw in enumerate(raw_items):
        name = raw.get("product_name") or raw.get("name") or f"항목 {idx + 1}"
        spec = " × ".join(
            str(raw.get(k) or "").strip()
            for k in ("spec_width", "spec_depth", "spec_height", "width", "depth", "height")
            if raw.get(k)
        )
        price_raw = raw.get("price")
        price_label = "-"
        if price_raw not in (None, ""):
            try:
                price_label = f"{int(float(price_raw)):,}원"
            except (TypeError, ValueError):
                price_label = str(price_raw)
        summary_bits = [p for p in (spec, price_label if price_label != "-" else None) if p]
        size_label = spec or str(
            raw.get("standard") or raw.get("spec") or raw.get("규격") or ""
        ).strip()
        rows.append(
            {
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
                "cancel_label": cancel_label(raw),  # 취소 품목 배지(DRAWING-PARTIAL-CONFIRM)
                "summary": " · ".join(summary_bits) if summary_bits else str(name),
                "collapsed_default": collapse_all,
                "attachments": att_by_index.get(idx, []),
                "attachment_categories": mobile_attachment_categories(att_by_index.get(idx, [])),
            }
        )
    return rows


def mobile_amount_summary(sd: dict) -> dict[str, Any]:
    """Amount KV block for mobile detail (출고가, deposit, balance).

    읽기전용 요약이므로 표시 금액은 출고가(shipping_price = 품목합 + 자유입력 - 할인)로
    통일하고, 별도 '할인' 라인은 출고가에 흡수해 숨긴다(discount_label=None). 잔금은
    기존 SSOT 계산을 그대로 유지한다(품목합 기준 재파생, 값 불변).

    잔금 표시는 서버 파생식(orders/structured_form_projection.recompute_totals 의
    ``max(0, ...)``)과 **같은 클램프 규칙**으로 0 에서 자른다 — 품목금액 0 · 예약금만 있는
    주문(네이버 승격)에서 저장 totals 나 legacy 값이 음수여도 화면에 음수 잔금을 내보내지
    않는다.

    **다만 파생 소스는 완료 대시보드·이력 시트와 다르다.** 그 둘은 저장 totals 를 무시하고
    매번 재파생하는데, 여기서는 저장된 ``totals.final_amount``/``balance_amount`` 를 먼저
    쓰고 없을 때만 재파생한다. totals 가 낡은 주문에서는 두 화면의 잔금이 갈릴 수 있다 —
    같아진 것은 클램프 규칙뿐이다.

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

    def _fmt(value) -> str | None:
        if value in (None, ""):
            return None
        try:
            return f"{int(float(value)):,}원"
        except (TypeError, ValueError):
            return str(value)

    def _fmt_balance(value) -> str | None:
        """잔금 라벨: 숫자로 읽히면 0 에서 클램프해 포맷한다(음수 잔금 표기 차단).

        legacy 주문은 ``pricing.balance``/``totals.balance`` 가 문자열로 남아있다
        (예: ``"-1,229,000"``, ``"1,229,000원"``, ``"-1229000 "``). ``float()`` 는
        콤마·"원"·앞뒤 공백을 못 읽어 바로 실패하는데, 예전엔 그때 원문을 그대로
        돌려줬다(``str(value)``) — 부호(``-``)까지 그대로 찍혀 클램프를 통째로
        빠져나갔다(T2, CEO L-2). 그래서 콤마·"원"·공백만 벗기고 **부호는 보존한 채**
        다시 숫자로 읽어 같은 클램프를 태운다.

        ``erp_display._erp_coerce_item_price_krw`` 를 재사용하지 않았다 — 그 헬퍼는
        숫자만 남기고 부호까지 지운다(품목가는 음수가 없어 그래도 안전하다). 하지만
        잔금은 부호가 "과입금인가 아닌가"를 가르는 정보라, 부호를 지우면 음수 잔금이
        같은 크기의 양수로 둔갑한다 — 클램프를 우회하는 것보다 더 나쁜, 숫자를
        지어내는 오류가 된다.

        그래도 끝내 숫자로 못 읽는 값(예: ``"미정"``)은 숫자를 지어내지 않고 원문을
        그대로 낸다 — 다만 이 함수의 존재 이유가 "음수 잔금을 화면에 내지 않는다"이므로,
        원문에 선행 부호(``-``)가 남아있다면 그것만 떼어 음수처럼 보이는 일은 막는다.

        Args:
            value: 잔금 원시값(숫자 또는 문자열, legacy 포맷 포함).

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

    # 출고가(shipping_price) 우선; 품목합만 구해지면 품목합, 그마저 없으면 계약금액 폴백.
    if shipping_price is not None:
        items_label = f"{shipping_price:,}원"
    elif items_total is not None:
        items_label = f"{items_total:,}원"
    else:
        items_label = _fmt(contract) or "-"
    deposit_label = _fmt(deposit_val) if deposit_val else _fmt(legacy_deposit)
    # 읽기전용 요약: 할인은 출고가에 흡수 — 별도 라인 숨김.
    discount_label = None
    balance_label = _fmt_balance(final_raw)
    if balance_label is None and items_total is not None:
        effective_total = int(items_total or 0) + int(free_input_val or 0)
        balance_label = f"{_balance_after_payments(effective_total, deposit_val, discount_val):,}원"
    elif balance_label is None:
        balance_label = _fmt_balance(legacy_balance)
    # 잔금은 위에서 0 에 잘린다 — 넘친 금액은 그 클램프가 삼킨다. 돌려줄 돈이 있다는
    # 사실이 화면에서 사라지지 않게 넘친 만큼만 따로 낸다(CEO L-1). 견주는 값은 화면이
    # 실제로 보여주는 출고가다(할인은 이미 출고가에 흡수돼 있으므로 또 빼지 않는다).
    # 출고가가 0 인 실측 전 주문은 과입금이 아니다 — 총액이 아직 안 정해진 것이다.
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


def _mobile_attachment_item_dict(att) -> dict[str, Any]:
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
    thumb_url = _attachment_thumbnail_url(att)
    view_url = _attachment_full_view_url(att)
    storage_key = (getattr(att, "storage_key", None) or "").strip()
    download_url = build_file_download_url(storage_key) if storage_key else None
    return {
        "label": label,
        "category": cat,
        "id": att.id,
        "item_index": getattr(att, "item_index", None),
        "thumb_url": thumb_url,
        # 3열 칸(약 110px)의 <img src> — 그림이면 320px 작은 그림 길(흰 바탕 · 회전 반영), 아니면 옛 thumb_url.
        # 옛 300px 썸네일(thumb_)을 먼저 쓰지 않는다 — 투명 PNG 도면이 검정으로 나오고 폰 사진이 눕는다. 누르면 view_url(원본).
        "tile_url": _attachment_small_url(att),
        "view_url": view_url,
        "download_url": download_url,
    }


def mobile_attachment_items(
    db, order_id: int, *, limit: int = 8, structured_data: Any = None
) -> list[dict[str, Any]]:
    """Attachment summary rows for mobile detail attach grid.

    교체된 옛 도면 행은 SQL 에서 뺀다(limit 이 옛 도면에 먹히지 않게). ``structured_data`` 가
    없으면 그 주문 것을 읽는다.
    """
    if structured_data is None:
        structured_data = load_structured_data_by_order(db, [order_id]).get(order_id)
    try:
        from models import OrderAttachment

        rows = (
            exclude_superseded_drawing_rows(
                db.query(OrderAttachment), {order_id: structured_data}
            )
            .filter(OrderAttachment.order_id == order_id)
            .order_by(OrderAttachment.created_at.desc())
            .limit(limit)
            .all()
        )
    except Exception:
        return []

    return [_mobile_attachment_item_dict(att) for att in rows]


def stage_badge_modifier(stage: str | None) -> str:
    """Map ERP stage label/code to foms-stage-badge BEM modifier suffix."""
    if not stage:
        return "--received"
    code = STAGE_NAME_TO_CODE.get(stage, stage)
    mapping = {
        "RECEIVED": "--received",
        "HAPPYCALL": "--happycall",
        "MEASURE": "--measure",
        "DRAWING": "--drawing",
        "CONFIRM": "--confirm",
        "PRODUCTION": "--production",
        "SHIPMENT": "--shipment",
        "CONSTRUCTION": "--construction",
        "CS": "--cs",
        "COMPLETED": "--completed",
    }
    return mapping.get(code, "--received")


def stage_badge_label(stage: str | None) -> str:
    """큐 카드 머리에 붙는 짧은 단계 배지 글자.

    정본은 ``foms.services.orders.erp_policy_constants.STAGE_LABELS`` 이고, 여기 표는
    좁은 배지에 들어가도록 줄인 **표시 전용 축약**이다(주문접수→접수, 고객컨펌→컨펌,
    생산·시공은 정본과 같음). 축약이 아니라 **다른 단계를 가리키는 값**은 두지 않는다 —
    예전에는 ``CS`` 를 ``"AS"`` 로 적어 CS 단계와 AS 처리가 화면에서 구분되지 않았다
    (2026-09-20 C-D3 에서 ``"CS"`` 로 고쳤다). 표에 없는 코드는 정본 라벨로 떨어진다.
    """
    if not stage:
        return "-"
    code = STAGE_NAME_TO_CODE.get(stage, stage)
    short = {
        "RECEIVED": "접수",
        "HAPPYCALL": "해피콜",
        "MEASURE": "실측",
        "DRAWING": "도면",
        "CONFIRM": "컨펌",
        "PRODUCTION": "생산",
        "SHIPMENT": "출고",
        "CONSTRUCTION": "시공",
        "CS": "CS",
        "COMPLETED": "완료",
    }
    return short.get(code, STAGE_LABELS.get(code, stage))


def _normalize_queue_stage_code(stage: str | None, stage_code: str | None) -> str:
    """
    Resolve canonical workflow code for queue-card schedule priority.

    Supports ERP codes, Korean stage labels, and sub-stages (시공대기, 제작중).
    Display sub-stage prefixes win over canonical ``stage_code`` so production/
    construction queue cards and search summaries stay aligned.
    """
    raw_stage = str(stage or "").strip()
    if raw_stage.startswith("시공"):
        return "CONSTRUCTION"
    if raw_stage.startswith("제작"):
        return "PRODUCTION"
    if raw_stage.startswith("출고"):
        return "SHIPMENT"

    raw_code = str(stage_code or "").strip()
    if raw_code and raw_code.upper() not in {"", "ERPORDER", "ERPBETA"}:
        return raw_code.upper()

    if not raw_stage:
        return ""

    mapped = STAGE_NAME_TO_CODE.get(raw_stage)
    if mapped:
        return mapped

    upper_stage = raw_stage.upper()
    if upper_stage in STAGE_LABELS:
        return upper_stage

    return upper_stage


def _normalize_schedule_date(value: str | None) -> str | None:
    """Return trimmed schedule text or None when empty/placeholder."""
    text = str(value or "").strip()
    if not text or text in {"-", "상담"}:
        return None
    return text


def resolve_queue_card_schedule(
    *,
    stage: str | None = None,
    stage_code: str | None = None,
    measurement_date: str | None = None,
    construction_date: str | None = None,
) -> dict[str, str | None]:
    """
    Pick one schedule row for mobile v2 queue cards (SSOT).

    Drawing/confirm/production/construction stages prefer 시공일; receive/measure
    stages prefer 실측일.
    Falls back to whichever date exists. Matches legacy v1 card intent with
    Korean sub-stage labels (시공대기, 제작대기).
    """
    code = _normalize_queue_stage_code(stage, stage_code)
    meas = _normalize_schedule_date(measurement_date)
    cons = _normalize_schedule_date(construction_date)

    if code in _CONSTRUCTION_PRIORITY_STAGE_CODES:
        if cons:
            return {"label": "시공", "value": cons}
        if meas:
            return {"label": "실측", "value": meas}
    if code in _MEASUREMENT_PRIORITY_STAGE_CODES:
        if meas:
            return {"label": "실측", "value": meas}
        if cons:
            return {"label": "시공", "value": cons}

    if meas:
        return {"label": "실측", "value": meas}
    if cons:
        return {"label": "시공", "value": cons}
    return {"label": None, "value": None}


def format_queue_card_schedule_summary(schedule: dict[str, str | None]) -> str:
    """Compact ``실측 2026-06-16`` string for search overlay subtitles."""
    label = schedule.get("label")
    value = schedule.get("value")
    if label and value:
        return f"{label} {value}"
    return ""


def product_subtitle_from_sd(sd: dict) -> str | None:
    """First product line summary for queue card subtitle."""
    items = sd.get("items") or []
    if not items:
        return None
    first = items[0] if isinstance(items[0], dict) else {}
    name = first.get("product_name") or first.get("name") or ""
    if not name:
        return None
    if len(items) > 1:
        return f"{name} 외 {len(items) - 1}건"
    return str(name)


def _attachment_count(db, order_id: int) -> int:
    """Count attachments for a single order."""
    try:
        from models import OrderAttachment
        from sqlalchemy import func

        row = (
            db.query(func.count(OrderAttachment.id))
            .filter(OrderAttachment.order_id == order_id)
            .scalar()
        )
        return int(row or 0)
    except Exception:
        return 0


def _single_attachment_count(db, order_id: int, sd: dict[str, Any]) -> int:
    """단건 첨부 개수 — R3: 배치처럼 교체된 옛 도면 행을 빼고 센다(배치 == 단건).

    옛 도면 빼기 조회가 실패하면 원래 개수로 넘어간다(fail-open) — 개수 하나 때문에 행 전체가
    500 이 되지 않게 한다. ``_attachment_count`` 가 실패하면 0 을 돌려주는 것과 같은 결.
    """
    raw = _attachment_count(db, order_id)
    try:
        return discount_superseded_drawing_rows(db, {order_id: raw}, {order_id: sd}).get(order_id, 0)
    except Exception:
        log_handled_exception("mobile queue row: superseded drawing discount failed")
        return raw


def resolve_manager_phone_for_queue(
    parties: dict[str, Any] | None,
    *,
    manager_name: str = "",
    order=None,
    manager_phone_map: dict[str, str] | None = None,
) -> str:
    """Resolve manager tel: target — structured_data phone, then 출고 설정 실측담당자 목록.

    manager_phone_map(사전 구축된 이름→연락처)이 주어지면 설정 재조회 없이 사용한다(N+1 제거).
    """
    parties = parties if isinstance(parties, dict) else {}
    manager = parties.get("manager") or {}
    if not isinstance(manager, dict):
        # 옛 데이터: parties.manager 가 이름 문자열이나 숫자(스칼라)인 경우 — 큐 전체 500 을 막는다.
        manager = {"name": manager} if isinstance(manager, str) else {}
    name = (
        (manager_name if manager_name and manager_name != "-" else "")
        or manager.get("name")
        or getattr(order, "manager_name", None)
        or ""
    )
    phone = str(manager.get("phone") or "").strip()
    if manager_phone_map is not None:
        resolved = resolve_manager_phone_from_map(str(name).strip(), manager_phone_map)
    else:
        resolved = resolve_manager_phone_from_measurement_settings(str(name).strip())
    return resolved or phone


@dataclass
class MobileQueueBatchContext:
    """모바일 v2 큐 행을 N+1 없이 만들기 위한 사전 일괄 조회 데이터.

    build_mobile_queue_order_row에 전달하면 주문별 단건 조회 대신 이 사전조회 결과를
    쓴다. None이면 기존(주문별) 경로를 그대로 사용한다.
    """
    attachment_counts: dict[int, int] = field(default_factory=dict)
    attachments_by_order: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    preview_items_by_order: dict[int, list[dict[str, str]]] = field(default_factory=dict)
    timeline_by_order: dict[int, list[dict[str, Any]]] = field(default_factory=dict)
    user_map: dict[int, str] = field(default_factory=dict)
    manager_phone_map: dict[str, str] = field(default_factory=dict)
    drawing_preview_only: bool = False
    production_run_ids: set[int] = field(default_factory=set)


def _batch_attachment_counts(
    db,
    order_ids: list[int],
    *,
    categories: frozenset[str] | None = None,
    structured_data_by_order: Mapping[int, Any] | None = None,
) -> dict[int, int]:
    """주문별 첨부 총 개수(1회 GROUP BY) — _attachment_count의 배치판.

    교체된 옛 도면 행은 세지 않는다 — 카드의 +N 이 미리보기와 어긋나지 않게.

    Args:
        categories: When set, count only attachments in those categories.
        structured_data_by_order: ``{order_id: structured_data}`` — 옛 도면 판정용.
            배치 컨텍스트가 늘 넘긴다(없으면 빼지 않는다 — 개수만 쓰는 곳에 JSONB 를 더 읽지 않게).
    """
    counts: dict[int, int] = {}
    if not order_ids:
        return counts
    try:
        from models import OrderAttachment
        from sqlalchemy import func

        q = exclude_superseded_drawing_rows(
            db.query(OrderAttachment.order_id, func.count(OrderAttachment.id)),
            structured_data_by_order or {},
        ).filter(OrderAttachment.order_id.in_(order_ids))
        if categories is not None:
            q = q.filter(func.lower(OrderAttachment.category).in_(sorted(categories)))
        rows = q.group_by(OrderAttachment.order_id).all()
    except Exception:
        return counts
    for oid, cnt in rows:
        counts[int(oid)] = int(cnt or 0)
    return counts


def drawing_attachment_counts(db, orders: list[Any]) -> dict[int, int]:
    """주문별 도면 수(교체된 옛 도면 뺌) — 출고 · 시공 카드의 도면 미리보기 수와 같은 셈(1회 GROUP BY).

    폰 출고 세부 창 [도면 n장](설계서 2026-12-03-mobile-shipment-my-schedule §4.2 — 미리보기는 누를 때 받는다)이 쓴다.

    Args:
        db: SQLAlchemy 세션.
        orders: 주문(``structured_data`` 를 이미 읽은 것).

    Returns:
        ``{order_id: 도면 수}`` — 도면이 없는 주문은 키가 없다.
    """
    sd_by_order = {o.id: _ensure_dict(getattr(o, "structured_data", None)) for o in orders}
    return _batch_attachment_counts(
        db, list(sd_by_order), categories=_QUEUE_DRAWING_CATEGORIES, structured_data_by_order=sd_by_order
    )


def _batch_mobile_attachment_items(
    db,
    order_ids: list[int],
    *,
    limit_per_order: int = 50,
    structured_data_by_order: Mapping[int, Any] | None = None,
) -> dict[int, list[dict[str, Any]]]:
    """주문별 첨부 그리드 항목(1회 in_ 조회) — mobile_attachment_items의 배치판.

    주문 내 정렬(created_at desc)·항목당 limit을 per-row 경로와 동일하게 유지한다.
    교체된 옛 도면 행은 limit 을 세기 전에 뺀다(per-row 경로의 SQL 제외와 같은 결과).
    """
    out: dict[int, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    try:
        from models import OrderAttachment

        rows = (
            db.query(OrderAttachment)
            .filter(OrderAttachment.order_id.in_(order_ids))
            .order_by(OrderAttachment.order_id.asc(), OrderAttachment.created_at.desc())
            .all()
        )
    except Exception:
        return out
    rows = drop_superseded_drawing_rows(
        db, rows, structured_data_by_order=structured_data_by_order
    )
    for att in rows:
        bucket = out.get(int(att.order_id))
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        bucket.append(_mobile_attachment_item_dict(att))
    return out


def _batch_mobile_timeline_events(
    db, order_ids: list[int], *, limit_per_order: int = 12
) -> dict[int, list[dict[str, Any]]]:
    """주문별 타임라인(1회 in_ 조회 + created_by selectinload) — mobile_timeline_events 배치판."""
    out: dict[int, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    try:
        from models import OrderEvent
        from sqlalchemy.orm import selectinload

        rows = (
            db.query(OrderEvent)
            .options(selectinload(OrderEvent.created_by))
            .filter(OrderEvent.order_id.in_(order_ids))
            .order_by(OrderEvent.order_id.asc(), OrderEvent.created_at.desc())
            .all()
        )
    except Exception:
        return out
    for ev in rows:
        bucket = out.get(int(ev.order_id))
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        bucket.append(_mobile_timeline_event_dict(ev))
    return out


def build_mobile_queue_batch_context(
    db, orders: list[Any], *, drawing_preview_only: bool = False
) -> MobileQueueBatchContext:
    """모바일 v2 큐 주문 목록의 첨부/미리보기/타임라인/담당자명을 일괄 사전조회한다.

    주문 수 N과 무관하게 고정 수의 쿼리만 발생시켜 build_mobile_queue_order_row의
    주문별 N+1을 제거한다(각 주문 결과는 per-row 경로와 동일).

    Args:
        drawing_preview_only: When True, queue-card preview/count use drawing category only
            (시공·출고 대시보드). Detail attachment grids still load all categories.
    """
    order_ids = [o.id for o in orders]
    sds = [_ensure_dict(getattr(o, "structured_data", None)) for o in orders]
    # 교체된 옛 도면 판정용 — 이미 읽은 structured_data 를 넘겨 다시 읽지 않는다.
    sd_by_order = dict(zip(order_ids, sds))
    preview_categories = _QUEUE_DRAWING_CATEGORIES if drawing_preview_only else None
    return MobileQueueBatchContext(
        attachment_counts=_batch_attachment_counts(
            db, order_ids, categories=preview_categories,
            structured_data_by_order=sd_by_order,
        ),
        attachments_by_order=_batch_mobile_attachment_items(
            db, order_ids, limit_per_order=50, structured_data_by_order=sd_by_order
        ),
        preview_items_by_order=batch_resolve_queue_attachment_preview_items(
            db, order_ids, categories=preview_categories,
            structured_data_by_order=sd_by_order,
        ),
        timeline_by_order=_batch_mobile_timeline_events(db, order_ids),
        user_map=load_assignee_user_map_batch(db, sds),
        manager_phone_map=build_measurement_manager_phone_map(),
        drawing_preview_only=drawing_preview_only,
        production_run_ids=production_run_ids_for(db, orders, sd_by_order),
    )


def build_mobile_queue_order_row(db, order, current_user=None, *, batch_ctx=None) -> dict[str, Any]:
    """Build a dashboard-compatible dict for mobile v2 queue/detail templates.

    batch_ctx(MobileQueueBatchContext)가 주어지면 주문별 단건 조회 대신 사전 일괄조회
    결과를 사용한다(N+1 제거). None이면 기존 동작과 100% 동일.
    """
    sd = _ensure_dict(getattr(order, "structured_data", None))
    cnt = (
        batch_ctx.attachment_counts.get(order.id, 0)
        if batch_ctx is not None
        else _single_attachment_count(db, order.id, sd)
    )
    stage = _erp_get_stage(order, sd)
    stage_key = stage if isinstance(stage, str) else ""
    stage_code = STAGE_NAME_TO_CODE.get(stage_key, stage_key)
    alerts = _erp_alerts(order, sd, cnt)
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    schedule = sd.get("schedule") or {}
    user_map = batch_ctx.user_map if batch_ctx is not None else load_assignee_user_map(db, sd)
    current_quest_payload = build_current_quest_payload(
        sd=sd,
        stage=stage,
        stage_code=stage_code,
        order=order,
        current_user=current_user,
        user_map=user_map,
    )
    preview_items = (
        batch_ctx.preview_items_by_order.get(order.id, [])
        if batch_ctx is not None
        else batch_resolve_queue_attachment_preview_items(
            db, [order.id], structured_data_by_order={order.id: sd}
        ).get(order.id, [])
    )
    previews = [item["view"] for item in preview_items if item.get("view")]
    received = schedule.get("received") or {}
    attachments = (
        batch_ctx.attachments_by_order.get(order.id, [])
        if batch_ctx is not None
        else mobile_attachment_items(db, order.id, limit=50, structured_data=sd)
    )
    product_items = mobile_product_items(sd, attachments)
    _, common_attachments = _group_attachments_by_item_index(
        attachments,
        item_count=len([i for i in (sd.get("items") or []) if isinstance(i, dict)]),
    )
    common_attachment_categories = mobile_attachment_categories(common_attachments)
    timeline_events = (
        batch_ctx.timeline_by_order.get(order.id, [])
        if batch_ctx is not None
        else mobile_timeline_events(db, order.id)
    )
    run_ids = (
        batch_ctx.production_run_ids
        if batch_ctx is not None
        else production_run_ids_for(db, [order], {order.id: sd})
    )

    return {
        "id": order.id,
        # 다음 실측 히어로용 파생(N+1 없음 — flat 컬럼 직접 읽기).
        "measurement_completed": bool(getattr(order, "measurement_completed", False)),
        "lat": getattr(order, "lat", None),
        "lng": getattr(order, "lng", None),
        "customer_name": (parties.get("customer") or {}).get("name") or "-",
        "phone": (parties.get("customer") or {}).get("phone") or "-",
        "address": site.get("address_full") or site.get("address_main") or "-",
        "measurement_date": (schedule.get("measurement") or {}).get("date"),
        "construction_date": (schedule.get("construction") or {}).get("date"),
        "received_date": received.get("date") or getattr(order, "received_date", None),
        # parties.manager 는 dict({name,...})가 정본이지만 스칼라(이름·user id)도 들어온다
        # (normalize_manager_name 이 두 모양을 다 받는다). dict 를 가정하면 그런 주문 한 건이
        # 모바일 큐 전체를 500 으로 만든다 — 2026-09-09 로컬 재현.
        "manager_name": manager_label_from_parties(parties) or getattr(order, "manager_name", None) or "-",
        "manager_phone": resolve_manager_phone_for_queue(
            parties,
            order=order,
            manager_phone_map=(batch_ctx.manager_phone_map if batch_ctx is not None else None),
        ),
        "orderer_name": (parties.get("orderer") or {}).get("name") or None,
        # ORDERER-AXIS-01: 발주사(orderer)와 주문한 사람(buyer)은 다른 축이다.
        "buyer_name": (parties.get("buyer") or {}).get("name") or None,
        "buyer_phone": (parties.get("buyer") or {}).get("phone") or None,
        "stage": stage,
        "stage_code": stage_code,
        "stage_badge_modifier": stage_badge_modifier(stage),
        "stage_badge_label": stage_badge_label(stage),
        "product_subtitle": product_subtitle_from_sd(sd),
        "alerts": alerts,
        "has_media": _erp_has_media(order, cnt),
        "attachments_count": cnt,
        "attachment_preview_items": preview_items,
        "attachment_previews": previews,
        "attachments": attachments,
        "common_attachments": common_attachments,
        "common_attachment_categories": common_attachment_categories,
        "timeline_events": timeline_events,
        "product_items": product_items,
        "amount_summary": mobile_amount_summary(sd),
        "structured_data": sd,
        "role_assignees": resolve_order_role_assignees(sd, order=order, user_map=user_map),
        "current_quest": current_quest_payload,
        "board_state": build_board_state(
            order, sd, stage_code,
            has_current_run=order.id in run_ids, current_quest=current_quest_payload,
        ),
        "drawing_preview_only": bool(
            batch_ctx is not None and batch_ctx.drawing_preview_only
        ),
    }
