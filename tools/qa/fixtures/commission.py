"""영업 수수료 준비물. 옛 코드와 새 코드가 같은 자료에서 같은 답을 내는지 견줄 때 쓴다.

보는 때는 2026년 12월 16일이다. 첫 프리랜서는 9월 지급이 끝났고 10월은 마감만 했으며 11월을 마감할 차례다.
10월을 마감한 뒤 주문 몇 건을 고쳐 두어서 11월에 조정 줄이 생긴다. 둘째 프리랜서는 마감한 달이 없다.
원가 · 차감 · 마감 · 지급은 실제 저장 API 로 만든다. 심는 동안에는 차감 알림을 대기열에 넣지 않는다.
출력 한 줄: `SEEDED commission orders=<수> <이름>=<주문 번호> …`.
실행: python -m tools.qa.fixtures.commission --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import copy
from collections.abc import Callable, Iterator
from contextlib import ExitStack, contextmanager
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any
from unittest.mock import patch

from tools.qa.fixtures import people, there
from tools.qa.fixtures.settlement import Api

LOGINS = {**people.LOGINS,
          "freelancer_two": {"username": "qa_freelancer_two", "role": "STAFF", "team": "SALES", "name": "시험하루"}}
FIRST, SECOND, STAFF = "시험프리", "시험하루", "시험영업"
LAHOM, HAUD, OTHER = "시험 라홈 대리점", "시험 하우드 대리점", "시험 인테리어"
NOTIFIERS = ("foms.services.sales_commission.deduction_notify", "foms.areas.commission.service.deduction_notify")


@dataclass(frozen=True)
class Case:
    """주문 한 건. `cost` 는 회계가 넣는 시공비이고, 비우면 원가를 기다리는 줄이 된다."""

    name: str
    built: str | None
    orderer: str = LAHOM
    manager: str = FIRST
    measured: str | None = None
    price: int = 1_000_000
    cost: int | None = 300_000
    rate_bp: int | None = None
    stage: str = "COMPLETED"
    naver: bool = False
    partner: bool = False
    columns: dict[str, Any] = field(default_factory=dict)
    sd: dict[str, Any] = field(default_factory=dict)


#: 품목 여럿 · 취소 품목 · 할인 · 자유 입력 · 도면이 모두 든 주문. 세부내역을 펼치는 장면이 쓴다.
FULL = {
    "items": [
        {"product_name": "여닫이 붙박이장", "price": 1_200_000, "color": "흰색", "quantity": 2,
         "spec_rows": [{"spec_width": "3000", "spec_depth": "600", "spec_height": "2300"}, {"w": "900", "h": "2300"}]},
        {"product_name": "신발장", "price": "350,000", "spec": "1200x350x2100", "color": "회색"},
        {"product_name": "화장대", "price": 400_000, "cancel": {"reason": "손님 요청"}},
        {"price": 50_000}],
    "payment": {"free_input": "사다리차 80,000\n문 손잡이 바꿈", "discount": 100_000},
    "drawing_current_files": [
        {"key": "qa/drawing-1.png", "filename": "도면 1.png", "view_url": "/static/images/areon-logo.png",
         "download_url": "/static/images/areon-logo.png"},
        {"key": "qa/drawing-2.png", "filename": "도면 2.png", "view_url": "/static/images/benissimo-logo.png"},
        {"key": "qa/drawing-3.pdf", "filename": "도면 3.pdf", "view_url": "/static/images/company-stamp.png"}],
}

#: 차례가 곧 주문 번호다. 새 주문은 맨 뒤에 더한다(주소 목록에 번호가 적혀 있다).
CASES = (
    Case("sep_personal", "2026-09-10", orderer=FIRST, measured="2026-08-28"),
    Case("sep_lahom", "2026-09-22", measured="2026-09-05", price=2_000_000, cost=800_000),
    Case("oct_personal", "2026-10-06", orderer=FIRST, measured="2026-09-25", price=1_500_000, cost=500_000),
    Case("oct_price_up", "2026-10-08", measured="2026-09-28"),
    Case("oct_price_down", "2026-10-09", orderer=HAUD, measured="2026-09-29", price=1_800_000, cost=600_000),
    Case("oct_cost_changed", "2026-10-12", measured="2026-10-01"),
    Case("oct_deducted_later", "2026-10-13", measured="2026-10-02"),
    Case("oct_gone", "2026-10-14", measured="2026-10-02"),
    Case("oct_stage_back", "2026-10-15", measured="2026-10-03"),
    Case("oct_cost_cleared", "2026-10-16", measured="2026-10-04"),
    Case("oct_price_cleared", "2026-10-19", measured="2026-10-05"),
    Case("oct_rate_later", "2026-10-20", orderer=OTHER, measured="2026-10-06", rate_bp=400),
    Case("oct_left_over", "2026-10-21", measured="2026-10-07", cost=None),
    Case("nov_measured_oct", "2026-11-04", measured="2026-10-20"),
    Case("nov_self_edited", "2026-11-06", measured="2026-11-02"),
    Case("nov_haud", "2026-11-09", orderer=HAUD, measured="2026-11-03", price=2_400_000, cost=900_000),
    Case("nov_personal", "2026-11-10", orderer=FIRST, manager=STAFF, measured="2026-11-03", price=1_234_567, cost=345_678),
    Case("nov_naver", "2026-11-11", orderer=OTHER, measured="2026-11-04", naver=True),
    Case("nov_rate_given", "2026-11-12", orderer=OTHER, measured="2026-11-04", rate_bp=350),
    Case("nov_wait_rate", "2026-11-13", orderer=OTHER, measured="2026-11-05"),
    Case("nov_wait_cost", "2026-11-16", measured="2026-11-06", cost=None),
    Case("nov_deducted", "2026-11-17", measured="2026-11-07"),
    Case("nov_deduct_voided", "2026-11-18", measured="2026-11-08"),
    Case("nov_full", "2026-11-19", measured="2026-11-09", sd=FULL),
    Case("nov_loss", "2026-11-20", measured="2026-11-10", price=200_000, cost=500_000),
    Case("nov_cs", "2026-11-23", measured="2026-11-11", stage="CS"),
    Case("nov_two_days", "2026-11-30,2026-12-01", measured="2026-11-12"),
    Case("nov_not_done", "2026-11-25", measured="2026-11-13", stage="CONSTRUCTION", cost=None),
    Case("nov_unmeasured", "2026-11-26"),
    Case("nov_no_price", "2026-11-27", measured="2026-11-16", sd={"items": []}),
    Case("before_start", "2026-11-27", measured="2025-12-20"),
    Case("near_manager", "2026-11-05", manager="시험프리 실장", measured="2026-11-02"),
    Case("near_orderer", "2026-11-05", orderer="시험프리네", manager=STAFF, measured="2026-11-02"),
    Case("partner", "2026-11-05", measured="2026-11-02", partner=True, cost=None),
    Case("deleted", "2026-11-05", measured="2026-11-02", cost=None,
         columns={"status": "DELETED", "deleted_at": "2026-11-06 10:00:00"}),
    Case("draft", "2026-11-05", measured="2026-11-02", cost=None, sd={"meta": {"draft": True}}),
    Case("staff_only", "2026-11-05", manager=STAFF, measured="2026-11-02", cost=None),
    Case("second_personal", "2026-11-05", orderer=SECOND, manager=SECOND, measured="2026-11-02", price=3_000_000, cost=1_000_000),
    Case("second_lahom", "2026-11-12", manager=SECOND, measured="2026-10-30"),
    Case("second_december", "2026-12-03", orderer=HAUD, manager=SECOND, measured="2026-11-20"),
    Case("shared", "2026-11-13", orderer=SECOND, manager=FIRST, measured="2026-11-05"),
    Case("dec_lahom", "2026-12-04", measured="2026-11-24"),
    Case("dec_wait_cost", "2026-12-10", orderer=FIRST, measured="2026-12-01", cost=None),
    Case("dec_coming", "2026-12-23", measured="2026-12-08", stage="PRODUCTION", cost=None),
    Case("no_build_day", None, measured="2026-12-09", stage="MEASURE", cost=None),
)


class Books(Api):
    """관리자로 수수료 API 를 부른다. 저장이 안 되면 바로 멈춘다."""

    PATH = "/api/sales-commission"

    def _send(self, method: str, path: str, body: dict[str, Any]) -> dict[str, Any]:
        answer = self.client.open(self.PATH + path, method=method, json=body)
        assert answer.status_code in (200, 201), (path, answer.get_data(as_text=True))
        return answer.get_json()

    def cost(self, order_id: int, version: int, **values: Any) -> None:
        """시공비 · 회계 지정 요율 · 메모를 적는다."""
        self._send("PUT", f"/inputs/{order_id}", {"version": version, **values})

    def close(self, user_id: int, month: str) -> int:
        """한 달을 마감하고 마감 번호를 돌려준다."""
        self._send("POST", "/closings", {"user_id": user_id, "month": month})
        from models import SalesCommissionClosing

        return SalesCommissionClosing.query.filter_by(user_id=user_id, month=month).one().id

    def pay(self, closing_id: int) -> None:
        """마감한 달을 지급 완료로 바꾼다."""
        self._send("POST", f"/closings/{closing_id}/paid", {})


@contextmanager
def _quiet(app: Any) -> Iterator[None]:
    """심는 동안만 쓰기 가드를 끄고 차감 알림을 대기열에 넣지 않는다."""
    guard = app.config.get("WRITE_GUARD_ENABLED")
    app.config["WRITE_GUARD_ENABLED"] = False
    try:
        with ExitStack() as quiet:
            for name in filter(there, NOTIFIERS):
                quiet.enter_context(patch(f"{name}.enqueue_push_for_notification"))
            yield
    finally:
        app.config["WRITE_GUARD_ENABLED"] = guard


def add_freelancers(ctx: Any) -> None:
    """둘째 프리랜서를 정하고, 첫 프리랜서의 요율을 11월부터 바꾼다. 주문보다 먼저 해야 주문이 사람에게 이어진다."""
    from foms.services.sales_commission.settings import add_rate, save_freelancer

    db, boss = ctx.db_session, ctx.user.id
    first_rate = {"effective_month": "2026-10", "lahom_bp": 250, "haud_bp": 150, "personal_bp": 450}
    version, *_ = save_freelancer(db, ctx.users["freelancer_two"].id,
                                  {"match_name": SECOND, "start_month": "2026-10", "tax_type": "VAT_10", "active": True,
                                   "rate": first_rate}, base_version=1, actor_user_id=boss)
    add_rate(db, ctx.users["freelancer"].id,
             {"effective_month": "2026-11", "lahom_bp": 350, "haud_bp": 275, "personal_bp": 600},
             base_version=version, actor_user_id=boss)
    db.commit()


def add_orders(db: Any, partner_org_id: int) -> dict[str, int]:
    """`CASES` 를 모두 저장하고 이름마다 주문 번호를 돌려준다."""
    import models
    from foms.services.erp_sync_columns import sync_erp_flat_columns

    named: dict[str, int] = {}
    for number, case in enumerate(CASES, start=1):
        customer, days = f"시험손님{number:03d}", {}
        if case.built:
            days["construction"] = {"date": case.built}
        if case.measured:
            days["measurement"] = {"date": case.measured}
        data = {"workflow": {"stage": case.stage}, "schedule": days, "payment": {},
                "parties": {"customer": {"name": customer}, "manager": {"name": case.manager}, "orderer": {"name": case.orderer}},
                "items": [{"product_name": "여닫이 붙박이장", "price": case.price}], **copy.deepcopy(case.sd)}
        columns = {"received_date": "2026-11-20", "status": case.stage, "partner_org_id": partner_org_id if case.partner else None,
                   **case.columns}
        order = models.Order(customer_name=customer, phone="010-0000-0000", address="서울 어딘가 1", product="붙박이장",
                             manager_name=case.manager, is_erp_order=True, structured_data=data, **columns)
        sync_erp_flat_columns(order, data)  # 날짜 · 단계로 고르는 칸을 채운다
        db.add(order)
        db.flush()
        if case.naver:
            db.add(models.ExternalOrderLink(channel="NAVER", external_id=f"QA-{number:03d}", external_order_no=f"QA-{number:03d}",
                                            order_id=order.id, raw_snapshot={}))
        named[case.name] = order.id
    db.commit()
    return named


def add_self_edits(db: Any, orders: dict[str, int], freelancer_id: int) -> None:
    """프리랜서 본인이 고친 칸과 회계가 고친 칸을 남긴다. 본인이 고친 칸에만 표시가 붙는다."""
    import models

    for number, (order, path, actor) in enumerate((
            ("nov_self_edited", "totals.shipping_price", freelancer_id), ("nov_self_edited", "parties.orderer.name", freelancer_id),
            ("nov_haud", "schedule.construction.date", freelancer_id), ("nov_naver", "totals.shipping_price", 2),
            ("nov_naver", "parties.customer.name", freelancer_id))):
        db.add(models.OrderFieldChange(change_set_id=f"qa-change-{number}", order_id=orders[order], path=path, path_template=path,
                                       op="replace", before_value="전", after_value="뒤", actor_user_id=actor,
                                       created_at=datetime(2026, 11, 20 + number, 1, 0)))
    db.commit()


def _edit(db: Any, order_id: int, change: Callable[[Any, dict[str, Any]], None]) -> None:
    """주문 한 건을 고쳐 저장한다. `change` 는 주문과 그 `structured_data` 사본을 받는다."""
    from sqlalchemy.orm.attributes import flag_modified

    import models
    from foms.services.erp_sync_columns import sync_erp_flat_columns

    order = db.get(models.Order, order_id)
    data = copy.deepcopy(order.structured_data)
    change(order, data)
    order.structured_data = data
    sync_erp_flat_columns(order, data)
    flag_modified(order, "structured_data")
    db.commit()


def _price(value: int) -> Callable[[Any, dict[str, Any]], None]:
    return lambda _order, data: data["items"][0].update(price=value)


def _stage_back(order: Any, data: dict[str, Any]) -> None:
    order.status = data["workflow"]["stage"] = "CONSTRUCTION"


def _no_items(_order: Any, data: dict[str, Any]) -> None:
    data["items"] = []


def _delete(order: Any, _data: dict[str, Any]) -> None:
    order.status, order.deleted_at = "DELETED", "2026-11-02 09:00:00"


def change_after_closing(books: Books, db: Any, orders: dict[str, int], freelancer_id: int) -> None:
    """10월을 마감한 뒤 주문을 고친다. 금액이 바뀐 줄은 조정 줄이 되고, 다시 셈할 수 없는 줄은 까닭과 함께 빠진다."""
    books.cost(orders["oct_cost_changed"], 1, install_cost=450_000)
    books.cost(orders["oct_rate_later"], 1, rate_override_bp=500)
    books.cost(orders["oct_cost_cleared"], 1, install_cost=None)
    books.cost(orders["oct_left_over"], 0, install_cost=250_000)
    books.deduct(orders["oct_deducted_later"], "SALES", 60_000, freelancer_id)
    _edit(db, orders["oct_price_up"], _price(1_400_000))
    _edit(db, orders["oct_price_down"], _price(1_300_000))
    _edit(db, orders["oct_price_cleared"], _no_items)
    _edit(db, orders["oct_stage_back"], _stage_back)
    _edit(db, orders["oct_gone"], _delete)


def add_books(ctx: Any, orders: dict[str, int], staff: dict[str, int]) -> None:
    """시공비 · 차감을 넣고 9월은 지급까지, 10월은 마감까지 한 다음 지난 주문을 고친다."""
    books, first = Books(ctx), staff["freelancer"]
    for case in CASES:
        if case.cost is not None or case.rate_bp is not None:
            books.cost(orders[case.name], 0, install_cost=case.cost, rate_override_bp=case.rate_bp)
    books.cost(orders["nov_wait_cost"], 0, note="시공비 계산서를 기다립니다")
    books.deduct(orders["nov_deducted"], "SALES", 100_000, first)
    books.deduct(orders["nov_deducted"], "SALES", 20_000, first)
    books.deduct(orders["nov_deducted"], "SALES", 30_000, staff["sales"])
    books.deduct(orders["nov_deducted"], "PRODUCTION", 40_000)
    books.void(orders["nov_deduct_voided"], books.deduct(orders["nov_deduct_voided"], "SALES", 70_000, first))
    books.deduct(orders["second_lahom"], "SALES", 50_000, staff["freelancer_two"])
    books.pay(books.close(first, "2026-09"))
    books.close(first, "2026-10")
    change_after_closing(books, ctx.db_session, orders, first)


def seed(ctx: Any) -> None:
    """계정 · 프리랜서 설정 · 주문 · 수수료 장부를 차례로 넣는다."""
    people.finish(ctx)
    add_freelancers(ctx)
    staff = {name: user.id for name, user in ctx.users.items()}
    orders = add_orders(ctx.db_session, ctx.users["partner"].partner_org_id)
    add_self_edits(ctx.db_session, orders, staff["freelancer"])
    with _quiet(ctx.flask_app):
        add_books(ctx, orders, staff)
    ctx.db_session.add_all([ctx.user, *ctx.users.values()])  # 저장 API 가 끝나며 떼어 놓은 계정을 다시 붙인다
    print(f"SEEDED commission orders={len(CASES)} " + " ".join(f"{name}={number}" for name, number in orders.items()), flush=True)


if __name__ == "__main__":
    from tools.qa.fixtures import serve

    serve(seed, logins=LOGINS)
