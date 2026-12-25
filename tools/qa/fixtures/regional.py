"""지방 · 자가실측 · 수도권 주문판 비교용 준비물 — 칸 하나마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시험손님상차오늘` = 상차일이 오늘인 집).
날짜는 비교 시각 2026-12-16 14:00 과 2027-01-01 00:30 에 맞춰 골랐다.
실행: python -m tools.qa.fixtures.regional --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from tools.qa.fixtures import people, serve
from tools.qa.fixtures.completion import Desk

LOGINS = people.LOGINS

#: 폰 화면을 켠다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local"}

BEFORE, TODAY, TOMORROW, NEW_YEAR = "2026-12-10", "2026-12-16", "2026-12-17", "2027-01-01"
FIRST_ORDER_AT = datetime(2026, 11, 1, 1, 0)
#: 주문을 전달한 도면 기록과, 그 뒤에 손님이 수정을 부탁한 기록.
SENT_DRAWING = {"action": "TRANSFER", "transferred_at": "2026-12-06T10:00:00"}
ASKED_CHANGE = {"action": "REQUEST_REVISION", "at": "2026-12-07T10:00:00"}


class Boards:
    """주문을 넣은 시각이 하나씩 늦어지게 하며 주문판의 주문을 만든다."""

    def __init__(self, desk: Desk) -> None:
        self.desk = desk

    def order(self, name: str, stage: str, *, erp: bool = True, structured: dict | None = None, **columns: Any) -> int:
        """주문 하나를 넣고 번호를 돌려준다. `columns` 는 표의 칸, `structured` 는 구조화 자료의 칸."""
        made = FIRST_ORDER_AT + timedelta(minutes=len(self.desk.ids))
        return self.desk.order(name, None, stage, columns={"created_at": made, "is_erp_order": erp, **columns}, **(structured or {}))

    def regional(self, name: str, stage: str = "RECEIVED", **more: Any) -> int:
        """지방 주문 하나. 주소를 따로 주지 않으면 부산이다."""
        return self.order(name, stage, **{"is_regional": True, "address": "부산 해운대구 1", **more})

    def event(self, order_id: int, event_type: str, day: str, **payload: Any) -> None:
        """그날 남은 기록 하나를 바로 넣는다."""
        import models

        self.desk.db.add(models.OrderEvent(
            order_id=order_id, event_type=event_type, payload=payload, created_at=datetime.fromisoformat(f"{day}T01:00")))
        self.desk.db.commit()


def seed_regional(boards: Boards) -> None:
    """지방 — 진행 중 · 상차 예정 · 설치 예정 · AS · 완료와 그 사이의 날짜들."""
    done = {"measurement_completed": True}
    boards.regional("시험손님지방접수", regional_memo="문 앞에 두기", construction_type="하우드 시공")
    boards.regional("시험손님옛지방", erp=False, construction_type="협력사 시공", notes="예전 주문")
    boards.regional("시험손님지방도면", "DRAWING", **done)
    boards.regional("시험손님상차오늘", "PRODUCTION", shipping_scheduled_date=TODAY, address="경남 창원시 1", **done)
    boards.regional("시험손님상차오늘대구", "PRODUCTION", shipping_scheduled_date=TODAY, address="대구 달서구 1",
                    scheduled_date="2026-12-20", **done)
    boards.regional("시험손님상차오늘모름", "PRODUCTION", shipping_scheduled_date=TODAY, address="어딘가 1", **done)
    boards.regional("시험손님상차내일", "PRODUCTION", shipping_scheduled_date=TOMORROW, construction_type="하우드 시공", **done)
    boards.regional("시험손님상차새해", "PRODUCTION", shipping_scheduled_date=NEW_YEAR, **done)
    boards.regional("시험손님상차실측전", shipping_scheduled_date=TOMORROW)
    boards.regional("시험손님상차지남", "PRODUCTION", shipping_scheduled_date=BEFORE, scheduled_date="2026-12-18", **done)
    boards.regional("시험손님상차글", shipping_scheduled_date="12월 말", **done)
    boards.regional("시험손님지방보류", "ON_HOLD", shipping_scheduled_date=TOMORROW, **done)
    boards.regional("시험손님지방설치", "SCHEDULED", scheduled_date="2026-12-19", shipping_scheduled_date=BEFORE)
    boards.regional("시험손님지방설치날없음", "SCHEDULED")
    boards.regional("시험손님지방에이에스", "AS_RECEIVED", as_received_date=BEFORE)
    boards.regional("시험손님다시상차", "AS_RECEIVED", shipping_scheduled_date=TOMORROW)
    boards.regional("시험손님에이에스끝", "AS_COMPLETED")
    boards.regional("시험손님지방완료", "COMPLETED", completion_date=BEFORE, regional_cargo_sent=True, **done)
    boards.regional("시험손님지방시에스", "CS", **done)
    boards.regional("시험손님지방삭제", deleted_at=datetime(2026, 12, 1), status="DELETED")
    boards.regional("시험손님체크다함", "DRAWING", regional_sales_order_upload=True, regional_blueprint_sent=True,
                    regional_order_upload=True, regional_cargo_sent=True, regional_construction_info_sent=True, **done)


def seed_shares(boards: Boards) -> None:
    """도면 · 계약서를 보낸 것 · 실패한 것 · 보내는 중인 것과 관리자에게 물은 것."""
    import models
    from foms.services.orders import regional_auto_share as share

    boards.desk.db.add(models.SystemSetting(setting_key=share.SETTING_KEY, setting_value={"enabled": True}))
    no_phone = {"parties": {"customer": {"name": "시험손님", "phone": ""}}}

    def home(name: str, *states: str, asked: bool = False, history: tuple = (SENT_DRAWING,)) -> int:
        number = boards.regional(name, "DRAWING", structured={**no_phone, "drawing_transfer_history": list(history)})
        for state in states:
            boards.event(number, share.EVENT_SHARE, "2026-12-07", kind="bundle", status=state, phone_tail="0000",
                         error="no_valid_phone", auto={"trigger": "drawing_transfer"})
        if asked:
            boards.event(number, share.EVENT_ASK, "2026-12-08", reason="revision", round=2, transfer_count=2)
        return number

    home("시험손님보냄", "sent")
    home("시험손님못보냄", "failed")
    home("시험손님보내는중", "in_flight")
    home("시험손님물음", "sent", asked=True)
    home("시험손님물음둘", asked=True)
    home("시험손님물음중보냄", "in_flight", asked=True)
    home("시험손님고치는중", "sent", asked=True, history=(SENT_DRAWING, ASKED_CHANGE))
    closed = home("시험손님안보냄", asked=True)
    boards.event(closed, share.EVENT_ASK_CLOSED, "2026-12-09")


def seed_missing(boards: Boards) -> None:
    """지방 표시를 빠뜨린 주문 — 최근 것 · 오래된 것 · 초안에서 온 것 · 지방이 아닌 곳."""
    from foms.services.auth.freelancer_orders import DRAFT_CREATED_EVENT
    from foms.services.orders.order_create import CREATED_EVENT

    recent = datetime(2026, 12, 14, 1, 0)
    boards.order("시험손님빠짐", "RECEIVED", erp=False, address="대구 달서구 1", created_at=recent)
    boards.order("시험손님빠짐둘", "RECEIVED", structured={"site": {"address_full": "경북 포항시 남구 1"}}, created_at=recent)
    boards.order("시험손님빠짐옛날", "RECEIVED", erp=False, address="울산 남구 1", created_at=datetime(2026, 10, 1))
    draft = boards.order("시험손님빠짐초안", "RECEIVED", erp=False, address="부산 동래구 1", created_at=recent)
    boards.event(draft, DRAFT_CREATED_EVENT, "2026-12-14")
    late = boards.order("시험손님초안뒤등록", "RECEIVED", erp=False, address="경남 김해시 1", created_at=datetime(2026, 10, 1))
    boards.event(late, DRAFT_CREATED_EVENT, "2026-10-01")
    boards.event(late, CREATED_EVENT, "2026-12-15")


def seed_self(boards: Boards) -> None:
    """자가실측 — 진행 중 · 설치 예정 · CS · AS · 완료, 협력사 주문 하나."""
    import models

    def home(name: str, stage: str, **more: Any) -> int:
        return boards.order(name, stage, is_self_measurement=True, **more)

    home("시험손님자가접수", "RECEIVED", regional_memo="치수 받음", measurement_date=BEFORE)
    home("시험손님자가도면", "DRAWING")
    home("시험손님자가설치", "SCHEDULED", scheduled_date="2026-12-19")
    home("시험손님자가시에스", "CS")
    home("시험손님자가에이에스", "AS_RECEIVED")
    home("시험손님자가에이에스끝", "AS_COMPLETED")
    home("시험손님자가완료", "COMPLETED", completion_date=BEFORE)
    org = boards.desk.db.query(models.PartnerOrg).filter_by(name=people.PARTNER_NAME).one()
    boards.regional("시험손님협력사", "DRAWING", partner_org_id=org.id)


def seed_metro(boards: Boards) -> None:
    """수도권 — 알림 네 칸 · AS · 보류, 쉼표로 이은 날짜와 읽지 못하는 날짜. 한 번에 보여 줄 수를 넘기는 주문은 맨 뒤에 넣는다."""
    boards.order("시험손님오늘실측", "MEASURED", measurement_date=TODAY)
    boards.order("시험손님여러날실측", "MEASURED", measurement_date=f"{BEFORE}, {TODAY},{NEW_YEAR}")
    boards.order("시험손님설치미정", "MEASURED", measurement_date=BEFORE, scheduled_date="")
    boards.order("시험손님설치정함", "MEASURED", measurement_date=BEFORE, scheduled_date="2026-12-20")
    boards.order("시험손님실측글", "MEASURED", measurement_date="다음 주")
    boards.order("시험손님실측내일", "RECEIVED", measurement_date=TOMORROW)
    boards.order("시험손님설치지남", "SCHEDULED", scheduled_date=BEFORE)
    boards.order("시험손님상차예정지남", "SHIPPED_PENDING", scheduled_date=f"글,{BEFORE}")
    boards.order("시험손님설치새해", "SCHEDULED", scheduled_date=NEW_YEAR)
    boards.order("시험손님수도권에이에스", "AS_RECEIVED", as_received_date=BEFORE)
    boards.order("시험손님수도권보류", "ON_HOLD")
    for number in range(22):
        boards.order(f"시험손님진행{number}", "PRODUCTION")
    for number in range(51):
        day = datetime(2026, 10, 1) + timedelta(days=number)
        boards.order(f"시험손님완료{number}", "AS_COMPLETED" if number % 5 == 0 else "COMPLETED", completion_date=f"{day:%Y-%m-%d}")


def seed(ctx: Any) -> None:
    """계정을 채우고 주문판의 칸마다 주문을 만든다."""
    people.finish(ctx)
    desk = Desk(ctx)
    boards = Boards(desk)
    for part in (seed_regional, seed_shares, seed_missing, seed_self, seed_metro):
        part(boards)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print("SEEDED regional " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
