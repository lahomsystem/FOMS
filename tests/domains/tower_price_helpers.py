"""모바일 홈 달력 시공 금액의 얇은 문서 시험 공용 재료 — 표본 · 시드 · 옛 길 본문.

SQLite 레인(``tests/domains/test_tower_price_projection.py``)과 PG 레인
(``tests/postgres/test_tower_price_projection_pg.py``)이 같은 표본과 같은 옛 길을 쓴다.
옛 길은 주문 문서를 통째로 읽던 ``_construction_amount_parts`` 의 본문을 그대로 남긴 것이다.
"""
from __future__ import annotations

import copy
import uuid
from typing import Any

import foms.services.orders.dashboard_control_tower as ct
from foms.services.erp_display import _ensure_dict, erp_shipping_price_from_structured
from models import Order, OrderScheduleDate, PartnerOrg
from tests.domains.settlement_source_helpers import SHAPES

#: 정산 표본에 더한 표본 — 할인과 자유 입력이 서로 상쇄되지 않아 그 칸이 빠지면 금액이 달라지는 주문.
EXTRA_SHAPES: dict[str, Any] = {
    "할인-자유입력": {"items": [{"product_name": "붙박이장", "price": 2_000_000}],
                    "payment": {"discount": "100,000", "free_input": "배송: 30,000"}},
    "레거시-자유입력": {"items": [{"price": 900_000}],
                    "payments": {"free_input": {"value": "양중: 40,000"}}},
}

#: 표본 라벨 → 문서(정산 표본 + 위 표본). 두 시험 파일이 같은 것을 돌린다.
TOWER_SHAPES: dict[str, Any] = {**{label: sd for label, (sd, _attrs) in SHAPES.items()}, **EXTRA_SHAPES}

#: 달력 시험의 한 달(2026-11) 날짜 전부.
MONTH = [f"2026-11-{day:02d}" for day in range(1, 31)]

#: 발주 · 영발 보냄 표시 조합. 키 이름: ``channeltalk_push`` = 영발, ``channeltalk_push_drawing`` = 발주.
PUSH_VARIANTS: dict[str, dict[str, Any]] = {
    "표시없음": {},
    "영발만": {"channeltalk_push": {"pushed": True, "sent_at": "2026-11-01T01:00:00+00:00"}},
    "발주만": {"channeltalk_push_drawing": {"pushed": True, "sent_at": "2026-11-02T01:00:00+00:00"}},
    "둘다": {"channeltalk_push": {"pushed": True, "sent_at": "2026-11-01T01:00:00+00:00"},
             "channeltalk_push_drawing": {"pushed": True, "sent_at": "2026-11-02T01:00:00+00:00"}},
}

#: 시공일 갈래 — 하루 · 이틀 · 이달 안 사흘 · 달을 걸친 이틀.
DATE_PLANS: tuple[tuple[str, ...], ...] = (
    ("2026-11-03",),
    ("2026-11-04", "2026-11-05"),
    ("2026-11-10", "2026-11-11", "2026-11-12"),
    ("2026-11-30", "2026-12-02"),
)

WISH_DATE = "2026-11-09"


def _order_values(name: str, sd: Any) -> dict[str, Any]:
    return {"received_date": "2026-11-01", "customer_name": name, "phone": "010-0000-0000",
            "address": "서울", "product": "붙박이장", "status": "PRODUCTION",
            "erp_stage_code": "PRODUCTION", "is_erp_order": True, "structured_data": sd}


