"""현황판에 쓰는 준비물: 달력 · 오늘 할 일 · 위험 신호 · 날씨 · 시공팀. `board.py` 가 이력 · 검색 주문을 다 넣은 뒤에 부른다.

비교 시각 둘(2026-12-16 수요일 14시, 2027-01-01 0시 30분)에 모두 볼 것이 있게 날짜를 고른다.
주문 번호는 넣은 차례라, 새 주문은 맨 뒤 함수에 더한다.
"""
from __future__ import annotations

from collections.abc import Callable
from datetime import datetime
from typing import Any

#: 자정 앞뒤와 두 비교 시각의 오늘 · 내일.
DAYS = ("2026-12-16", "2026-12-17", "2026-12-31", "2027-01-01", "2027-01-02")
TIMES = ("오전", "오후", "종일", "", "10:30")
#: 달력 칸 색이 바뀌는 금액(만 원)의 바로 앞과 바로 그 값, 억 단위로 줄여 적는 값.
AMOUNTS = {"2026-12-05": 2499, "2026-12-06": 2500, "2026-12-07": 2999, "2026-12-08": 3000, "2026-12-09": 12345,
           "2027-01-05": 2499, "2027-01-06": 2500, "2027-01-07": 2999, "2027-01-08": 3000}
WEATHER = ("sun", "partly", "cloud", "drizzle", "rain", "heavy", "flurry", "snow")
INSTALLER, DRAWER = "시험시공", "시험도면"
#: 시공팀이 다 쉬는 날과, 자수를 다 쓴 날.
DAY_OFF, FULL_DAY = "2026-12-27", "2026-12-23"


def _when(measure: str | None = None, build: str | None = None, visit: str | None = None, time: str = "오전") -> dict[str, Any]:
    """실측 · 시공 · AS 방문 날짜 묶음."""
    days = {"measurement": measure, "construction": build, "as_visit": visit}
    return {kind: {"date": day, "time": time} for kind, day in days.items() if day}


def seed_visits(desk: Any) -> None:
    """오늘 · 내일 · 자정 앞뒤마다 실측, 시공, AS 방문을 하나씩."""
    for number, day in enumerate(DAYS):
        time = TIMES[number]
        desk.order(f"시험실측방문{day}", "MEASURE", schedule=_when(measure=day, time=time), columns={
            "measurement_date": day, "erp_measurement_date": day})
        desk.order(f"시험시공방문{day}", "CONSTRUCTION" if number % 2 else "PRODUCTION", day,
                   schedule=_when("2026-12-10", day, time=time), shipment={"construction_workers": [INSTALLER]})
        desk.order(f"시험수리방문{day}", "AS_RECEIVED", schedule=_when(visit=day, time=time),
                   shipment={"main_installers": [INSTALLER]})


def seed_amounts(desk: Any) -> None:
    """발주 · 영발을 보낸 주문. 날짜 칸의 금액과 이달 합계가 갈린다."""
    for day, amount in AMOUNTS.items():
        desk.order(f"시험금액{amount}만{day}", "PRODUCTION", day, items=[{"product_name": "큰 장", "price": amount * 10_000}],
                   channeltalk_push_drawing={"pushed": True})
    desk.order("시험영발만", "DRAWING", "2026-12-10", channeltalk_push={"pushed": True})
    desk.order("시험발주실패", "DRAWING", "2026-12-10", channeltalk_push_drawing={"pushed": False})
    desk.order("시험이틀시공", "PRODUCTION", "2026-12-21", schedule=_when(build="2026-12-21,2026-12-22"),
               items=[{"product_name": "큰 장", "price": 10_000_001}], channeltalk_push_drawing={"pushed": True})
    desk.order("시험달넘김시공", "PRODUCTION", "2026-12-31", schedule=_when(build="2026-12-31,2027-01-01"),
               items=[{"product_name": "큰 장", "price": 10_000_001}], channeltalk_push_drawing={"pushed": True})


