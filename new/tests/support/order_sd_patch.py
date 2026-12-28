"""주문 structured_data 를 고쳐 저장하는 시험 도우미 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import copy

from sqlalchemy.orm.attributes import flag_modified

from db import db_session
from models import Order


def patch_sd(order_id: int, fn) -> None:
    order = db_session.get(Order, order_id)
    sd = copy.deepcopy(order.structured_data)
    fn(sd)
    order.structured_data = sd
    flag_modified(order, "structured_data")
    db_session.commit()


def confirm_construction(order_id, date):
    """시공 일정을 확정해 저장한다(오전)."""
    order = db_session.get(Order, order_id)
    sd = dict(order.structured_data)
    sd["schedule"] = {"construction": {"date": date, "time": "오전"}}
    order.structured_data = sd
    flag_modified(order, "structured_data")
    order.erp_construction_date = date
    db_session.commit()
