"""시공 화면 목록의 한 줄과 위쪽 단계 숫자를 만든다."""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Any

from sqlalchemy.orm import Query

from foms.areas.construction_home.queries.orders import compute_construction_kpis_and_badges
from foms.areas.construction_home.queries.previews import (
    build_construction_preview_attachments_map,
    collect_preview_items,
    count_preview_attachments,
)
from foms.areas.construction_home.schemas.stages import construction_stage_badge_modifier, wait_label_for_stage
from foms.areas.construction_home.service.as_open_label import as_view_flags
from foms.areas.construction_home.service.workmode_fields import workmode_display_fields
from foms.core.order_doc import read_doc
from foms.services.erp_display import _erp_alerts, _erp_has_media, self_measurement_four_checks_done
from foms.services.erp_mobile_order_display import resolve_manager_phone_for_queue
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.order_hold.listing import settle_alerts
from foms.services.order_hold.work import work_hold
from foms.services.orders.board_state_display import construction_display_stage
from foms.services.orders.item_construction_view import production_split_listed
from foms.services.orders.manager_names import manager_label_from_parties
from foms.services.orders.remake_state import card_view as remake_card_view
from foms.services.orders.schedule_row_kind import row_is_as


def enrich_construction_mobile_rows(
    rows: list[dict[str, Any]],
    db: Any,
    *,
    mobile_v2_active: bool = False,
    drawing_only: bool = False,
) -> None:
    """줄마다 단계 표시의 모양 이름과 미리 볼 그림을 채운다.

    Args:
        rows: :func:`build_construction_row_dtos` 가 만든 줄. 그 자리에서 고친다.
        db: DB 세션.
        mobile_v2_active: 휴대폰 화면인지. 아니면 그림을 읽지 않고 비워 둔다.
        drawing_only: 시공팀이면 True. 도면만 보인다.
    """
    # 한 쪽에 있는 줄의 첨부를 한 번에 읽는다. 줄마다 따로 읽지 않는다.
    preview_map = (
        build_construction_preview_attachments_map(db, rows, drawing_only=drawing_only)
        if mobile_v2_active
        else {}
    )
    for row in rows:
        stage = row.get("stage")
        row["stage_badge_modifier"] = construction_stage_badge_modifier(
            str(stage) if stage is not None else None
        )
        row["construction_thumb_active"] = mobile_v2_active
        row["drawing_preview_only"] = drawing_only
        if not mobile_v2_active:
            row["thumbnail_url"] = None
            row["attachment_previews"] = []
            row["attachment_preview_items"] = []
            continue
        oid = row.get("id")
        preloaded = preview_map.get(int(oid)) if oid else None
        preview_items = collect_preview_items(
            row, db, drawing_only=drawing_only, preloaded_attachments=preloaded
        )
        preview_urls = [item["view"] for item in preview_items]
        row["attachment_preview_items"] = preview_items
        row["attachment_previews"] = preview_urls
        row["thumbnail_url"] = preview_items[0]["thumb"] if preview_items else None
        if drawing_only:
            row["attachments_count"] = count_preview_attachments(
                row,
                db,
                drawing_only=True,
                preloaded_count=(len(preloaded) if preloaded is not None else None),
            )


def _row_stage(order: Any, structured_data: dict[str, Any], *, keep_production: bool, keep: bool) -> str:
    """줄에 보일 단계를 정한다. 빈 글이면 이 화면에 보이지 않을 집이다.

    시공 단계가 아니어도 나눠 시공하는 집은 '생산중'으로 보인다. ``keep`` 이면 생산 단계 집은 '생산중',
    그 전 단계 집은 '도면 대기' · '실측 대기'로 보인다.
    """
    display_stage = construction_display_stage(order, structured_data)
    if keep_production and row_is_as(order):
        return "AS 방문"
    if display_stage:
        return display_stage
    in_production = str(order.erp_stage_code or "").strip().upper() in ("PRODUCTION", "생산")
    if (keep and in_production) or production_split_listed(order, structured_data):
        return "생산중"
    return wait_label_for_stage(order.erp_stage_code) if keep else ""


