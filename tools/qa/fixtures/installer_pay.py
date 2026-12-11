"""설치 시공비 화면의 준비물 — 지난달 · 이번 달 둘 다, 기사님 이름 15건, '확인 필요' 줄 포함.

이 화면은 처음에 지난달을 연다(설계서 §6.2 P7). 그래서 두 달을 함께 심는다.
실행: python -m tools.qa.fixtures.installer_pay --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import serve

MONTHS = ("2026-11", "2026-12")
WORKERS = ["마루", "나래", "보람", "아름", "다솜", "하늘", "새봄", "가람", "누리", "소담",
           "이든", "한결", "도담", "라온", "슬기"]
TAX = ("WITHHOLD_3_3", "VAT_10", "WITHHOLD_3_3", "NONE")


def seed(ctx: Any) -> None:
    """설정 · 기사님 · 주문(확인 필요 줄 포함)을 심고 바깥으로 나가는 읽기를 가짜로 바꾼다."""
    from foms.services.installer_pay import month_view as mv
    from foms.services.installer_pay.settings import save_settings
    from models import Order

    db = ctx.db_session

    class _Reading:
        def __init__(self, meters: int) -> None:
            self.meters, self.source, self.reason, self.previous_m = meters, "MEMORY", "", None

    mv._default_shipment_settings = lambda: {"construction_workers": WORKERS, "as_technicians": ["다온"]}
    mv._default_distance_reader = lambda db_, orders, origin_key: {o.id: _Reading(12_000) for o in orders}

    settings = {
        "price_versions": [{
            "effective_date": "2026-01-01",
            "rates": {"붙박이장": 11_000, "하프장": 13_000},
            "extras": [{"key": "ladder", "label": "사다리차", "unit_price": 30_000},
                       {"key": "etc", "label": "기타", "free_amount": True}],
            "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 40_000}],
        }],
        "category_rules": [{"contains": "붙박이", "category": "붙박이장"},
                           {"contains": "하프", "category": "하프장"}],
        "workers": [{"name": w, "aliases": [], "tax_type": TAX[i % len(TAX)]} for i, w in enumerate(WORKERS)],
    }
    save_settings(db, settings, base_version=0, actor_user_id=ctx.user.id)
    db.commit()

    n = 0
    for month in MONTHS:
        for day in range(1, 11):
            for wi, worker in enumerate(WORKERS):
                if (day + wi) % 3 == 0:
                    continue
                n += 1
                # 7번째마다 '시공비 아님'(철거) 품목을 넣어 확인 필요 줄을 만든다.
                product = "철거비" if n % 7 == 0 else ("붙박이장" if n % 2 else "하프장 수납")
                sd = {"items": [{"product_name": product, "spec_width": str(1800 + 300 * (n % 5))}],
                      "schedule": {"construction": {"date": f"{month}-{day:02d}"}},
                      "shipment": {"construction_workers": [worker]}}
                db.add(Order(received_date="2026-11-20", customer_name=f"시험손님{n}", phone="010-0000-0000",
                             address=f"서울 어딘가 {n}", product=product, status="COMPLETED",
                             is_erp_order=True, structured_data=sd))
    db.commit()
    print(f"SEEDED orders={n}", flush=True)


if __name__ == "__main__":
    serve(seed)
