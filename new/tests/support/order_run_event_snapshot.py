"""주문 · 생산 회차 · 이벤트 상태 찍기 — 두 시험 파일의 같은 복사본을 모았다."""

from __future__ import annotations

import copy

from db import db_session
from models import Order, OrderEvent, ProductionRun


def order_snapshot(oid: int) -> dict:
    db_session.expire_all()
    row = db_session.get(Order, oid)
    runs = db_session.query(ProductionRun).filter(ProductionRun.order_id == oid).order_by(ProductionRun.id).all()
    events = db_session.query(OrderEvent).filter(OrderEvent.order_id == oid).order_by(OrderEvent.id).all()
    return {"stage": (row.erp_stage_code, row.status), "version": row.mutation_version, "sd": copy.deepcopy(row.structured_data),
            "runs": [(r.id, r.status, r.is_current) for r in runs], "events": [(e.id, e.event_type) for e in events]}
