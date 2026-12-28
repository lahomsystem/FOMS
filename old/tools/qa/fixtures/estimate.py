"""견적 계산기 · 제품 설정 · 주문 견적서 미리 보기를 견줄 자료. 이름과 번호는 모두 지어낸 것이다.

로그인 이름표: admin(기본 관리자) · sales(영업) · other(다른 영업) · freelancer(켜 둔 프리랜서) · partner(협력사) ·
    guest(목록 첫머리에서 관리자가 `POST /admin/partners/users/6/toggle` 로 끈다. 그다음부터 로그인하지 않은 사람이 된다)

주문: 1 견적 1에 이어진 것 · 2 예약금 · 할인 · 자유 입력 · 3 2공장 · 4 쓰다 만 것 · 5 지운 것 · 6 품목 여러 줄(프리랜서의 주문)
    홍길동은 주문이 둘이라 고르는 창이 뜨고, 김철수는 하나라 바로 이어지고, 이영희는 주문이 없다.
견적: 1 한 개 · 2 여섯 개 · 3 쿠폰 · 4 쿠폰 0원 · 5 운임 포함 · 6 직접 단가 · 7 비고 · 8 옛 모양(칸이 빠짐) · 9 옛 모양(`items` 만) ·
    10 아주 긴 이름 · 11 `<b>` 와 따옴표 · 12 프리랜서가 만들어 주문 6에 이은 것
"""
from __future__ import annotations

import datetime
import json
import os
from pathlib import Path
from typing import Any

from tools.qa.fixtures import serve

LOGINS = {
    "sales": {"username": "qa_sales", "role": "STAFF", "team": "SALES", "name": "시험영업"},
    "other": {"username": "qa_other", "role": "STAFF", "team": "SALES", "name": "시험영업둘"},
    "freelancer": {"username": "qa_freelancer", "role": "STAFF", "team": "SALES", "name": "시험프리"},
    "partner": {"username": "qa_partner", "role": "STAFF", "team": None, "name": "시험협력"},
    "guest": {"username": "qa_guest", "role": "STAFF", "team": None, "name": "나갈 사람"},
}
#: 계산기 표도 `public` 에 둔다. 견주는 도구가 PostgreSQL 에서는 그 자리의 줄만 읽는다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0", "WD_CALCULATOR_SCHEMA": "public",
       "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1", "FOMS_SHELL_V3_COHORT": "all"}

DATA = Path(__file__).resolve().parents[3] / "data"
SAVED = datetime.datetime(2026, 12, 1, 3, 0)
LONG = "거실 벽 전체를 덮는 아주 긴 이름의 맞춤 붙박이장 " * 4
#: 분류에 따라 셈하는 가장 짧은 가로가 다르다. 적지 않은 제품은 분류가 없다.
CATEGORIES = {2: "붙박이장", 4: "붙박이장", 7: "슬라이딩", 9: "주방", 10: "붙박이장", 14: "신발장", 17: "주방", 24: "슬라이딩"}
#: 단가 칸이 아예 없으면 옛 제품 설정 화면이 열리지 않아(500) 0원으로 둔다.
ODD_PRODUCTS = [
    {"id": 101, "name": "모르는 방식 제품", "category": "기타", "pricing_type": "박스", "price_1m": 100000, "price_30cm": 0, "price_1cm": 0},
    {"id": 102, "name": "단가 없는 제품", "category": "기타", "pricing_type": "30cm", "price_30cm": 0, "price_1cm": 0},
    {"id": 103, "name": LONG.strip(), "category": "붙박이장", "pricing_type": "30cm", "price_30cm": 77700, "price_1cm": 2590},
    {"id": 104, "name": "<b>굵은</b> \"따옴표\" 제품", "category": "주방", "pricing_type": "1m", "price_1m": 333333,
     "coupon_type": "fixed", "coupon_value": 5000, "brand": "하우드", "quote_rule": "min", "quote_min_mm": 1500},
]


def _table(name: str, key: str) -> Any:
    """저장소에 든 첫 단가표의 한 묶음."""
    return json.loads((DATA / f"{name}.json").read_text(encoding="utf-8"))[key]


def _settings() -> dict[str, Any]:
    """제품 설정 한 줄에 담을 값."""
    products = _table("products", "products")[:18]
    for product in products:
        if product["id"] in CATEGORIES:
            product["category"] = CATEGORIES[product["id"]]
    notes = [group for group in _table("notes_categories", "categories") if group["id"] in (1, 5)]
    return {"products": products + ODD_PRODUCTS, "additional_options": _table("additional_options", "categories")[:3],
            "notes_categories": notes, "spec_field_presets": _table("spec_field_presets", "spec_field_presets")}


def part(product_id: int, width: int, *fees: tuple[str, int]) -> dict[str, Any]:
    """제품을 골라 넣은 구성 한 줄."""
    return {"mode": "select", "productId": product_id, "widthMm": width, "widthInput": str(width),
            "additionalFees": [{"name": name, "amount": amount} for name, amount in fees]}


