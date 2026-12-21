"""도면 작업실 보드 검색에서 끝난 주문 찾기(읽기 전용) — 시공 완료 · AS 단계 주문.

보드는 이미 올라온 줄만 브라우저에서 거른다. 그래서 열린 AS 도면 회차가 없는 시공 완료 주문은 못 찾고 AS 도면을 시작할 수 없었다.
이 모듈은 검색어로 그런 주문을 서버에서 한 번에 뽑는다(쿼리 1개, 최대 10건, 최근 주문 먼저).
검색어 술어는 대시보드(``workbench.py``)와 같다 — 낱말마다 and. 협력사 주문은 AS 도면 시작이 막혀 있어 뺀다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.services.drawing_workbench_read_model import AS_DRAWING_STAGE_CODES
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.orders.as_drawing import AS_DRAWING_STATUS_KEY, OPEN_STATUSES
from models import Order

MIN_CHARS = 2
MAX_QUERY_CHARS = 60
MAX_ITEMS = 10
DETAIL_URL = "/erp/drawing-workbench/{id}"

# 사람이 읽는 단계 이름 — 시공이 끝난 주문이라 '완료'는 '시공 완료'로 풀어 쓴다.
_STAGE_LABELS = {"COMPLETED": "시공 완료", "완료": "시공 완료", "CS": "AS 단계"}


def stage_label(code: Any) -> str:
    return _STAGE_LABELS.get(str(code or "").strip(), "시공 완료")


def search_ended_orders(db: Any, raw_q: Any) -> list[dict[str, Any]]:
    """검색어에 맞는 시공 완료 · AS 단계 주문 줄. 2자 미만이면 빈 목록.

    Returns:
        ``[{id, customer, stage_label, as_open, url}]`` — 최근 주문 먼저, 최대 :data:`MAX_ITEMS` 건.
    """
    tokens = search_query_tokens(str(raw_q or "").strip()[:MAX_QUERY_CHARS])  # '#5335' 는 '5335' 로 풀린다
    if len("".join(tokens)) < MIN_CHARS:
        return []
    as_status = Order.structured_data[AS_DRAWING_STATUS_KEY].as_string().label("as_status")
    rows = (
        db.query(Order.id, Order.customer_name, Order.erp_stage_code, as_status)
        .filter(
            Order.active_filter(),
            Order.is_erp_order.is_(True),
            Order.partner_org_id.is_(None),
            Order.erp_stage_code.in_(AS_DRAWING_STAGE_CODES),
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
