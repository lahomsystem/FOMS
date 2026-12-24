"""PostgreSQL — 영업 폰 주문 목록 '불량' 표의 쿼리(설계서 2026-12-01 불량 모아 보기 §13-3-2 · §13-3-8).

``defect_board_read.mark_open_defects`` 가 실제로 내는 문장(그린 주문 번호 IN · 처리 전 · 14일 안)을 붙잡아 그대로 ``EXPLAIN`` 한다.
불량 줄 2,000개(주문 1,000건 × 2) · 주문 번호 50개에서 ``ix_production_defects_order_id`` 색인을 쓰고 표 전체 훑기가 없어야 한다.
판정 값도 같이 본다(처리한 줄 · 14일 지난 줄은 빠짐). ``FOMS_TEST_DATABASE_URL`` 미설정이면 레인을 건너뛴다(conftest).
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import datetime

from sqlalchemy import event, insert, text

from foms.services.datetime_kst import get_today_kst
from foms.services.production import defect_board, defect_board_read
from models import Order, ProductionDefect

INDEX = "ix_production_defects_order_id"


def test_mark_query_uses_order_id_index_without_seq_scan(pg_session, monkeypatch):
    monkeypatch.setenv(defect_board.SWITCH_ENV, "on")
    monkeypatch.setenv(defect_board.TAG_ENV, "on")
    today = get_today_kst()
    recent = defect_board_read.window_start_utc(today) + datetime.timedelta(hours=2)
    old = defect_board_read.window_start_utc(today) - datetime.timedelta(days=2)
    order_ids = list(pg_session.execute(insert(Order).returning(Order.id), [
        {"received_date": "2026-12-01", "customer_name": f"가짜{i}", "phone": "010-0000-0000", "address": "가짜시",
         "product": "가짜장", "status": "PRODUCTION", "is_erp_order": True, "erp_stage_code": "PRODUCTION",
         "structured_data": {"workflow": {"stage": "PRODUCTION"}}} for i in range(1000)]).scalars())
    rows = []
    for i, oid in enumerate(order_ids):
        # 주문마다 두 줄. 첫 줄: 4번째마다 처리함, 나머지 처리 전. 둘째 줄: 8번째마다 처리 전인데 14일 지남, 나머지 처리함.
        # → 표가 붙는 주문 = 4번째가 아닌 주문(8번째 주문은 14일 지난 처리 전 줄만 남아 빠진다).
        rows.append({"order_id": oid, "reason": "파손", "reported_at": recent, "reported_by_name": "가짜엣지",
                     "resolved_at": recent if i % 4 == 0 else None})
        rows.append({"order_id": oid, "reason": "기타", "reported_at": old if i % 8 == 0 else recent - datetime.timedelta(hours=1),
                     "reported_by_name": "가짜엣지", "resolved_at": None if i % 8 == 0 else recent})
    pg_session.execute(insert(ProductionDefect), rows)
    pg_session.execute(text("ANALYZE production_defects"))
    assert pg_session.execute(text("SELECT count(*) FROM production_defects")).scalar() == 2000

    picked = order_ids[100:150]
    caught: list[tuple[str, object]] = []

    def _catch(_conn, _cur, statement, parameters, *_a):
        if "production_defects" in statement:
            caught.append((statement, parameters))

    bind = pg_session.get_bind()
    event.listen(bind, "before_cursor_execute", _catch)
    try:
        lines = [{"id": oid} for oid in picked]
        defect_board_read.mark_open_defects(pg_session, lines, today)
    finally:
        event.remove(bind, "before_cursor_execute", _catch)
    assert len(caught) == 1, caught  # 줄 50개에 쿼리 하나
    want = {oid for i, oid in enumerate(order_ids) if oid in set(picked) and i % 4 != 0}
    assert {line["id"] for line in lines if line.get("has_open_defect")} == want and want

    statement, parameters = caught[0]
    plan = "\n".join(r[0] for r in pg_session.connection().exec_driver_sql("EXPLAIN " + statement, parameters))
    assert INDEX in plan, plan
    assert "Seq Scan on production_defects" not in plan, plan
