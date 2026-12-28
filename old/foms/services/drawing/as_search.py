"""도면 작업실 보드 검색에서 판 밖 주문(지난 기록) 찾기(읽기 전용) — 단계를 가리지 않는다.

보드는 이미 올라온 줄만 브라우저에서 거른다. 그래서 시공 완료 주문(AS 도면 시작)뿐 아니라 생산 · 시공 단계라도 출고일이
판 창(오늘 앞 7일 ~ 뒤 60일) 밖이거나 날이 없는 주문은 이름을 정확히 쳐도 못 찾았다(12-22 사장님 "이전 기록도 찾게").
이 모듈은 검색어로 그런 주문을 서버에서 한 번에 뽑는다(쿼리 1개, 최대 :data:`MAX_ITEMS` 건, 최근 주문 먼저).
검색어 술어는 대시보드(``workbench.py``)와 같다 — 낱말마다 and. 보드에 이미 있는 주문은 화면(JS)이 뺀다.
"""

from __future__ import annotations

from typing import Any

from sqlalchemy import and_

from foms.services.auth.freelancer_lists import freelancer_mine_sql_filter, is_list_freelancer
from foms.services.erp_dashboard_search import search_query_tokens, visible_order_search_clause
from foms.services.orders.as_drawing import AS_DRAWING_STATUS_KEY, OPEN_STATUSES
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
