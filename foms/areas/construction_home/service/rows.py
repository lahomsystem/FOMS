"""시공 화면 목록의 한 줄과 위쪽 단계 숫자를 만든다."""

from __future__ import annotations

from typing import Any, Sequence

from sqlalchemy.orm import Query

from foms.areas.construction_home.queries.orders import compute_construction_kpis_and_badges
from foms.areas.construction_home.queries.previews import (
    _collect_preview_items,
    build_construction_preview_attachments_map,
    count_preview_attachments,
)
from foms.areas.construction_home.schemas.stages import construction_stage_badge_modifier, wait_label_for_stage
from foms.areas.construction_home.service.as_open_label import as_view_flags
from foms.areas.construction_home.service.workmode_fields import _workmode_display_fields
from foms.services.erp_display import _ensure_dict, _erp_alerts, _erp_has_media, self_measurement_four_checks_done
from foms.services.erp_mobile_order_display import resolve_manager_phone_for_queue
from foms.services.estimate_service import build_measurement_manager_phone_map
from foms.services.orders.board_state_display import construction_display_stage as _display_stage_for_order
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
    """Attach v1.1 badge + thumbnail fields to construction ``paginated_orders`` dicts.

    Args:
        rows: Mutable list of row dicts built in ``construction.dashboard``.
        db: SQLAlchemy session for attachment lookup.
        drawing_only: When True (시공팀), show drawing-category previews only.
    """
    # N+1 제거: 미리보기 첨부를 페이지 전체 1회 in_ 조회로 사전 그룹화(행마다 조회 X).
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
        preview_items = _collect_preview_items(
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


def build_construction_row_dtos(orders, att_counts, f_stage, *, keep_production=False, wait_ids=()):
    """시공 대시보드 표시용 row DTO 조립 (구 erp_construction_dashboard enriched 루프). 동작 보존.

    자가실측 미완료 / 표시단계 없음 / f_stage 불일치는 기존대로 건너뛴다(verbatim).
    필터링·정렬·pagination 결정은 하지 않는다(라우트 유지).

    Args:
        orders: 표시 후보 Order 객체 리스트.
        att_counts: order_id -> 첨부 수.
        f_stage: 단계 필터('' 또는 시공대기/시공중/시공완료).
        keep_production: 태블릿 시공 첫 화면 · 상세(설계서 tablet-production-ui §13, D42 ①) — 생산 단계 줄도
            버리지 않고 표시 단계 '생산중' 으로 남긴다(시공일이 잡힌 집). AS 방문 줄로 든 집(그날 줄 종류, D43)은 'AS 방문'.
        wait_ids: PC 목록에 더한 생산 전 · 생산 단계 집 번호(``pc_list_wait.scheduled_wait_ids``) — 이 집만
            ``keep_production`` 처럼 '생산중' · '도면 대기' · '실측 대기'로 남긴다(사장님 2026-12-17).

    Returns:
        list[dict]: 원본 enriched와 동일 구조.
    """
    enriched = []
    # N+1 제거: 실측담당자 연락처는 출고 설정 1회 로드로 만든 map을 행마다 재사용.
    # (이전엔 행마다 load_erp_shipment_settings 재조회 → 브라우즈 최대 300행 N+1)
    manager_phone_map = build_measurement_manager_phone_map()
    wait_set = set(wait_ids or ())
    for order in orders:
        keep = keep_production or order.id in wait_set
        if getattr(order, "is_self_measurement", False) and not self_measurement_four_checks_done(order):
            continue
        structured_data = _ensure_dict(order.structured_data)
        display_stage = _display_stage_for_order(order, structured_data)
        if keep_production and row_is_as(order):
            display_stage = 'AS 방문'
        elif not display_stage and (keep and str(order.erp_stage_code or '').strip().upper() in ('PRODUCTION', '생산')
                                    or production_split_listed(order, structured_data)):  # 나눠 시공 생산 줄(2단계)
            display_stage = '생산중'
        elif not display_stage and keep and wait_label_for_stage(order.erp_stage_code):
            display_stage = wait_label_for_stage(order.erp_stage_code)  # 첫 화면 '도면 대기' · '실측 대기' 줄을 눌러 들어온 집 — 시공 단추 없이 보인다
        if not display_stage:
            continue
        if f_stage and display_stage != f_stage:
            continue

        alerts = _erp_alerts(order, structured_data, att_counts.get(order.id, 0))
        workmode_product_label, workmode_spec_display = _workmode_display_fields(structured_data)
        enriched.append(
            {
                "id": order.id,
                "is_erp_order": order.is_erp_order,
                "is_self_measurement": getattr(order, "is_self_measurement", False),
                "structured_data": structured_data,
                "customer_name": (((structured_data.get("parties") or {}).get("customer") or {}).get("name")) or "-",
                "address": (
                    ((structured_data.get("site") or {}).get("address_full"))
                    or ((structured_data.get("site") or {}).get("address_main"))
                )
                or "-",
                "stage": display_stage,
                "alerts": alerts,
                "has_media": _erp_has_media(order, att_counts.get(order.id, 0)),
                "attachments_count": att_counts.get(order.id, 0),
                "orderer_name": (((structured_data.get("parties") or {}).get("orderer") or {}).get("name") or "").strip()
                or None,
                "owner_team": "CONSTRUCTION",
                "measurement_date": (((structured_data.get("schedule") or {}).get("measurement") or {}).get("date")),
                "construction_date": (((structured_data.get("schedule") or {}).get("construction") or {}).get("date")),
                "manager_name": manager_label_from_parties(structured_data.get("parties")) or "-",
                "manager_phone": resolve_manager_phone_for_queue(
                    structured_data.get("parties") or {},
                    order=order,
                    manager_phone_map=manager_phone_map,
                ),
                "phone": (((structured_data.get("parties") or {}).get("customer") or {}).get("phone")) or "-",
                "as_received_date": getattr(order, "as_received_date", None) or "",
                "as_received_done": bool((getattr(order, "as_received_date", None) or "").strip()),
                **as_view_flags(structured_data),  # as_label · as_open(현장 상세 AS 띠) · as_completed(끝난 AS 는 [AS 접수])
                "remake": remake_card_view(structured_data),  # 열린 재시공 건 — 폰 옛 목록이 완료 단추를 감춘다
                # 태블릿 workmode 카드용 표시 필드(파생만; ''는 미표시).
                "workmode_product_label": workmode_product_label,
                "workmode_spec_display": workmode_spec_display,
            }
        )
    return enriched


def compute_construction_summary_blob(query: Query, split_ids: Sequence[int] = ()) -> dict[str, Any]:
    """KPI + step_stats JSON DTO for micro-cache."""
    step_stats, kpis = compute_construction_kpis_and_badges(query, split_ids)
    return {"step_stats": step_stats, "kpis": kpis}


def build_construction_process_steps(step_stats: dict[str, dict[str, int]]) -> list[dict[str, Any]]:
    """Process step tiles from step_stats."""
    return [
        {"label": "시공대기", "display": "시공대기", **step_stats["시공대기"]},
        {"label": "시공중", "display": "시공중", **step_stats["시공중"]},
        {"label": "시공완료", "display": "시공완료", **step_stats["시공완료"]},
    ]
