"""사무실 AS 접수 앞 "시공 완료로 처리할까요?" 확인 창 준비물 — 시공 단계 주문 넷.

past1 · past2 · past3 은 시공일이 지난 주문, future 는 시공일이 남은 주문이다.
출력 한 줄: `SEEDED as_finish past1=<번호> past2=<번호> past3=<번호> future=<번호>`.
실행: python -m tools.qa.fixtures.as_finish --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import serve

#: 폰 주문 화면을 켜는 환경 변수.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0"}


def seed(ctx: Any) -> None:
    """시공 단계 주문을 시공일만 다르게 만든다."""
    import models
    from foms.services.datetime_kst import get_today_kst

    today = get_today_kst()
    ids = {}
    for name, days in (("past1", -3), ("past2", -3), ("past3", -3), ("future", 3)):
        date = (today + datetime.timedelta(days=days)).isoformat()
        sd = {"workflow": {"stage": "CONSTRUCTION"}, "shipment": {"construction_workers": ["고동일"]},
              "schedule": {"construction": {"date": date}}, "parties": {"customer": {"name": f"시험손님 {name}"}}}
        order = models.Order(received_date="2026-11-01", customer_name=f"시험손님 {name}", phone="010-0000-0000",
                             address="서울 어딘가 1", product="붙박이장", status="CONSTRUCTION", manager_name="영업",
                             is_erp_order=True, erp_stage_code="CONSTRUCTION", structured_data=sd)
        ctx.db_session.add(order)
        ctx.db_session.commit()
        ids[name] = order.id
    print("SEEDED as_finish " + " ".join(f"{k}={v}" for k, v in ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed)
