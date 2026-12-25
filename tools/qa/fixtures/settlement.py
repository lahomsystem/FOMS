"""정산 화면 준비물. 옛 코드와 새 코드가 같은 자료에서 같은 답을 내는지 견줄 때 쓴다.

주문 자료와 갈래 설명은 `settlement_orders` 에 있다. 공제 · 현금영수증 · AS 는 실제 저장 API 로 만들고,
그 API 가 거절하는 깨진 자료만 주문에 바로 넣는다.
출력 한 줄: `SEEDED settlement orders=<수> <이름>=<주문 번호> …`.
실행: python -m tools.qa.fixtures.settlement --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from datetime import date
from typing import Any

from tools.qa.fixtures import people, settlement_channel, settlement_orders

LOGINS = people.LOGINS


class Api:
    """관리자로 저장 API 를 부른다. 저장이 안 되면 바로 멈춘다."""

    def __init__(self, ctx: Any) -> None:
        self.client = ctx.flask_app.test_client()
        with self.client.session_transaction() as session:
            session.update(user_id=ctx.user.id, username=ctx.user.username, role=ctx.user.role)

    def post(self, url: str, body: dict[str, Any]) -> dict[str, Any]:
        """`url` 에 저장하고 답을 돌려준다."""
        answer = self.client.post(url, json=body)
        assert answer.status_code == 200, (url, answer.get_data(as_text=True))
        return answer.get_json()

    def deduct(self, order_id: int, department: str, amount: int, charge_to: int | None = None) -> str:
        """공제 한 건을 발행하고 공제 번호를 돌려준다."""
        body: dict[str, Any] = {"department": department, "amount": amount, "reason": "시험 공제"}
        if charge_to is not None:
            body["charge_to_user_id"] = charge_to
        answer = self.post(f"/api/orders/{order_id}/settlement/issue", body)
        return answer.get("deduction_id") or answer["data"]["deduction_id"]

    def void(self, order_id: int, deduction_id: str) -> None:
        """공제 한 건을 취소한다."""
        self.post(f"/api/orders/{order_id}/settlement/deductions/{deduction_id}/void", {"reason": "잘못 넣음"})


def add_deductions(api: Api, orders: dict[str, int], staff: dict[str, int]) -> None:
    """유효한 공제, 취소한 공제, 사람에게 물린 공제를 만든다."""
    api.deduct(orders["one"], "PRODUCTION", 30_000)
    for number, department in enumerate(("DRAWING", "PRODUCTION", "CONSTRUCTION", "CUSTOMER"), start=1):
        api.deduct(orders["many"], department, 10_000 * number)
    api.deduct(orders["many"], "SALES", 50_000, staff["sales"])
    api.deduct(orders["sales"], "SALES", 45_000, staff["sales"])
    api.deduct(orders["freelancer"], "SALES", 25_000, staff["freelancer"])
    api.void(orders["voided"], api.deduct(orders["voided"], "DRAWING", 70_000))
    api.void(orders["mixed"], api.deduct(orders["mixed"], "CONSTRUCTION", 80_000))
    api.deduct(orders["mixed"], "CONSTRUCTION", 15_000)
    api.void(orders["twins"], "DED-SAME")


def add_receipts(api: Api, orders: dict[str, int]) -> None:
    """현금영수증을 발행한 주문을 만든다. 손님이 요청한 주문과 요청하지 않은 주문이 하나씩이다."""
    for name in ("receipt_issued", "receipt_unasked"):
        api.post(f"/api/orders/{orders[name]}/cash-receipt/issue", {"note": "시험 발행"})


def add_as_visits(api: Api, orders: dict[str, int]) -> None:
    """AS 를 한 번 받은 주문과 두 번 받은 주문을 만든다."""
    visit = {"as_content": "문짝이 처졌습니다", "as_worker_names": ["시험기사"]}
    api.post(f"/api/orders/{orders['as_open']}/as/register", visit)
    api.post(f"/api/orders/{orders['as_twice']}/as/register", visit)
    api.post("/api/update_order_field",
             {"order_id": orders["as_twice"], "field": "as_completed_date", "value": "2026-11-25"})
    api.post(f"/api/orders/{orders['as_twice']}/as/register", {**visit, "as_content": "문짝이 또 처졌습니다"})


def add_waiting_naver(db: Any, orders: dict[str, int]) -> None:
    """네이버에서 아직 돈을 받지 못한 주문을 만든다. 정산 예정일이 있는 주문과 없는 주문이 하나씩이다."""
    from models import NaverSettleCase

    shared = {"channel": "NAVER", "search_date": date(2026, 12, 15), "period_type": "SETTLE_CASEBYCASE_SETTLE_SCHEDULE_DATE",
              "match_status": "MATCHED", "raw_snapshot": {}}
    db.add_all([
        NaverSettleCase(product_order_id="WAITING1", foms_order_id=orders["naver_waiting"],
                        settle_expect_date=date(2026, 12, 22), settle_expect_amount=950000, pay_settle_amount=1000000,
                        **shared),
        NaverSettleCase(product_order_id="WAITING2", foms_order_id=orders["naver_undated"], **shared),
    ])
    db.commit()


def add_base_cost_order(db: Any) -> int:
    """정산 기준 비용이 적힌 주문을 만든다. 공제를 넣고 빼면 최종 비용이 다시 셈해진다.

    정산 화면에 나오지 않게 ERP 주문이 아닌 것으로 둔다. 다른 주문 번호가 밀리지 않게 맨 뒤에 넣는다.
    """
    from models import Order

    order = Order(received_date="2026-11-20", customer_name="시험손님비용", phone="010-0000-0000",
                  address="서울 어딘가 1", product="붙박이장", status="COMPLETED", is_erp_order=False,
                  structured_data={"workflow": {"stage": "COMPLETED"}, "settlement": {"base_cost": 500000}})
    db.add(order)
    db.commit()
    return order.id


def seed(ctx: Any) -> None:
    """계정 · 주문 · 공제 · 현금영수증 · AS · 네이버 정산을 차례로 넣는다."""
    people.finish(ctx)
    orders = settlement_orders.add_orders(ctx.db_session, ctx.users["partner"].partner_org_id)
    staff = {name: user.id for name, user in ctx.users.items()}
    guard = ctx.flask_app.config.get("WRITE_GUARD_ENABLED")
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만 끈다
    try:
        api = Api(ctx)
        add_deductions(api, orders, staff)
        add_receipts(api, orders)
        add_as_visits(api, orders)
    finally:
        ctx.flask_app.config["WRITE_GUARD_ENABLED"] = guard
    ctx.db_session.add_all([ctx.user, *ctx.users.values()])  # 저장 API 가 끝나며 떼어 놓은 계정을 다시 붙인다
    settlement_channel.add_channel(ctx)
    add_waiting_naver(ctx.db_session, orders)
    orders["base_cost"] = add_base_cost_order(ctx.db_session)
    named = " ".join(f"{name}={number}" for name, number in orders.items())
    print(f"SEEDED settlement orders={len(settlement_orders.CASES)} {named}", flush=True)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
