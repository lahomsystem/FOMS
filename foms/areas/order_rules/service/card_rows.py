"""주문 카드 여러 장에 쓸 자료를 한 번에 모아 한 줄씩 만든다."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any

from foms.areas.order_rules.queries.card_files import attachment_counts, events_of_orders, preview_attachments
from foms.areas.order_rules.service.as_round_images import add_as_rounds, as_round_images
from foms.areas.order_rules.service.board_state import build_board_state, production_run_ids_for
from foms.areas.order_rules.service.card_attachments import (
    QUEUE_DRAWING_CATEGORIES,
    group_attachments_by_item_index,
    mobile_timeline_event_dict,
    batch_resolve_queue_attachment_preview_items,
    mobile_attachment_categories,
    mobile_timeline_events,
)
from foms.areas.order_rules.service.card_badges import (
    single_attachment_count,
    product_subtitle_from_sd,
    resolve_manager_phone_for_queue,
    stage_badge_label,
    stage_badge_modifier,
)
from foms.areas.order_rules.service.card_detail import (
    mobile_attachment_item_dict,
    mobile_amount_summary,
    mobile_attachment_items,
    mobile_product_items,
)
from foms.areas.order_rules.service.display_fields import erp_alerts, erp_get_stage, erp_has_media
from foms.areas.order_rules.schemas.document import ensure_dict
from foms.areas.order_rules.service.manager_names import manager_label_from_parties
from foms.areas.order_rules.service.policy_constants import STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.quest_display import (
    build_current_quest_payload,
    load_assignee_user_map,
    load_assignee_user_map_batch,
    resolve_order_role_assignees,
)
from foms.services.drawing_confirm_cleanup import drop_superseded_drawing_rows
from foms.services.error_logging import log_handled_exception
from foms.services.estimate_service import build_measurement_manager_phone_map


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
        rows = attachment_counts(db, order_ids, categories, structured_data_by_order or {})
    except Exception:  # noqa: BLE001 — 첨부를 못 세어도 카드 목록은 그린다
        log_handled_exception("카드 목록의 첨부 개수를 세다가 실패했다")
        return counts
    for oid, cnt in rows:
        counts[int(oid)] = int(cnt or 0)
    return counts


def drawing_attachment_counts(db, orders: list[Any]) -> dict[int, int]:
    """주문별 도면 수(교체된 옛 도면 뺌) — 출고 · 시공 카드의 도면 미리보기 수와 같은 셈(1회 GROUP BY).

    폰 출고 세부 창의 [도면 n장] 이 쓴다(미리보기는 누를 때 받는다).

    Args:
        db: SQLAlchemy 세션.
        orders: 주문(``structured_data`` 를 이미 읽은 것).

    Returns:
        ``{order_id: 도면 수}`` — 도면이 없는 주문은 키가 없다.
    """
    sd_by_order = {o.id: ensure_dict(getattr(o, "structured_data", None)) for o in orders}
    return _batch_attachment_counts(
        db, list(sd_by_order), categories=QUEUE_DRAWING_CATEGORIES, structured_data_by_order=sd_by_order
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
        rows = preview_attachments(db, order_ids, None)
    except Exception:  # noqa: BLE001 — 첨부를 못 읽어도 카드 목록은 그린다
        log_handled_exception("카드 목록의 첨부를 읽다가 실패했다")
        return out
    rows = drop_superseded_drawing_rows(
        db, rows, structured_data_by_order=structured_data_by_order
    )
    for att in rows:
        bucket = out.get(int(att.order_id))
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        bucket.append(mobile_attachment_item_dict(att))
    return out


def _batch_mobile_timeline_events(
    db, order_ids: list[int], *, limit_per_order: int = 12
) -> dict[int, list[dict[str, Any]]]:
    """주문별 타임라인(1회 in_ 조회 + created_by selectinload) — mobile_timeline_events 배치판."""
    out: dict[int, list[dict[str, Any]]] = {oid: [] for oid in order_ids}
    if not order_ids:
        return out
    try:
        rows = events_of_orders(db, order_ids)
    except Exception:  # noqa: BLE001 — 지나온 일을 못 읽어도 카드 목록은 그린다
        log_handled_exception("카드 목록의 지나온 일을 읽다가 실패했다")
        return out
    for ev in rows:
        bucket = out.get(int(ev.order_id))
        if bucket is None or len(bucket) >= limit_per_order:
            continue
        bucket.append(mobile_timeline_event_dict(ev))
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
    sds = [ensure_dict(getattr(o, "structured_data", None)) for o in orders]
    # 교체된 옛 도면 판정용 — 이미 읽은 structured_data 를 넘겨 다시 읽지 않는다.
    sd_by_order = dict(zip(order_ids, sds))
    preview_categories = QUEUE_DRAWING_CATEGORIES if drawing_preview_only else None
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


def _row_stage(db, order, sd: dict[str, Any], current_user, cnt: int, batch_ctx) -> tuple:
    """단계 · 알림 · 담당자 이름 · 지금 할 일을 차례로 구한다."""
    stage = erp_get_stage(order, sd)
    stage_key = stage if isinstance(stage, str) else ""
    stage_code = STAGE_NAME_TO_CODE.get(stage_key, stage_key)
    alerts = erp_alerts(order, sd, cnt)
    user_map = batch_ctx.user_map if batch_ctx is not None else load_assignee_user_map(db, sd)
    quest = build_current_quest_payload(
        sd=sd,
        stage=stage,
        stage_code=stage_code,
        order=order,
        current_user=current_user,
        user_map=user_map,
    )
    return stage, stage_code, alerts, user_map, quest


def _row_files(db, order, sd: dict[str, Any], current_user, batch_ctx) -> tuple[dict[str, Any], list]:
    """첨부 칸들과 제품 목록을 만든다."""
    preview_items = (
        batch_ctx.preview_items_by_order.get(order.id, [])
        if batch_ctx is not None
        else batch_resolve_queue_attachment_preview_items(
            db, [order.id], structured_data_by_order={order.id: sd}
        ).get(order.id, [])
    )
    previews = [item["view"] for item in preview_items if item.get("view")]
    attachments = (
        batch_ctx.attachments_by_order.get(order.id, [])
        if batch_ctx is not None
        else mobile_attachment_items(db, order.id, limit=50, structured_data=sd)
    )
    product_items = mobile_product_items(sd, attachments)
    _, common_attachments = group_attachments_by_item_index(
        attachments,
        item_count=len([i for i in (sd.get("items") or []) if isinstance(i, dict)]),
    )
    common_categories = mobile_attachment_categories(common_attachments)
    # 도면팀 AS 도면은 AS 사진이 놓이는 칸에 함께 둔다. 제품이 하나면 사진이 그 제품 칸에 있다.
    add_as_rounds(
        product_items[0]["attachment_categories"] if len(product_items) == 1 else common_categories,
        as_round_images(sd, current_user),
    )
    files = {
        "attachment_preview_items": preview_items,
        "attachment_previews": previews,
        "attachments": attachments,
        "common_attachments": common_attachments,
        "common_attachment_categories": common_categories,
    }
    return files, product_items


def _row_order_columns(order, sd: dict[str, Any]) -> dict[str, Any]:
    """주문 번호 · 손님 · 주소 · 날짜 칸."""
    parties = sd.get("parties") or {}
    site = sd.get("site") or {}
    schedule = sd.get("schedule") or {}
    received = schedule.get("received") or {}
    return {
        "id": order.id,
        # 다음 실측을 크게 보이는 칸에 쓴다. 주문 칸을 바로 읽어 SQL 이 늘지 않는다.
        "measurement_completed": bool(getattr(order, "measurement_completed", False)),
        "lat": getattr(order, "lat", None),
        "lng": getattr(order, "lng", None),
        "customer_name": (parties.get("customer") or {}).get("name") or "-",
        "phone": (parties.get("customer") or {}).get("phone") or "-",
        "address": site.get("address_full") or site.get("address_main") or "-",
        "measurement_date": (schedule.get("measurement") or {}).get("date"),
        "construction_date": (schedule.get("construction") or {}).get("date"),
        "received_date": received.get("date") or getattr(order, "received_date", None),
    }


def _row_people_columns(order, sd: dict[str, Any], batch_ctx) -> dict[str, Any]:
    """담당자 · 발주사 · 주문한 사람 칸."""
    parties = sd.get("parties") or {}
    return {
        # parties.manager 는 보통 dict 지만 이름이나 사람 번호만 든 주문도 있다.
        # dict 로만 여기면 그런 주문 한 건이 휴대폰 목록 전체를 500 으로 만든다.
        "manager_name": manager_label_from_parties(parties) or getattr(order, "manager_name", None) or "-",
        "manager_phone": resolve_manager_phone_for_queue(
            parties,
            order=order,
            manager_phone_map=(batch_ctx.manager_phone_map if batch_ctx is not None else None),
        ),
        "orderer_name": (parties.get("orderer") or {}).get("name") or None,
        # 발주사(orderer)와 주문한 사람(buyer)은 다른 칸이다.
        "buyer_name": (parties.get("buyer") or {}).get("name") or None,
        "buyer_phone": (parties.get("buyer") or {}).get("phone") or None,
    }


def build_mobile_queue_order_row(db, order, current_user=None, *, batch_ctx=None) -> dict[str, Any]:
    """휴대폰 목록과 상세 화면에 보일 주문 한 줄을 만든다.

    batch_ctx 를 주면 주문마다 DB 를 읽지 않고 한꺼번에 읽어 둔 것을 쓴다.
    """
    sd = ensure_dict(getattr(order, "structured_data", None))
    cnt = (
        batch_ctx.attachment_counts.get(order.id, 0)
        if batch_ctx is not None
        else single_attachment_count(db, order.id, sd)
    )
    stage, stage_code, alerts, user_map, quest = _row_stage(db, order, sd, current_user, cnt, batch_ctx)
    files, product_items = _row_files(db, order, sd, current_user, batch_ctx)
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
        **_row_order_columns(order, sd),
        **_row_people_columns(order, sd, batch_ctx),
        "stage": stage,
        "stage_code": stage_code,
        "stage_badge_modifier": stage_badge_modifier(stage),
        "stage_badge_label": stage_badge_label(stage),
        "product_subtitle": product_subtitle_from_sd(sd),
        "alerts": alerts,
        "has_media": erp_has_media(order, cnt),
        "attachments_count": cnt,
        **files,
        "timeline_events": timeline_events,
        "product_items": product_items,
        "amount_summary": mobile_amount_summary(sd),
        "structured_data": sd,
        "role_assignees": resolve_order_role_assignees(sd, order=order, user_map=user_map),
        "current_quest": quest,
        "board_state": build_board_state(order, sd, stage_code, has_current_run=order.id in run_ids, current_quest=quest),
        "drawing_preview_only": bool(batch_ctx is not None and batch_ctx.drawing_preview_only),
    }