def seed_tower_orders(session: Any) -> list[int]:
    """표본 × 보냄 표시 조합마다 주문 1건을 넣고 시공 일정 줄을 단다(flush 만, 커밋은 호출자).

    발주만 · 영발만 · 둘 다 · 표시 없음을 모두 만들고, 시공일은 갈래를 돌려 가며 하루 · 여러 날 ·
    달을 걸친 날을 섞는다. 시공이 아닌 일정 줄(실측)도 한 건 달아 걸러지는지 본다. 협력사 희망
    시공일 주문도 한 건 넣는다(희망 시공일 읽기는 바뀌지 않는 길이다).

    Returns:
        만든 주문 번호 목록(희망 시공일 주문 포함).
    """
    ids: list[int] = []
    index = 0
    for label, sd in TOWER_SHAPES.items():
        for variant, push in PUSH_VARIANTS.items():
            doc = copy.deepcopy(sd)
            if isinstance(doc, dict):
                doc.update(copy.deepcopy(push))
            order = Order(**_order_values(f"TWR-{label}-{variant}", doc))
            session.add(order)
            session.flush()
            for date in DATE_PLANS[index % len(DATE_PLANS)]:
                session.add(OrderScheduleDate(order_id=order.id, kind="construction",
                                              date=date, source="beta_schedule"))
            index += 1
            ids.append(order.id)
    session.add(OrderScheduleDate(order_id=ids[0], kind="measurement", date="2026-11-20",
                                  source="beta_schedule"))
    ids.append(_seed_wish_order(session))
    session.flush()
    return ids


def _seed_wish_order(session: Any) -> int:
    """협력사 희망 시공일 주문 — 우리 시공일 줄이 없고 희망일만 있다(문서 통째 읽기 길)."""
    org = PartnerOrg(name=f"시험가구-{uuid.uuid4().hex[:8]}")
    session.add(org)
    session.flush()
    sd = {"partner_intake": {"requested_construction": {"date": WISH_DATE, "time": "오후"}},
          "totals": {"items_total": 7_000_000}, "items": [{"price": 7_000_000}]}
    order = Order(**_order_values("TWR-희망일", sd), partner_org_id=org.id)
    order.erp_stage_code = "MEASURE"
    session.add(order)
    session.flush()
    return order.id


def old_construction_amount_parts(base: Any, date_strs: list[str]) -> tuple[dict, int, dict, int]:
    """바꾸기 전 길 — 일정 줄마다 (날짜, 번호, 문서 통째)를 읽는다. 본문은 옛 함수 그대로."""
    if not date_strs:
        return {}, 0, {}, 0
    rows = (
        base.join(OrderScheduleDate, OrderScheduleDate.order_id == Order.id)
        .filter(OrderScheduleDate.kind == 'construction', OrderScheduleDate.date.in_(date_strs))
        .with_entities(OrderScheduleDate.date, Order.id, Order.structured_data)
        .all()
    )
    price_of: dict[int, int] = {}
    pushed_ids: set[int] = set()
    drawing_ids: set[int] = set()
    by_date: dict[str, int] = {}
    seen: set[tuple[str, int]] = set()
    for date_str, order_id, sd in rows:
        key = (str(date_str), int(order_id))
        if key in seen:
            continue
        seen.add(key)
        ct._record_construction_price(sd, price_of, pushed_ids, drawing_ids, key[1])
    dates_of = ct._construction_dates_of(base, price_of)
    pushed_by: dict[str, int] = {}
    for date_str, order_id in seen:
        share = ct.split_price_by_day(price_of[order_id], dates_of.get(order_id, [date_str]), date_str)
        by_date[date_str] = by_date.get(date_str, 0) + share
        if order_id in pushed_ids:
            pushed_by[date_str] = pushed_by.get(date_str, 0) + share
    for _order_id, date_str, sd in ct.pending_request_rows(base, date_strs):
        by_date[date_str] = by_date.get(date_str, 0) + (erp_shipping_price_from_structured(_ensure_dict(sd)) or 0)
    drawing_total = sum(price_of[order_id] for order_id in drawing_ids)
    return by_date, sum(by_date.values()), pushed_by, drawing_total


#: 맞대기에 쓰는 날짜 묶음 — 한 달 전부 · 한 주 · 하루 · 시공이 없는 날.
DATE_SETS: dict[str, list[str]] = {
    "한 달": MONTH,
    "한 주": MONTH[2:9],
    "하루": ["2026-11-04"],
    "달 걸침": ["2026-11-30", "2026-12-02"],
    "희망일": [WISH_DATE],
    "빈 날": ["2026-11-25"],
}
