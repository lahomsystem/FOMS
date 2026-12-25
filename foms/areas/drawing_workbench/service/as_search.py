"""AS 주문 찾기의 규칙."""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.areas.drawing_as.service.drawing import AS_DRAWING_STATUS_KEY, OPEN_STATUSES
from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, is_list_freelancer
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.orders.erp_policy_constants import STAGE_LABELS
from models import Order

MIN_CHARS = 2
MAX_QUERY_CHARS = 60
MAX_ITEMS = 20
DETAIL_URL = "/erp/drawing-workbench/{id}"

# 사람이 읽는 단계 이름 — '완료'는 '시공 완료'로 풀어 쓰고, 나머지는 ERP 단계 이름 정본을 따른다.
_STAGE_LABELS = {"COMPLETED": "시공 완료", "완료": "시공 완료", "CS": "AS 단계"}


def stage_label(code: Any) -> str:
    key = str(code or "").strip()
    return _STAGE_LABELS.get(key) or STAGE_LABELS.get(key.upper()) or key or "단계 모름"


def search_ended_orders(db: Any, raw_q: Any, user: Any = None) -> list[dict[str, Any]]:
    """검색어에 맞는 주문 줄(모든 단계 · 협력사 주문 포함, 삭제 · 초안 제외). 2자 미만이면 빈 목록.

    켜진 프리랜서(``user``)는 연결 표의 내 주문만 찾는다 — 모든 단계로 넓힌 검색이 남의 주문을 보이지 않게.

    Returns:
        ``[{id, customer, stage_label, as_open, url}]`` — 최근 주문 먼저, 최대 :data:`MAX_ITEMS` 건.
    """
    tokens = search_query_tokens(str(raw_q or "").strip()[:MAX_QUERY_CHARS])  # '#5335' 는 '5335' 로 풀린다
    if len("".join(tokens)) < MIN_CHARS:
        return []
    as_status = Order.structured_data[AS_DRAWING_STATUS_KEY].as_string().label("as_status")
    query = db.query(Order.id, Order.customer_name, Order.erp_stage_code, as_status)
    if user is not None and is_list_freelancer(user):
        query = query.filter(*freelancer_mine_sql_filter(user))
    rows = (
        query
        .filter(
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            and_(*[visible_order_search_clause(tok) for tok in tokens]),
        )
        .order_by(Order.created_at.desc(), Order.id.desc())
        .limit(MAX_ITEMS)
        .all()
    )
    return [
        {
            "id": int(r.id),
            "customer": str(r.customer_name or ""),
            "stage_label": stage_label(r.erp_stage_code),
            "as_open": str(r.as_status or "") in OPEN_STATUSES,
            "url": DETAIL_URL.format(id=int(r.id)),
        }
        for r in rows
    ]
