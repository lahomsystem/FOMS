"""주문 화면으로 바로 가는 주소를 만든다."""

from __future__ import annotations

from urllib.parse import quote

from foms.areas.order_rules.service.display_fields import erp_get_stage
from foms.areas.order_rules.schemas.document import ensure_dict
from foms.areas.order_rules.service.policy_constants import STAGE_NAME_TO_CODE
from foms.services.production.home_access import PRODUCTION_HOME_PATH
from foms.services.production.nav_target import HOME_ORDER_PARAM, PRODUCTION_HOME_ENDPOINT
from models import Order

# 단계마다 여는 화면. 생산은 누구든 생산 첫 화면으로 간다.
STAGE_DASHBOARD_URL: dict[str, str] = {
    "RECEIVED": "/erp/dashboard",
    "MEASURE": "/erp/measurement",
    "DRAWING": "/erp/drawing-workbench",
    "CONFIRM": "/erp/dashboard",
    "PRODUCTION": PRODUCTION_HOME_PATH,
    "CONSTRUCTION": "/erp/construction/dashboard",
    "CS": "/erp/dashboard",
    "COMPLETED": "/erp/completion",
    "AS": "/erp/as",
    "AS_RECEIVED": "/erp/as",
    "AS_COMPLETED": "/erp/as",
}

# 돌아가기 열쇠. ``erp_production_dashboard`` 는 옛 링크(즐겨찾기 · 옛 알림)에 실려 올 수 있어 열쇠 글자만 받고
# 생산 첫 화면으로 보낸다.
RETURN_TO_BACK_ENDPOINT: dict[str, str] = {
    "erp_measurement_dashboard": "erp_measurement_dashboard.erp_measurement_dashboard",
    "erp_shipment_dashboard": "erp_shipment_page.erp_shipment_dashboard",
    "erp_production_dashboard": PRODUCTION_HOME_ENDPOINT,
    "erp_construction_dashboard": "erp_construction_page.erp_construction_dashboard",
    "erp_drawing_workbench_dashboard": "erp_drawing_workbench.erp_drawing_workbench_dashboard",
    "erp_history_dashboard": "erp_history.history_dashboard",
}


def resolve_edit_return_back_endpoint(return_to: str) -> str:
    """
    Map ``return_to`` query tokens from queue/edit deep links to Flask endpoints.

    Args:
        return_to: Raw ``return_to`` query value from edit or mobile detail URLs.

    Returns:
        Blueprint endpoint name for ``url_for``.
    """
    token = (return_to or "").strip()
    return RETURN_TO_BACK_ENDPOINT.get(token, "erp_dashboard.erp_dashboard")


def resolve_order_stage_code(order: Order) -> str:
    """ERP 주문의 지금 단계를 영문 이름으로 준다.

    :param order: 주문.
    :return: 단계 이름(예: ``DRAWING``, ``MEASURE``).
    """
    sd = ensure_dict(order.structured_data)
    stage_raw = order.erp_stage_code or order.status or erp_get_stage(order, sd) or ""
    if str(stage_raw).lower() in {"erpbeta", "erporder"}:
        stage_raw = erp_get_stage(order, sd) or "RECEIVED"
    return STAGE_NAME_TO_CODE.get(stage_raw, stage_raw) or "RECEIVED"


def load_focus_order_only(base_query, focus_order_id: int | None) -> list[Order]:
    """``focus_order`` 가 있으면 그 주문 한 줄만 남긴다(없으면 빈 목록).

    ``q`` 와 함께 와도 ``q`` 는 검색 칸에 채울 글일 뿐이다. 이름이나 전화가 맞는 다른 주문까지 넓히지 않는다.
    """
    if not focus_order_id:
        return []
    row = base_query.filter(Order.id == focus_order_id).first()
    return [row] if row else []


def build_order_queue_focus_href(
    order: Order,
    *,
    search_query: str | None = None,
) -> str:
    """
    Build mobile search deep link to the stage queue with card focus.

    Lands on the same queue-card surfaces as each workflow tab (not ``/edit``).

    Args:
        order: ERP order row.
        search_query: Optional search term to pre-filter the queue list.

    Returns:
        Relative URL with ``focus_order`` (and ``view=queue`` on home when needed). 생산 단계는 누구든
        ``/erp/production/home?order=<id>``.
    """
    stage_code = resolve_order_stage_code(order)
    base = STAGE_DASHBOARD_URL.get(stage_code, "/erp/dashboard").split("?")[0]
    if base == PRODUCTION_HOME_PATH:
        # 생산 첫 화면은 ``order=`` 하나로 그 주문의 날을 고른다. 검색어는 첫 화면이 읽지 않는다.
        return f"{PRODUCTION_HOME_PATH}?{HOME_ORDER_PARAM}={order.id}"
    params: list[str] = []

    if stage_code == "AS_COMPLETED":
        params.append("tab=completed")
    elif stage_code in ("AS", "AS_RECEIVED"):
        params.append("tab=incomplete")
    elif base in ("/erp/dashboard",):
        params.append("view=queue")

    trimmed_q = (search_query or "").strip()
    if trimmed_q:
        params.append(f"q={quote(trimmed_q, safe='')}")

    params.append(f"focus_order={order.id}")
    return f"{base}?{'&'.join(params)}"