def _row_dto(
    order: Any,
    structured_data: dict[str, Any],
    *,
    stage: str,
    attachments_count: int,
    manager_phone_map: dict[str, str],
) -> dict[str, Any]:
    """주문 하나를 목록 한 줄이 쓰는 값으로 바꾼다."""
    parties = structured_data.get("parties") or {}
    customer = parties.get("customer") or {}
    site = structured_data.get("site") or {}
    schedule = structured_data.get("schedule") or {}
    as_received_date = getattr(order, "as_received_date", None) or ""
    workmode_product_label, workmode_spec_display = workmode_display_fields(structured_data)
    return {
        "id": order.id,
        "is_erp_order": order.is_erp_order,
        "is_self_measurement": getattr(order, "is_self_measurement", False),
        "structured_data": structured_data,
        "customer_name": customer.get("name") or "-",
        "address": site.get("address_full") or site.get("address_main") or "-",
        "stage": stage,
        "hold": work_hold(structured_data, order.status),  # 막지 않고 알려만 주는 보류. 스위치가 꺼져 있으면 None
        "alerts": settle_alerts(_erp_alerts(order, structured_data, attachments_count), structured_data, order.status),
        "has_media": _erp_has_media(order, attachments_count),
        "attachments_count": attachments_count,
        "orderer_name": ((parties.get("orderer") or {}).get("name") or "").strip() or None,
        "owner_team": "CONSTRUCTION",
        "measurement_date": (schedule.get("measurement") or {}).get("date"),
        "construction_date": (schedule.get("construction") or {}).get("date"),
        "manager_name": manager_label_from_parties(structured_data.get("parties")) or "-",
        "manager_phone": resolve_manager_phone_for_queue(
            parties, order=order, manager_phone_map=manager_phone_map
        ),
        "phone": customer.get("phone") or "-",
        "as_received_date": as_received_date,
        "as_received_done": bool(as_received_date.strip()),
        **as_view_flags(structured_data),
        # 열린 재시공이 있으면 휴대폰 목록이 완료 단추를 감춘다.
        "remake": remake_card_view(structured_data),
        "workmode_product_label": workmode_product_label,
        "workmode_spec_display": workmode_spec_display,
    }


def build_construction_row_dtos(
    orders: Iterable[Any],
    att_counts: dict[int, int],
    f_stage: str,
    *,
    keep_production: bool = False,
    wait_ids: Iterable[int] = (),
) -> list[dict[str, Any]]:
    """주문을 시공 화면의 줄로 바꾼다. 차례를 바꾸거나 쪽을 나누지는 않는다.

    자가실측을 덜 마친 집, 보일 단계가 없는 집, 고른 단계와 다른 집은 뺀다.

    Args:
        orders: 줄로 만들 주문.
        att_counts: 주문 번호 → 첨부 수.
        f_stage: 고른 단계('' 또는 시공대기 · 시공중 · 시공완료).
        keep_production: 태블릿 첫 화면과 상세에서 켠다. 시공일이 잡힌 생산 단계 집도 '생산중'으로 남기고,
            그날 AS 방문으로 든 집은 'AS 방문'으로 보인다.
        wait_ids: PC 목록에 더한 생산 전 · 생산 단계 주문 번호. 이 집만 '생산중' · '도면 대기' · '실측 대기'로 남긴다.
    """
    rows: list[dict[str, Any]] = []
    # 실측 담당자 연락처는 한 번만 읽어 모든 줄이 함께 쓴다.
    manager_phone_map = build_measurement_manager_phone_map()
    wait_set = set(wait_ids or ())
    for order in orders:
        if getattr(order, "is_self_measurement", False) and not self_measurement_four_checks_done(order):
            continue
        structured_data = read_doc(order.structured_data)
        keep = keep_production or order.id in wait_set
        stage = _row_stage(order, structured_data, keep_production=keep_production, keep=keep)
        if not stage or (f_stage and stage != f_stage):
            continue
        rows.append(
            _row_dto(
                order,
                structured_data,
                stage=stage,
                attachments_count=att_counts.get(order.id, 0),
                manager_phone_map=manager_phone_map,
            )
        )
    return rows


def compute_construction_summary_blob(query: Query, split_ids: Sequence[int] = ()) -> dict[str, Any]:
    """단계마다의 집 수와 위쪽 숫자를 캐시에 담을 한 묶음으로 만든다."""
    step_stats, kpis = compute_construction_kpis_and_badges(query, split_ids)
    return {"step_stats": step_stats, "kpis": kpis}


def build_construction_process_steps(step_stats: dict[str, dict[str, int]]) -> list[dict[str, Any]]:
    """단계 칸(시공대기 · 시공중 · 시공완료)에 보일 숫자를 차례대로 늘어놓는다."""
    return [
        {"label": "시공대기", "display": "시공대기", **step_stats["시공대기"]},
        {"label": "시공중", "display": "시공중", **step_stats["시공중"]},
        {"label": "시공완료", "display": "시공완료", **step_stats["시공완료"]},
    ]
