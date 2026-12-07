"""단계와 머문 날수를 받아 합성 ERP 주문 한 건을 만드는 도우미 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import datetime

from db import db_session
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_sync_columns import sync_erp_flat_columns
from models import Order


def make_stage_order(stage: str, stage_days: float) -> Order:
    sd = {"workflow": {"stage": stage,
                       "stage_updated_at": (now_utc_naive() - datetime.timedelta(days=stage_days)).isoformat()}}
    order = Order(received_date="2030-01-01", customer_name="합성손님", phone="010-0000-0000", address="합성 주소",
                  product="합성 품목", status=stage, is_erp_order=True, structured_data=sd)
    sync_erp_flat_columns(order, sd)
    db_session.add(order)
    db_session.commit()
    return order