def quote(number: int, name: str, base: float, parts: list[dict[str, Any]], *options: tuple[str, int, int], notes: str = "") -> dict[str, Any]:
    """저장된 견적 안의 견적 한 개. 옵션은 (이름, 값, 개수)."""
    extra = sum(price * count for _, price, count in options)
    return {"id": f"est_{number}", "productId": None, "productName": name, "displayName": name, "widthMm": 0,
            "basePrice": base, "options": [{"name": n, "price": p, "quantity": q} for n, p, q in options],
            "additionalPrice": extra, "totalPrice": base + extra, "baseComponents": parts, "notes": notes}


def saved(*quotes: dict[str, Any], coupon: int = 0, shipping: int = 0, included: bool = False, **more: Any) -> dict[str, Any]:
    """저장 단추가 서버로 보내는 꼴."""
    base, extra = (sum(one[key] for one in quotes) for key in ("basePrice", "additionalPrice"))
    return {"estimates": list(quotes), "totalBasePrice": base, "totalAdditionalPrice": extra,
            "totalPrice": base + extra - coupon + (0 if included else shipping), "coupon_discount": coupon,
            "shipping_cost": shipping, "shipping_included": included, "notes": "", **more}


def _estimates() -> list[tuple[str, dict[str, Any]]]:
    """저장 견적 열둘. 번호는 차례대로 1부터."""
    one = quote(1, "몰딩(푸쉬) 2,841mm", 802000, [part(2, 2841)])
    kitchen = quote(2, "주방 상하부장", 1625000, [part(9, 2500)], ("TYPE01", 300000, 1))
    by_hand = {"mode": "manual", "manualName": "직접 만든 장", "widthMm": 3000, "widthInput": "3000", "additionalFees": [],
               "manualPricing": {"pricing_type": "30cm", "price_30cm": 90000, "price_1cm": 3000}}
    six = [quote(n, f"방 {n} 몰딩", 844000, [part(2, 3000)], ("TYPE02", 380000, n % 3)) for n in range(1, 7)]
    old = {"id": 7, "productId": 7, "productName": "슬라이딩", "widthMm": 2700, "basePrice": 918000}
    return [
        ("홍길동", saved(one, order_id=1)),
        ("홍길동", saved(*six)),
        ("김철수", saved(kitchen, coupon=50000)),
        ("김철수", saved(kitchen, coupon=0)),
        ("이영희", saved(one, shipping=80000, included=True)),
        ("이영희", saved(quote(6, "직접 만든 장", 900000, [by_hand]), shipping=80000)),
        ("홍길동", saved(quote(7, "비고 있는 견적", 852000, [part(2, 2841, ("도장비", 50000))], notes="여닫이 5자 적용\n현장에서 다시 잼"),
                      notes="전체 비고")),
        ("옛모양 하나", {"estimates": [old], "totalPrice": 918000, "notes": "옛 비고"}),
        ("옛모양 둘", {"items": [{"name": "붙박이장", "price": 500000}], "total": 500000, "finalPrice": 487000}),
        (LONG.strip()[:100], saved(quote(10, LONG.strip(), 777000, [part(103, 3000)]))),
        ("<b>굵은</b> \"손님\" '이름'", saved(quote(11, "<b>굵은</b> \"견적\" '이름'", 499999.5, [part(104, 1500)]))),
        ("시험프리손님", saved(one, coupon=10000, order_id=6)),
    ]


