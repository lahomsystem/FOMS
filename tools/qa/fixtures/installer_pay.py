"""설치 시공비 화면의 준비물 — 지난달 · 이번 달 둘 다, 기사님 이름 15건, '확인 필요' 줄 포함.

이 화면은 처음에 지난달을 연다(설계서 §6.2 P7). 그래서 두 달을 함께 심는다.
기사님 폰 화면용으로 시공팀 계정 `installer`(qa_installer)를 기사님 '마루' 줄에 붙이고, 그 기사님의 문의를 기다림 · 답 끝 한 건씩 넣는다
(문의 알림은 DB 에 바로 넣어 나가지 않는다). 로그인 이름표: installer(기사님 마루) · accounting(회계 담당) · admin(기본 관리자).
실행: python -m tools.qa.fixtures.installer_pay --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import serve

MONTHS = ("2026-11", "2026-12")
WORKERS = ["마루", "나래", "보람", "아름", "다솜", "하늘", "새봄", "가람", "누리", "소담",
           "이든", "한결", "도담", "라온", "슬기"]
TAX = ("WITHHOLD_3_3", "VAT_10", "WITHHOLD_3_3", "NONE")
LOGINS = {
    "installer": {"username": "qa_installer", "role": "STAFF", "team": "CONSTRUCTION", "name": WORKERS[0]},
    "accounting": {"username": "qa_accounting", "role": "STAFF", "team": "ACCOUNTING", "name": "회계담당"},
}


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
        "phone_level": "all",   # 처음 값은 안 보임 — 폰 화면 확인을 위해 켜 둔다
        "price_versions": [{
            "effective_date": "2026-01-01",
            "rates": {"붙박이장": 11_000, "하프장": 13_000},
            "extras": [{"key": "ladder", "label": "사다리차", "unit_price": 30_000},
                       {"key": "etc", "label": "기타", "free_amount": True}],
            "as_items": [{"key": "as_basic", "label": "AS 방문", "amount": 40_000}],
        }],
        "category_rules": [{"contains": "붙박이", "category": "붙박이장"},
                           {"contains": "하프", "category": "하프장"}],
        "workers": [{"name": w, "aliases": [], "tax_type": TAX[i % len(TAX)],
                     "user_id": ctx.users["installer"].id if i == 0 else None} for i, w in enumerate(WORKERS)],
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
    _seed_phone(ctx)
    _seed_inquiries(ctx)
    print(f"SEEDED orders={n}", flush=True)


def _seed_phone(ctx: Any) -> None:
    """기사님 '마루' 의 가짜 전화번호 하나 — 계정 연결 행으로(회계 화면의 [기사님께 전화] 단추 확인용)."""
    from models import InstallationWorker

    ctx.db_session.add(InstallationWorker(external_worker_id="QA-MARU", display_name=WORKERS[0], phone="010-0000-0000",
                                          user_id=ctx.users["installer"].id))
    ctx.db_session.commit()


def _seed_inquiries(ctx: Any) -> None:
    """기사님 '마루' 의 문의 둘 — 기다림 하나 · 회계가 답한 것 하나(DB 에 바로 넣는다).

    시안 비교 시험은 문의 표가 없던 옛 판 나무로도 이 준비물을 띄운다 — 그때는 문의를 넣지 않는다.
    """
    from foms.services.datetime_kst import now_utc_naive
    import models

    InstallerPayInquiry = getattr(models, "InstallerPayInquiry", None)
    if InstallerPayInquiry is None:
        return

    me, acct = ctx.users["installer"], ctx.users["accounting"]
    line = {"day": f"{MONTHS[0]}-02", "kind": "item", "order_id": None, "item_ref": "", "item_name": "붙박이장", "amount": 11_000}
    base = {"month": MONTHS[0], "worker_key": WORKERS[0], "user_id": me.id, "line_ref": line}
    ctx.db_session.add_all([
        InstallerPayInquiry(**base, reason="UNITS", message="자수가 3이 아니라 4 같습니다", status="OPEN"),
        InstallerPayInquiry(**base, reason="MATE", message="같이 간 사람이 빠졌습니다", status="DONE",
                            answer="확인해서 고쳤습니다", answered_by=acct.id, answered_at=now_utc_naive()),
    ])
    ctx.db_session.commit()


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
