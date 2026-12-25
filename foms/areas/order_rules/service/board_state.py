"""목록에 보일 상태 이름을 정한다."""

from __future__ import annotations

from typing import Any

from foms.areas.order_rules.service.display_fields import _erp_get_stage
from foms.areas.order_rules.service.item_construction_view import partial_board_label, partial_visit_closed
from foms.areas.order_rules.service.policy_constants import STAGE_NAME_TO_CODE
from foms.areas.order_rules.service.quest_approve_cta import display_quest_title
from foms.services.orders.confirm_drawing_gate import revision_status_block
from foms.services.production.nav_target import production_order_link, request_user
from foms.services.production_read_model import _kpi_stage_label_from_erp_stage, fetch_production_current_run_ids


def construction_display_stage(order, structured_data):
    stage = _erp_get_stage(order, structured_data)
    workflow = structured_data.get("workflow")
    history = (workflow.get("history") if isinstance(workflow, dict) else None) or []
    is_started = any(
        isinstance(entry, dict) and str(entry.get("note")).strip() == "시공 시작"
        for entry in history
    )
    if stage in ("CONSTRUCTION", "시공"):
        # 나눠 시공(2단계): [오늘 시공 끝]으로 방문이 닫혔으면 다음 방문은 [시공 시작]부터 — 시공대기로 본다.
        return "시공중" if is_started and not partial_visit_closed(structured_data) else "시공대기"
    if stage in ("COMPLETED", "완료", "AS_WAIT") or stage == "CS":
        return "시공완료"
    if stage == "CONSTRUCTING":
        return "시공중"
    return None


def production_run_ids_for(db: Any, orders: list[Any], sds_by_id: dict[int, Any]) -> set[int]:
    """생산 단계 주문만 골라 current run 이 있는 id 집합. 고른 것이 없으면 쿼리 0회."""
    picked = [
        o for o in orders
        if STAGE_NAME_TO_CODE.get(_erp_get_stage(o, sds_by_id.get(o.id) or {}), '') == 'PRODUCTION'
    ]
    if not picked:
        return set()
    return fetch_production_current_run_ids(db, picked)


def _state(kind, label, tone, *, title="", link_label="", link_endpoint="", link_params=None):
    return {
        "kind": kind,
        "label": label,
        "tone": tone,
        "title": title,
        "link_label": link_label,
        "link_endpoint": link_endpoint,
        "link_params": link_params or {},
    }


def _production_state(order, sd, has_current_run, current_quest, viewer) -> dict | None:
    """생산 단계 칸. 새 도면이 와 있으면 영업이 확정할 도면 작업실로, 아니면 보는 사람의 생산 화면으로 보낸다."""
    if current_quest and not current_quest.get("is_synthesized") and not current_quest.get("is_done"):
        return None
    label = _kpi_stage_label_from_erp_stage("PRODUCTION", has_current_run)
    # 도면 일부만 고치는 중이어도 이 칸은 '도면 수정 중'이다. 도면 상태로만 본다
    block = revision_status_block(sd)
    if block is not None:
        return _state(
            "production",
            label,
            "warn",
            title="도면 수정 중" if block.drawing_status == "RETURNED" else "새 도면 확정 필요",
            link_label="도면 작업실 열기",
            link_endpoint="erp_drawing_workbench.erp_drawing_workbench_detail",
            link_params={"order_id": order.id},
        )
    endpoint, params = production_order_link(order.id, request_user() if viewer is None else viewer)
    return _state(
        "production", label, "soft", link_label="생산 화면 열기", link_endpoint=endpoint, link_params=params
    )


def build_board_state(order, sd, stage_code, *, has_current_run=False, current_quest=None, viewer=None) -> dict | None:
    """주문 한 줄의 보드 단계 칸(글 · 색 · 링크). ``viewer`` 가 None 이면 요청의 사용자로 생산 링크를 고른다."""
    if stage_code == "PRODUCTION":
        return _production_state(order, sd, has_current_run, current_quest, viewer)
    if stage_code == "CONSTRUCTION":
        return _state(
            "construction",
            partial_board_label(sd) or construction_display_stage(order, sd),
            "soft",
            link_label="시공 보드 열기",
            link_endpoint="erp_construction_page.erp_construction_dashboard",
            link_params={"focus_order": order.id},
        )
    if stage_code in ("COMPLETED", "AS_COMPLETED"):
        return _state("completed", "완료", "ok")
    if stage_code in ("AS", "AS_RECEIVED"):
        return _state(
            "as",
            "할 일",
            "warn",
            title=display_quest_title("AS", None),
            link_label="AS 화면 열기",
            link_endpoint="erp_as_page.erp_as_dashboard",
            link_params={"focus_order": order.id},
        )
    return None
