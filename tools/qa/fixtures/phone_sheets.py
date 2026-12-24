"""폰 창(사진 보기 · 출고 세부 창) 닫기 손짓 점검 준비물 — installer_dayoff 위에 출고 · 완료 주문을 더 심는다.

로그인 이름표는 installer_dayoff 그대로(installer · shipper · admin).
- 나흘 뒤 시공할 주문 5건(잠금손님10~14, 도면 3장 · 시공 사진 2장) — 폰 출고(/erp/shipment)에 줄로 뜬다. 시공 기사에게는 오늘부터 2주만 보인다.
- 요 며칠 사이 완료한 주문 6건(잠금손님20~25, 시공 사진 3장) — 폰 시공 완료 탭(/erp/completion)에 줄로 뜬다.
사진 파일은 저장소에 없다 — 시험이 /api/files/view · thumb 를 가짜 그림으로 바꿔 준다.
실행: python -m tools.qa.fixtures.phone_sheets --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import datetime
from typing import Any

from tools.qa.fixtures import installer_dayoff as base
from tools.qa.fixtures import serve

LOGINS = dict(base.LOGINS)
#: 폰 출고 새 화면(하루 표 · 세부 창)을 켠다.
ENV = dict(base.ENV, FOMS_SHIP_PHONE_V2_ENABLED="1", FOMS_SHIP_PHONE_V2_COHORT="all")
#: 오늘에서 며칠 뒤인지(지난날은 음수). 화면이 오늘을 기준으로 거르므로 날짜를 못 박으면 그날이 지난 뒤 빈 화면이 된다.
SHIP_IN = 4
DONE_IN = (-2, -1, 0, -3, -4, -5)
KST = datetime.timezone(datetime.timedelta(hours=9))


def _photo(models: Any, order_id: int, cat: str, n: int, name: str) -> Any:
    return models.OrderAttachment(order_id=order_id, filename=f"{name}{n}.jpg", file_type="image", category=cat,
                                  storage_key=f"orders/{order_id}/{cat}/2026_{name}{n}.jpg", file_size=1000)


def seed(ctx: Any) -> None:
    base.seed(ctx)
    import models
    db = ctx.db_session
    today = datetime.datetime.now(KST).date()

    def order(days: int, status: str, n: int) -> Any:
        day = (today + datetime.timedelta(days=days)).isoformat()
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
        o = order(SHIP_IN, "CONSTRUCTION", n)
        for k in range(3):
            db.add(_photo(models, o.id, "drawing", k, "dr"))
        for k in range(2):
            db.add(_photo(models, o.id, "construction", k, "cp"))
    for n, days in zip(range(20, 26), DONE_IN):
        o = order(days, "COMPLETED", n)
        o.completion_date = o.received_date
        for k in range(3):
            db.add(_photo(models, o.id, "construction", k, "cp"))
    db.commit()


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
