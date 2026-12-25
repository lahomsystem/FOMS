"""실측 현황 비교용 준비물 — 화면이 가르는 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시험손님오늘다녀옴` = 오늘 다녀왔다고 표시한 집).
날짜는 비교 시각 2026-12-16 14:00 과 2027-01-01 00:30 에 맞춰 골랐다.
실행: python -m tools.qa.fixtures.measure --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from tools.qa.fixtures import people, serve
from tools.qa.fixtures.completion import SALES, Desk

LOGINS = people.LOGINS

#: 폰 화면을 켠다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FOMS_V3_SHELL_COHORT": "all", "FOMS_SHELL_V3_ENABLED": "1",
       "FOMS_SHELL_V3_COHORT": "all", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local"}

BEFORE, YESTERDAY, TODAY, TOMORROW = "2026-12-10", "2026-12-15", "2026-12-16", "2026-12-17"
NEW_YEAR, NEW_YEAR_NEXT = "2027-01-01", "2027-01-02"
OTHER_MANAGER = "시험상담장"


class Board:
    """실측 날짜와 시간을 넣은 주문을 만든다."""

    def __init__(self, desk: Desk) -> None:
        self.desk = desk

    def order(self, name: str, day: str | None, at: str | None = None, *, stage: str = "MEASURE",
              columns: dict | None = None, **structured: Any) -> int:
        """주문 하나를 넣고 번호를 돌려준다. `structured` 는 구조화 자료의 칸을 통째로 바꾼다."""
        schedule = {"measurement": {"date": day, "time": at}, "construction": {"date": None, "time": None}}
        return self.desk.order(
            name, None, stage,
            columns={"measurement_date": day, "measurement_time": at, **(columns or {})},
            **{"schedule": schedule, **structured})


def _party(name: str, manager: str | None = SALES, phone: str = "010-0000-0000") -> dict:
    return {"customer": {"name": name, "phone": phone}, "manager": {"name": manager}}


def seed_today(board: Board) -> None:
    """오늘 — 시간 · 담당 · 지역 · 메모 · 다녀옴이 저마다 다른 집."""
    board.order("시험손님오늘아침", TODAY, "09:30", columns={"address": "서울 강남구 1"})
    board.order("시험손님오늘오후", TODAY, "14:00", columns={"address": "경기 성남시 분당구 1"})
    board.order("시험손님오늘종일", TODAY, "종일", columns={"address": "인천 연수구 1"})
    board.order("시험손님오늘시간없음", TODAY, columns={"address": "경기 고양시 1"})
    board.order("시험손님오늘시간글", TODAY, "점심 지나서")
    board.order("시험손님오늘다른담당", TODAY, "11:00", columns={"manager_name": OTHER_MANAGER},
                parties=_party("시험손님오늘다른담당", OTHER_MANAGER))
    board.order("시험손님오늘담당없음", TODAY, "10:00", columns={"manager_name": None},
                parties=_party("시험손님오늘담당없음", None))
    board.order("시험손님오늘메모", TODAY, "15:30", columns={"notes": "주차는 지하 2층"},
                notes={"address_note": "뒷문으로", "phone_note": "문자 먼저", "measurement_note": "천장 높이 보기"},
                naver={"shipping_memo": "벨 누르지 말기"})
    mark = {"at": f"{TODAY}T10:00:00+09:00", "by_user_id": 1, "by_name": SALES}
    board.order("시험손님오늘다녀옴", TODAY, "08:00", measurement_visits={TODAY: mark})
    board.order("시험손님오늘전화없음", TODAY, "16:00", columns={"phone": ""},
                parties=_party("시험손님오늘전화없음", phone=""))
    two = [{"uid": "a", "product_name": "붙박이장"}, {"uid": "b", "product_name": "신발장"}]
    board.order("시험손님오늘물건둘", TODAY, "17:00", items=two)


def seed_other_days(board: Board) -> None:
    """지난날 · 내일 · 새해와, 날짜가 둘인 집."""
    board.order("시험손님어제", YESTERDAY, "10:00")
    board.order("시험손님지난주", BEFORE, "10:00", stage="DRAWING")
    board.order("시험손님내일", TOMORROW, "13:00")
    board.order("시험손님오늘내일", f"{TODAY},{TOMORROW}", "10:30")
    board.order("시험손님새해", NEW_YEAR, "09:00")
    board.order("시험손님새해다음날", NEW_YEAR_NEXT, "09:00")
    board.order("시험손님석달뒤", "2027-03-20", "09:00")


def seed_kinds(board: Board) -> None:
    """단계와 주문 종류 — 도면으로 넘어간 집, AS, 보류, 지방, 자가실측, 옛 주문, 지운 주문."""
    board.order("시험손님오늘도면", TODAY, "12:00", stage="DRAWING")
    board.order("시험손님오늘접수", TODAY, "12:30", stage="RECEIVED")
    board.order("시험손님오늘보류", TODAY, "13:00", stage="ON_HOLD")
    board.order("시험손님오늘완료", TODAY, "13:30", stage="COMPLETED")
    board.order("시험손님오늘에이에스", TODAY, "14:30", columns={"status": "AS_RECEIVED"})
    regional = {"is_regional": True, "address": "부산 해운대구 1"}
    board.order("시험손님오늘지방", TODAY, "15:00", columns=regional)
    board.order("시험손님오늘지방끝", TODAY, "15:10", columns={**regional, "measurement_completed": True})
    board.order("시험손님오늘자가", TODAY, "16:30", columns={"is_self_measurement": True})
    board.order("시험손님오늘자가표시없음", TODAY, "16:40", columns={"status": "SELF_MEASUREMENT"})
    board.order("시험손님오늘옛주문", TODAY, "17:30", columns={"is_erp_order": False, "erp_stage_code": None})
    board.order("시험손님오늘삭제", TODAY, "18:00", columns={"status": "DELETED", "deleted_at": datetime(2026, 12, 1)})


def seed_undated(board: Board) -> None:
    """실측 날짜가 없는 집 — 비었거나, 글로 적었거나, 이미 다음 단계인 것."""
    board.order("시험손님날짜없음", None)
    board.order("시험손님추후통보", "추후통보")
    board.order("시험손님날짜없음접수", None, stage="RECEIVED")
    board.order("시험손님날짜없음다른담당", None, columns={"manager_name": OTHER_MANAGER},
                parties=_party("시험손님날짜없음다른담당", OTHER_MANAGER))
    board.order("시험손님날짜없음도면", None, stage="DRAWING")
    board.order("시험손님날짜없음지방", None, columns={"is_regional": True, "address": "대구 달서구 1"})


def seed_partner(board: Board) -> None:
    """협력사 주문 — 오늘 것과 날짜 없는 것."""
    import models

    org = board.desk.db.query(models.PartnerOrg).filter_by(name=people.PARTNER_NAME).one()
    board.order("시험손님협력사오늘", TODAY, "10:10", columns={"partner_org_id": org.id})
    board.order("시험손님협력사날짜없음", None, columns={"partner_org_id": org.id})


def seed_deliveries(board: Board) -> None:
    """실측 가는 길에 함께 전할 AS 물건 — 아직인 것 둘과 전한 것 하나, 담당을 고를 이름 둘."""
    from foms.services.erp_shipment_settings import save_erp_shipment_settings
    from foms.services.orders.sales_delivery_link import mark_delivered, write_link

    save_erp_shipment_settings({"measurement_manager": [SALES, OTHER_MANAGER]})
    for name, house in (("시험손님전할것", "시험손님오늘오후"), ("시험손님전할것둘", "시험손님오늘물건둘"),
                        ("시험손님전한것", "시험손님오늘오후")):
        data = {"shipment": {"sales_delivery": True, "as_content": "상판 마감캡 6개"}}
        write_link(data, ref_order_id=board.desk.ids[house], ref_date=TODAY, ref_manager=SALES, actor_user_id=1, actor_name=SALES)
        if name == "시험손님전한것":
            mark_delivered(data, by=SALES)
        board.order(name, None, stage="AS", columns={"status": "AS_RECEIVED", "as_received_date": YESTERDAY}, **data)


def seed(ctx: Any) -> None:
    """계정을 채우고 갈래마다 주문을 만든다."""
    people.finish(ctx)
    desk = Desk(ctx)
    board = Board(desk)
    for part in (seed_today, seed_other_days, seed_kinds, seed_undated, seed_partner, seed_deliveries):
        part(board)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print("SEEDED measure " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
