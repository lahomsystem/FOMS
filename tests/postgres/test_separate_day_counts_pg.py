"""별도 시공 ⑤ — 달력 건수에서 별도 빼기(PG 레인): 실 PostgreSQL(psycopg3 서버 바인딩)에서도 SQLite 레인과 같은 수.

SQLite 레인(``tests/domains/test_separate_install_calendars_1203.py``)이 못 보는 것 둘:
* 시공자 칸 JSON 경로(``structured_data -> 'shipment' -> 'construction_workers'``)를 PG 가 목록으로 돌려주는가.
* 지방 상차 술어(``ship_dates.on_loading_condition`` — 가장 이른 시공일 상관 서브쿼리)가 일정 표를 이미 이은 문장 안에서도
  그 주문의 시공일 전부에서 고르는가(그날 줄 하나로 좁혀지지 않는가).
설계서 docs/specs/2026-12-03-separate-install-count_SPEC.md §12-14(사장님 답 "달력 둘만 빼기"). 모든 이름은 가짜 값이다.
"""

from __future__ import annotations

import time

from sqlalchemy.orm import Session

from foms.services.shipment.separate_day_counts import construction_counts_ours
from models import Order, OrderScheduleDate, PartnerOrg

_D0, _D1, _D2 = "2031-03-01", "2031-03-04", "2031-03-05"
_SEP = {"가짜행거외주": "outsource"}


def _order(session: Session, name: str, workers: list[str], *, regional: bool = False, loading: str | None = None,
           dates: tuple[str, ...] = (_D1,), org_id: int | None = None, wish: str | None = None) -> int:
    item = {"product_name": "가짜장", "spec_width": "1500", "quantity": 1}
    if len(dates) > 1:
        item["construction_date"] = dates[1]
    sd = {"parties": {"customer": {"name": name}}, "workflow": {"stage": "DRAWING" if wish else "CONSTRUCTION"},
          "items": [item], "shipment": {"construction_workers": workers}}
    if dates:
        sd["schedule"] = {"construction": {"date": dates[0]}}
    if wish:
        sd["partner_intake"] = {"requested_construction": {"date": wish, "time": "오후"}}
    order = Order(received_date=_D0, customer_name=name, phone="010-0000-0000", address="가짜시 가짜구 1", product="가짜장",
                  status="DRAWING" if wish else "CONSTRUCTION", manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code="DRAWING" if wish else "CONSTRUCTION", is_regional=regional,
                  shipping_scheduled_date=loading, partner_org_id=org_id)
    session.add(order)
    session.flush()
    have = {str(d) for (d,) in session.query(OrderScheduleDate.date)
            .filter(OrderScheduleDate.order_id == order.id, OrderScheduleDate.kind == "construction")}
    for day in dates:
        if day not in have:
            session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="test"))
    session.flush()
    return order.id


def test_construction_counts_ours_on_pg(pg_session: Session) -> None:
    org = PartnerOrg(name=f"가짜협력-{int(time.time() * 1_000_000) % 10_000_000}")
    pg_session.add(org)
    pg_session.flush()
    ids = [
        _order(pg_session, "가짜우리", ["가짜우리A"]),
        _order(pg_session, "가짜외주", ["가짜행거외주"]),
        _order(pg_session, "가짜같이", ["가짜우리A", "가짜행거외주"]),
        _order(pg_session, "가짜지방상차", [], regional=True, loading=_D0),
        _order(pg_session, "가짜늦은상차", ["가짜우리A"], regional=True, loading=_D2, dates=(_D1, _D2)),
        _order(pg_session, "가짜희망외주", ["가짜행거외주"], dates=(), org_id=org.id, wish=_D1),
    ]
    base = pg_session.query(Order).filter(Order.id.in_(ids))
    # 상자 있음: 우리 · 같이 든 주문 · 늦은 상차(잘못 적힌 상차일 — 우리 시공) = 3, 다음 날은 늦은 상차 하나
    assert construction_counts_ours(base, [_D1, _D2], _SEP) == {_D1: 3, _D2: 1}
    # 상자 빔: 지방 상차(저절로)만 빠진다 — 외주 · 희망 외주가 돌아와 5
    assert construction_counts_ours(base, [_D1, _D2], {}) == {_D1: 5, _D2: 1}