def _follow_clock(engine: Any) -> None:
    """계산기 DB 의 now() 도 준비물의 멈춘 시각을 주게 한다. 계산기는 접속을 따로 열어 틀이 해 주지 못한다."""
    from sqlalchemy import event

    lite = engine.dialect.name == "sqlite"

    def follow(connection: Any, _record: Any) -> None:
        if lite:
            connection.create_function("current_timestamp", 0, lambda: datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d %H:%M:%S"))
            return
        connection.execute("set search_path to public, pg_catalog")  # 틀이 만든 public.now() 가 먼저 잡힌다
        connection.commit()

    event.listen(engine, "connect", follow)
    engine.dispose()


def _calculator() -> None:
    """계산기 표를 만들고 채운다. 환경이 정해진 뒤에 읽어야 해서 여기서 부른다."""
    from sqlalchemy.orm import Session

    import wdcalculator_db as calc
    import wdcalculator_models as tables

    engine, when = calc.wd_calculator_engine, {"created_at": SAVED, "updated_at": SAVED}
    _follow_clock(engine)
    calc.WDCalculatorBase.metadata.drop_all(bind=engine)  # 앱이 뜰 때 만든 표는 진짜 now() 에 묶여 있다
    calc.WDCalculatorBase.metadata.create_all(bind=engine)
    with Session(bind=engine) as db:
        if os.environ.get("FOMS_FIXTURE_CATALOG") != "none":  # 없으면 서버가 처음 값을 파일에서 읽어 채운다
            db.merge(tables.WDCalculatorProductSettings(id=1, **_settings(), **when))
        for number, (name, data) in enumerate(_estimates(), 1):
            at = SAVED + datetime.timedelta(hours=number)
            db.add(tables.Estimate(customer_name=name, estimate_data=data, created_at=at, updated_at=at))
            db.flush()
        db.add(tables.EstimateHistory(estimate_id=1, estimate_data=saved(), created_at=SAVED))
        db.add_all(tables.EstimateOrderMatch(estimate_id=e, order_id=o, matched_at=SAVED) for e, o in ((1, 1), (12, 6)))
        db.commit()


ITEM = {"product_name": "붙박이장", "spec": "2400*600*2300", "color": "흰색", "quantity": 1, "price": 1200000}
#: 주문마다 자세한 내용에서 다른 칸
DETAILS: list[dict[str, Any]] = [
    {"meta": {"wdc_estimate_id": 1}},
    {"payment": {"deposit": "300,000", "discount": "50,000", "free_input": "운반비 : 80,000\n사다리차 120,000\n글만 있는 줄"},
     "totals": {"free_input_amount": 250000}},
    {"flags": {"factory2": True}, "parties": {"orderer": {"name": "라홈"}}, "payments": {"deposit": {"amount": 100000}}},
    {"meta": {"draft": True}, "items": []},
    {},
    {"items": [ITEM, {**ITEM, "product_name": "신발장", "quantity": 2, "price": 333333, "color": "", "option_detail": "손잡이 없음",
                      "spec_rows": [{"spec_width": "900", "spec_depth": "400", "spec_height": "2300"}, {"w": "1200", "d": "600"}]}, {}],
     "estimate_preview": {"manual_rows": [
         {"id": "m1", "after_index": -1, "product_name": "맨 앞 줄", "amount": "10,000", "affects_total": True},
         {"after_index": 1, "product_name": "안내만", "quantity": "1식", "amount": "별도", "affects_total": "false"},
         {"id": "m3", "after_index": 99, "product_name": "번호가 넘친 줄", "amount": "-5,000", "affects_total": 1}]}},
]
NAMES = ("홍길동", "김철수", "홍길동", "시험초안", "김철수", "시험프리손님")


def _orders(ctx: Any) -> None:
    import models

    for number, (name, more) in enumerate(zip(NAMES, DETAILS, strict=True), 1):
        phone, manager = f"010-0000-000{number}", LOGINS["freelancer" if number == 6 else "sales"]["name"]
        parties = {"customer": {"name": name, "phone": phone}, "manager": {"name": manager}, "orderer": {"name": "시험발주처"}}
        details = {"workflow": {"stage": "RECEIVED"}, "site": {"address_full": f"서울 어딘가 {number}"}, "items": [ITEM],
                   "schedule": {"construction": {"date": "2026-12-28"}}, **more, "parties": {**parties, **more.get("parties", {})}}
        status = {4: "DRAFT", 5: "DELETED"}.get(number, "RECEIVED")
        ctx.db_session.add(models.Order(
            received_date="2026-12-01", customer_name=name, phone=phone, address=f"서울 어딘가 {number}", product="붙박이장",
            is_erp_order=True, manager_name=manager, status=status, erp_stage_code="RECEIVED", structured_data=details,
            deleted_at="2026-12-10 10:00:00" if number == 5 else None, created_at=SAVED + datetime.timedelta(hours=number)))
        ctx.db_session.commit()


def _people(ctx: Any) -> None:
    """협력사를 만들어 두 계정을 잇고, 프리랜서를 켠다. 프리랜서의 주문은 이름이 같아 저절로 이어진다."""
    import models
    from foms.services.sales_commission.settings import save_freelancer

    org = models.PartnerOrg(name="시험협력사")
    ctx.db_session.add(org)
    ctx.db_session.flush()
    for label in ("partner", "guest"):
        ctx.users[label].role, ctx.users[label].partner_org_id = "PARTNER", org.id
    person = ctx.users["freelancer"]
    rate = {"effective_month": "2026-01", "lahom_bp": 300, "haud_bp": 200, "personal_bp": 500}
    save_freelancer(ctx.db_session, person.id,
                    {"match_name": person.name, "start_month": "2026-01", "tax_type": "WITHHOLD_3_3", "active": True, "rate": rate},
                    base_version=0, actor_user_id=ctx.user.id)
    ctx.db_session.commit()


def seed(ctx: Any) -> None:
    """사람 → 주문 → 계산기 차례로 심는다."""
    _people(ctx)
    _orders(ctx)
    _calculator()


if __name__ == "__main__":
    # 따로 둔 계산기 DB 를 가리키는 값이 켜져 있으면 견줄 두 서버가 그 하나를 나눠 쓴다.
    os.environ.pop("WD_CALCULATOR_DATABASE_URL", None)
    serve(seed, logins=LOGINS)
