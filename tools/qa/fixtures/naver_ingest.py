"""네이버 주문 화면 준비물 — 새 주문 · 고쳐야 할 것 · 취소와 반품 · 끝난 것, 그리고 이어지는 ERP 주문.

네이버가 주는 모양의 상품주문을 운영의 수집 함수로 넣은 뒤, 직원이 처리한 자취(확인 · 발주확인 · 발송 · 실패)만 덧붙인다.
메뉴 배지와 목록이 갈리는 자리를 보려고 한 집에 상품이 여럿인 것, 주소만 다른 것, 형제만 취소된 것도 둔다.
이름 · 전화 · 주소는 모두 지어낸 것이다.
실행: python -m tools.qa.fixtures.naver_ingest --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
from typing import Any, Iterator

from tools.qa.fixtures import people, serve

#: 뒤의 둘은 "주문 만들기" 가 쓰는 수집 계정이다.
LOGINS = {
    **people.LOGINS,
    "collector": {"username": "naver_ingest_bot", "role": "MANAGER", "team": "CS", "name": "시험수집"},
    "unassigned": {"username": "naver_unassigned", "role": "STAFF", "team": "SALES", "name": "시험미배정"},
}
#: 네이버 작업대를 모두에게 켜는 환경 변수.
ENV = {"FOMS_NAVER_WORKBENCH_ENABLED": "1", "FOMS_NAVER_WORKBENCH_COHORT": "all", "FLASK_USE_RELOADER": "0"}
#: 이력 표가 두 쪽으로 넘어가게 하는 끝난 집의 수.
DONE_HOUSES = 60

_ADDON = {"productClass": "추가구성상품", "productName": "시험 서랍", "totalPaymentAmount": 80000}
_CONFIRMED = {"placeOrderStatus": "OK"}


def _claim(kind: str, status: str) -> dict:
    """취소 · 반품 · 교환이 걸린 상품주문의 칸."""
    return {"claimType": kind, "claimStatus": status}


#: 집 이름 → 상품주문들. 줄마다 `product`(네이버 칸), `link`(직원이 처리한 자취), `address` 를 덧붙일 수 있다.
HOUSES: dict[str, list[dict]] = {
    # 새 주문
    "가": [{}],
    "나": [{}, {"product": _ADDON}],
    "다": [{"address": "201호"}, {"address": "202호"}],
    "라": [{"product": _CONFIRMED}],
    "마": [{}, {"link": {"reviewed": True}}],
    # 고쳐야 할 것
    "바": [{"link": {"done": {"last_error": "시험 실패 까닭", "last_error_action": "confirm"}}}],
    "사": [{"product": _CONFIRMED,
            "link": {"done": {"last_error": "시험 발송 실패", "last_error_action": "dispatch"}}}],
    "아": [{"product": {"shippingAddress": {}}}],
    "자": [{"link": {"reviewed": True}}],
    # 취소와 반품
    "차": [{"product": _claim("CANCEL", "CANCEL_REQUEST")}],
    "카": [{}, {"product": {**_CONFIRMED, **_claim("RETURN", "RETURN_REQUEST")}, "link": {"reviewed": True}}],
    "타": [{"link": {"done": {"canceled_at": "2026-12-20T01:00:00"}}}],
    "파": [{"product": {**_CONFIRMED, **_claim("CANCEL", "CANCEL_DONE"), "productOrderStatus": "CANCELED"},
            "link": {"reviewed": True}}],
    "하": [{"product": {**_CONFIRMED, **_claim("EXCHANGE", "EXCHANGE_REQUEST")}}],
    # 끝난 것
    "거": [{"product": _CONFIRMED, "link": {"reviewed": True, "done": {"dispatched_at": "2026-12-21T01:00:00"}}}],
    "너": [{"product": {**_CONFIRMED, "productOrderStatus": "PURCHASE_DECIDED"}, "link": {"reviewed": True}}],
}
#: 우리 주문으로 만든 집 → 그 주문의 실측일(오늘에서 며칠 뒤).
PROMOTED = {"더": 0, "러": 0, "머": 3}
#: 이미 있던 주문에 붙인 집 → 관계.
ATTACHED = {"버": "ADDON", "서": "REPAY"}


def _detail(number: str, order_no: str, name: str, spec: dict, today: datetime.date) -> dict:
    """네이버 상품주문 상세 한 건."""
    phone = f"010-0000-{int(order_no[-4:]):04d}"
    product = {
        "productOrderId": number, "productOrderStatus": "PAYED", "placeOrderStatus": "NOT_YET",
        "productName": "시험 붙박이장", "productOption": "색상: 화이트 / 폭: 2400", "quantity": 1,
        "totalPaymentAmount": 1250000, "sellerProductCode": "TEST-2400",
        "shippingDueDate": (today + datetime.timedelta(days=int(number[-2:]) % 9 - 2)).isoformat(),
        "shippingAddress": {"name": name, "tel1": phone, "zipCode": "00000",
                            "baseAddress": f"서울 어딘가 {int(order_no[-4:])}",
                            "detailedAddress": spec.get("address", "101호")},
        **spec.get("product", {}),
    }
    return {"order": {"orderId": order_no, "ordererName": name, "ordererTel": phone,
                      "orderDate": f"{today - datetime.timedelta(days=3)}T10:00:00.000+09:00"},
            "productOrder": product}


def _collect(db: Any, index: int, name: str, specs: list[dict], now: datetime.datetime) -> list[Any]:
    """집 하나를 수집 함수로 넣고, 직원이 처리한 자취를 덧붙여 돌려준다."""
    from foms.services.integrations.naver_commerce.ingest import ingest_detail
    from models import ExternalOrderLink

    order_no, links = f"20261220{index:06d}", []
    for line, spec in enumerate(specs):
        number = f"{order_no}{line:02d}"
        ingest_detail(db, _detail(number, order_no, name, spec, now.date()), today=now.date().isoformat())
        link = db.query(ExternalOrderLink).filter_by(external_id=number).one()
        mark = spec.get("link", {})
        link.created_at = now - datetime.timedelta(minutes=index * 10 + line)
        if mark.get("reviewed"):
            link.reviewed_at = now
        if mark.get("done"):
            link.triage_state = {"fulfillment": mark["done"]}
        links.append(link)
    db.commit()
    return links


def _houses() -> Iterator[tuple[str, list[dict]]]:
    """넣을 집을 차례로 낸다. 끝난 집은 이력 표를 채우려고 여럿이다."""
    yield from HOUSES.items()
    done = {"product": {**_CONFIRMED, "productOrderStatus": "DELIVERED"}, "link": {"reviewed": True}}
    for index in range(DONE_HOUSES):
        yield f"끝{index}", [done]


def _promote(ctx: Any, link: Any, today: datetime.date, days: int) -> int:
    """수집분으로 우리 주문을 만들고 실측일을 넣는다."""
    import models
    from foms.services.integrations.naver_commerce.promotion import promote_link_to_order

    db = ctx.db_session
    order_id, _created = promote_link_to_order(db, link_id=link.id, actor_user_id=ctx.user.id,
                                               owner_user_id=ctx.users["sales"].id)
    db.query(models.OrderScheduleDate).filter_by(order_id=order_id, kind="measurement").delete()
    db.add(models.OrderScheduleDate(order_id=order_id, kind="measurement", source="beta_schedule",
                                    date=(today + datetime.timedelta(days=days)).isoformat()))
    db.commit()
    return order_id


def _attach(ctx: Any, link: Any, name: str, relation: str) -> int:
    """이미 있던 주문에 수집분을 붙인다."""
    import models
    from foms.services.integrations.naver_commerce.promotion import attach_link_to_order

    db = ctx.db_session
    order = models.Order(received_date="2026-12-01", customer_name=name, phone="010-0000-0000",
                         address="서울 어딘가 1", product="붙박이장", status="RECEIVED", is_erp_order=True,
                         manager_name=ctx.users["sales"].name, structured_data={"workflow": {"stage": "RECEIVED"}})
    db.add(order)
    db.commit()
    attach_link_to_order(db, link_id=link.id, order_id=order.id, relation=relation, actor_user_id=ctx.user.id)
    db.commit()
    return order.id


def _candidate(db: Any) -> int:
    """'가' 집과 이름 · 주소가 같은 주문. 상세 화면의 기존 주문 후보로 나온다."""
    import models

    order = models.Order(received_date="2026-12-02", customer_name="시험손님가", phone="010-0000-0001",
                         address="서울 어딘가 1 101호", product="붙박이장", status="RECEIVED")
    db.add(order)
    db.commit()
    return order.id


def seed(ctx: Any) -> None:
    """집을 모두 넣고 집마다 첫 수집 번호와 주문 번호를 한 줄로 적는다."""
    from foms.services.datetime_kst import get_today_kst
    from foms.services.integrations.naver_commerce import watermark

    people.finish(ctx)
    db, today = ctx.db_session, get_today_kst()
    now = datetime.datetime.combine(today, datetime.time(1, 0))
    first, orders = {}, {"후보": _candidate(db)}
    for index, (key, specs) in enumerate(_houses(), start=1):
        first[key] = _collect(db, index, f"시험손님{key}", specs, now)[0]
    for index, key in enumerate([*PROMOTED, *ATTACHED], start=len(first) + 1):
        spec = {} if key == "러" else {"product": _CONFIRMED}
        first[key] = _collect(db, index, f"시험손님{key}", [spec], now)[0]
    for key, days in PROMOTED.items():
        orders[key] = _promote(ctx, first[key], today, days)
    for key, relation in ATTACHED.items():
        orders[key] = _attach(ctx, first[key], f"시험손님{key}", relation)
    watermark.advance(db, success_to=now, summary={"collected": len(first)}, now=now)
    db.commit()
    print("SEEDED naver_ingest", " ".join(f"{k}={v.id}" for k, v in first.items() if not k.startswith("끝")),
          "/", " ".join(f"{k}={v}" for k, v in orders.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