def seed_risks(desk: Any) -> None:
    """위험 신호와 거르기마다 하나씩."""
    fresh = datetime(2026, 12, 16, 9, 0)
    for stage in ("DRAWING", "CONFIRM"):
        desk.order(f"시험도면방금{stage}", stage, "2026-12-30", at=fresh)
    desk.order("시험실측담당없음", "MEASURE", schedule=_when(measure="2026-12-17"), columns={
        "manager_name": None, "erp_measurement_date": "2026-12-17"},
               parties={"customer": {"name": "시험실측담당없음", "phone": "010-0000-0001"}})
    desk.order("시험급한집", "DRAWING", "2026-12-18", columns={"erp_urgent": True}, flags={"urgent": True, "urgent_reason": "이사 날"})
    desk.order("시험보류", "DRAWING", "2026-12-24", columns={"status": "ON_HOLD"}, calls=[
        {"at": "2026-12-14T10:00:00+09:00", "result": "answered"}, {"at": "2026-12-15T10:00:00+09:00", "result": "no_answer"}])
    desk.order("시험다시보기", "MEASURE", schedule=_when(measure="2026-12-18"), calls=[{"at": "2026-12-15T11:00:00+09:00", "result": "answered"}], columns={
        "status": "RECHECK", "erp_measurement_date": "2026-12-18"})
    for name, day in (("시험잔금오늘", "2026-12-16"), ("시험잔금새해", "2027-01-01")):
        desk.order(name, "CONSTRUCTION", day, payment={"deposit": 300_000}, totals={"deposit_amount": 300_000},
                   shipment={"construction_workers": [INSTALLER]})
    for stage in ("MEASURE", "CONFIRM"):
        desk.order(f"시험라홈{stage}", stage, "2026-12-29", parties={
            "customer": {"name": f"시험라홈{stage}", "phone": "010-0000-0002"}, "manager": {"name": "시험영업"},
            "orderer": {"name": "라홈"}})
    desk.order("시험자가실측", "MEASURE", schedule=_when(measure="2026-12-16"), columns={
        "erp_measurement_date": "2026-12-16", "is_self_measurement": True, "measurement_completed": True, "regional_sales_order_upload": True,
        "regional_blueprint_sent": True, "regional_order_upload": True})


def seed_owned(desk: Any) -> None:
    """맡은 사람으로 거르는 주문과 협력사가 바라는 시공일."""
    users = desk.users
    desk.order("시험도면담당", "DRAWING", "2026-12-28", assignments={
        "drawing_assignees": [{"id": users["drawing"].id, "name": DRAWER}], "drawing_assignee_user_ids": [users["drawing"].id]})
    desk.order("시험영업담당", "CONFIRM", "2026-12-28", assignments={"sales_assignee_user_ids": [users["sales"].id]})
    org = users["partner"].partner_org_id
    for day in ("2026-12-16", "2027-01-01"):
        desk.order(f"시험협력희망{day}", "DRAWING", schedule={}, columns={"partner_org_id": org},
                   partner_intake={"requested_construction": {"date": day, "time": "오후"}})
    desk.order("시험자수다쓴집", "PRODUCTION", FULL_DAY, items=[
        {"product_name": "아주 큰 장", "width": 30_000, "depth": 600, "height": 2300, "price": 1_000_000}],
        shipment={"construction_workers": [INSTALLER]})


def seed_settings(desk: Any) -> None:
    """시공팀, 두 주치 날씨, 쓰다 만 주문. 새해 첫 주에는 날씨가 없다."""
    import models

    workers = [{"name": INSTALLER, "capacity": 20, "off_dates": [DAY_OFF]},
               {"name": "시험기사", "capacity": 20, "off_dates": [DAY_OFF, "2026-12-24"]},
               {"name": "시험시공셋", "capacity": 25, "off_dates": [DAY_OFF, "2026-12-24", "2026-12-25"]}]
    days = {f"2026-12-{13 + number}": {
        "kind": WEATHER[number % 8], "t_max": 5 - number, "t_min": -number, "slots": [WEATHER[(number + n) % 8] for n in range(4)],
        "slot_detail": [{"k": WEATHER[(number + n) % 8], "lv": n % 4, "pop": 20 * n, "wind": 1.5 * n} for n in range(4)],
    } for number in range(14)}
    desk.add(models.SystemSetting(setting_key="erp_shipment_settings", setting_value={"construction_workers": workers}),
             models.SystemSetting(setting_key="seoul_daily_weather",
                                  setting_value={"updated_at": "2026-12-16T05:00:00+09:00", "days": days}))
    for key, login in (("시험초안하나", "sales"), ("시험초안둘", "sales")):
        desk.add(models.OrderDraft(user_id=desk.users[login].id, draft_key=key, step=2, payload={"customer_name": key},
                                   expires_at=datetime(2027, 1, 10)))


def seed_pictures(desk: Any) -> None:
    """현황판 첫 쪽의 첨부 단추로 열어 볼 사진 두 장."""
    import models

    order = desk.ids["시험이틀시공"]
    desk.add(*(models.OrderAttachment(
        order_id=order, filename=f"photo_{category}.png", file_type="image", category=category, file_size=100, item_index=0,
        storage_key=f"orders/{order}/photo_{category}.png", created_at=datetime(2026, 12, 3, 9)) for category in ("measurement", "drawing")))


PARTS: tuple[Callable, ...] = (seed_visits, seed_amounts, seed_risks, seed_owned, seed_settings, seed_pictures)
