"""주문 화면 "본 시공자 · AS 기사 · 이력 한 줄" 준비물 — AS 를 두 번 받은 주문 하나와 AS 를 안 받은 주문 하나.

접수 · 완료는 실제 API(POST /api/orders/<id>/as/register · /api/update_order_field)를 거쳐 만든다(주입한 가짜 줄 금지).
출력 한 줄: `SEEDED as_owners as_order=<번호> plain_order=<번호>`.
실행: python -m tools.qa.fixtures.as_owners --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import serve

#: 폰 주문 화면(같은 쪽에 PC · 폰 두 꼴을 함께 싣는다)을 켜는 환경 변수.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0"}


def _order(db: Any, models: Any, name: str) -> int:
    sd = {"workflow": {"stage": "COMPLETED"}, "shipment": {"construction_workers": ["고동일"]},
          "parties": {"customer": {"name": name}}}
    order = models.Order(received_date="2026-11-01", customer_name=name, phone="010-0000-0000", address="서울 어딘가 1",
                         product="붙박이장", status="COMPLETED", manager_name="영업", is_erp_order=True,
                         erp_stage_code="COMPLETED", structured_data=sd)
    db.add(order)
    db.commit()
    return order.id


def seed(ctx: Any) -> None:
    """고동일 시공 → AS 이기복 → AS 김대수 주문과, AS 를 안 받은 주문을 만든다."""
    import models

    db = ctx.db_session
    as_id, plain_id = _order(db, models, "시험손님A"), _order(db, models, "시험손님B")
    client = ctx.flask_app.test_client()
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만 — 서버를 돌리기 전에 되돌린다
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = ctx.user.id, ctx.user.username, ctx.user.role

    def post(url: str, body: dict) -> None:
        resp = client.post(url, json=body)
        assert resp.status_code == 200, (url, resp.get_data(as_text=True))

    post(f"/api/orders/{as_id}/as/register", {"as_content": "첫 접수", "as_worker_names": ["이기복"]})
    post("/api/update_order_field", {"order_id": as_id, "field": "as_completed_date", "value": "2026-11-05"})
    post(f"/api/orders/{as_id}/as/register", {"as_content": "둘째 접수", "as_worker_names": ["김대수"]})
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print(f"SEEDED as_owners as_order={as_id} plain_order={plain_id}", flush=True)


if __name__ == "__main__":
    serve(seed)
