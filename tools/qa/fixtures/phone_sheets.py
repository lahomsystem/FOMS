"""폰 창(사진 보기 · 출고 세부 창) 닫기 손짓 점검 준비물 — installer_dayoff 위에 출고 · 완료 주문을 더 심는다.

로그인 이름표는 installer_dayoff 그대로(installer · shipper · admin).
- 2026-12-24 시공 주문 5건(잠금손님10~14, 도면 3장 · 시공 사진 2장) — 폰 출고 하루 표(/erp/shipment?date=2026-12-24)에 줄로 뜬다.
- 완료 주문 6건(잠금손님20~25, 시공 사진 3장) — 폰 시공 완료 탭(/erp/completion)에 줄로 뜬다.
사진 파일은 저장소에 없다 — 시험이 /api/files/view · thumb 를 가짜 그림으로 바꿔 준다.
실행: python -m tools.qa.fixtures.phone_sheets --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from typing import Any

from tools.qa.fixtures import installer_dayoff as base
from tools.qa.fixtures import serve

LOGINS = dict(base.LOGINS)
#: 폰 출고 새 화면(하루 표 · 세부 창)을 켠다.
ENV = dict(base.ENV, FOMS_SHIP_PHONE_V2_ENABLED="1", FOMS_SHIP_PHONE_V2_COHORT="all")
SHIP_DAY = "2026-12-24"
DONE_DAYS = ["2026-12-18", "2026-12-19", "2026-12-20", "2026-12-17", "2026-12-16", "2026-12-15"]


def _photo(models: Any, order_id: int, cat: str, n: int, name: str) -> Any:
    return models.OrderAttachment(order_id=order_id, filename=f"{name}{n}.jpg", file_type="image", category=cat,
                                  storage_key=f"orders/{order_id}/{cat}/2026_{name}{n}.jpg", file_size=1000)


def seed(ctx: Any) -> None:
    base.seed(ctx)
    import models
    db = ctx.db_session

    def order(day: str, status: str, n: int) -> Any:
        sd = {"parties": {"customer": {"name": f"잠금손님{n}"}}, "workflow": {"stage": status},
              "schedule": {"construction": {"date": day, "time": "오전"}},
              "shipment": {"construction_workers": [base.ME]}}
        o = models.Order(received_date=day, customer_name=f"잠금손님{n}", phone="010-1111-0000",
                         address=f"서울 잠금동 {n}", product="붙박이장", status=status, is_erp_order=True,
                         structured_data=sd, erp_stage_code=status, erp_construction_date=day)
        db.add(o)
        db.flush()
        db.add(models.OrderScheduleDate(order_id=o.id, kind="construction", date=day, source="beta_schedule"))
        return o

    for n in range(10, 15):
        o = order(SHIP_DAY, "CONSTRUCTION", n)
        for k in range(3):
            db.add(_photo(models, o.id, "drawing", k, "dr"))
        for k in range(2):
            db.add(_photo(models, o.id, "construction", k, "cp"))
    for n, day in zip(range(20, 26), DONE_DAYS):
        o = order(day, "COMPLETED", n)
        o.completion_date = day
        for k in range(3):
            db.add(_photo(models, o.id, "construction", k, "cp"))
    db.commit()


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
