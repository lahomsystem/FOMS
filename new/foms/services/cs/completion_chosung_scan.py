"""완료 화면 초성 찾기 — 맞춰 보는 데 필요한 칸만 읽고, 맞은 주문만 줄째 읽는다(설계서 2026-12-19-order-read-lighter 4.3.2).

맞춤 규칙은 통합 검색(`foms.services.foms_unified_search`)의 것을 그대로 쓴다.
"""
from types import SimpleNamespace

from foms.services.foms_unified_search import (
    _matches_phone,
    _order_customer_name,
    _order_phone,
    matches_query,
)
from models import Order

# 검색(q) 결과 상한 — SQL 필터 후 cap (창 밖 누락 없음, 동명 다수만 제한)
COMPLETION_SEARCH_LIMIT = 500
# 초성 검색: 훑는 최신 주문 수 상한
COMPLETION_CHOSUNG_SCAN_LIMIT = 2000


def completion_order_matches_query(order: Order, query: str) -> bool:
    """Python-side match for chosung and post-filter parity with unified search."""
    if matches_query(_order_customer_name(order), query):
        return True
    if _matches_phone(_order_phone(order), order.erp_phone_digits, query):
        return True
    for field in (str(order.id), order.product, order.address, order.manager_name):
        if matches_query(field, query):
            return True
    return False


def load_chosung_matches(base, query: str) -> list[Order]:
    """초성 찾기: 맞춰 보는 데 필요한 칸만 먼저 읽고, 맞은 주문만 줄째 읽는다(설계서 4.3.2).

    1번째 쿼리는 최신 2,000건의 id · 이름 · 전화 · 상품 · 주소 · 담당자와 structured_data 의
    parties.customer 가지만 읽는다(주문 문서 통째로 읽지 않는다). 맞춤 규칙은 옛 함수
    `completion_order_matches_query` 한 벌이고, 같은 속성 이름을 가진 대역 객체로 넘긴다.
    2번째 쿼리는 맞은 주문 번호(500건 상한)만 줄째 읽어 처음 순서대로 돌려준다.
    """
    customer_branch = Order.structured_data["parties"]["customer"]
    rows = (
        base.with_entities(
            Order.id, Order.customer_name, Order.phone, Order.erp_phone_digits,
            Order.product, Order.address, Order.manager_name,
            customer_branch.label("customer_branch"),
        )
        .order_by(Order.id.desc())
        .limit(COMPLETION_CHOSUNG_SCAN_LIMIT)
        .all()
    )
    matched_ids: list[int] = []
    for row in rows:
        stand_in = SimpleNamespace(
            id=row.id,
            customer_name=row.customer_name,
            phone=row.phone,
            erp_phone_digits=row.erp_phone_digits,
            product=row.product,
            address=row.address,
            manager_name=row.manager_name,
            structured_data={"parties": {"customer": row.customer_branch}},
        )
        if completion_order_matches_query(stand_in, query):
            matched_ids.append(row.id)
            if len(matched_ids) >= COMPLETION_SEARCH_LIMIT:
                break
    if not matched_ids:
        return []
    by_id = {o.id: o for o in base.filter(Order.id.in_(matched_ids)).all()}
    return [by_id[i] for i in matched_ids if i in by_id]
