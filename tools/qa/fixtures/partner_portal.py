"""협력사 화면(/partner) 준비물 — 협력사 한 곳과 그 직원, 단계마다 주문 하나.

로그인 이름표: partner(협력사 직원) · admin(기본 관리자).
주문은 협력사 직원이 실제로 보내는 주소(POST /api/partner/orders)로 만들고, 그다음 단계는 DB 에서 옮긴다.
주문 번호는 `ORDERS` 차례대로 1번부터다. 사진 파일은 저장소에 없어 화면에는 빈 그림으로 뜬다.
실행: python -m tools.qa.fixtures.partner_portal --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import serve

#: 협력사 역할은 소속 회사가 있어야 저장된다. 계정이 먼저 만들어지므로 `seed` 가 회사를 만든 뒤 역할을 바꾼다.
LOGINS = {"partner": {"username": "qa_partner", "role": "STAFF", "team": None, "name": "시험협력사 직원"}}
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0"}

#: (단계, 도면 상태, 시공일, AS 상태) — 협력사 홈의 진행 칸 일곱 개를 모두 채운다.
ORDERS = [
    ("MEASURE", "", "", None),
    ("DRAWING", "", "", None),
    ("DRAWING", "RETURNED", "", None),
    ("CONFIRM", "TRANSFERRED", "", None),
    ("CONFIRM", "CONFIRMED", "", None),
    ("PRODUCTION", "CONFIRMED", "2026-12-30", None),
    ("CONSTRUCTION", "CONFIRMED", "2026-12-24", None),
    ("COMPLETED", "CONFIRMED", "2026-12-10", None),
    ("COMPLETED", "CONFIRMED", "2026-12-11", "RECEIVED"),
]


def _send_order(client: Any, n: int) -> int:
    """협력사 직원이 새 주문을 보낸다. 만들어진 주문 번호를 돌려준다."""
    body = {"customer_name": f"시험손님{n}", "customer_phone": "010-0000-0000", "address": f"서울 어딘가 {n}",
            "measured_on": "2026-12-01", "memo": "현관 좁음",
            "items": [{"product_name": "붙박이장", "width": "2400", "depth": "600", "height": "2300", "quantity": "1"}]}
    resp = client.post("/api/partner/orders", json=body)
    assert resp.status_code == 200, resp.get_data(as_text=True)
    return resp.get_json()["data"]["order_id"]


def _move(db: Any, models: Any, order_id: int, stage: str, drawing: str, day: str, as_status: str | None) -> None:
    """주문을 `stage` 로 옮기고, 도면 상태와 시공일이 있으면 함께 넣는다."""
    order = db.get(models.Order, order_id)
    data = {**order.structured_data, "workflow": {"stage": stage}}
    if drawing:
        data["drawing_status"] = drawing
        data["drawing_current_files"] = [
            {"key": f"orders/{order_id}/drawing/final_{no}.jpg", "filename": f"최종도면{no}.jpg"} for no in (1, 2)]
        data["drawing_transfer_history"] = [{"action": "TRANSFER", "at": "2026-12-02T10:00:00", "files": 2}]
    if day:
        data["schedule"] = {"construction": {"date": day, "time": "오전"}}
        order.erp_construction_date = day
        db.add(models.OrderScheduleDate(order_id=order_id, kind="construction", date=day, source="beta_schedule"))
    order.structured_data = data
    order.status = order.erp_stage_code = stage
    order.as_axis_status = as_status


def seed(ctx: Any) -> None:
    """협력사와 그 직원을 잇고, 단계마다 주문을 하나씩 만든다."""
    import models

    db, partner = ctx.db_session, ctx.users["partner"]
    org = models.PartnerOrg(name="시험협력사")
    db.add(org)
    db.flush()
    partner.role, partner.partner_org_id = "PARTNER", org.id
    db.commit()

    client = ctx.flask_app.test_client()
    with client.session_transaction() as sess:
        sess["user_id"], sess["username"], sess["role"] = partner.id, partner.username, partner.role
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만 — 서버를 돌리기 전에 되돌린다
    for n, (stage, drawing, day, as_status) in enumerate(ORDERS, 1):
        _move(db, models, _send_order(client, n), stage, drawing, day, as_status)
        db.commit()
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
