"""출고 준비물의 시공 주문. 손님 이름이 곧 그 주문으로 살펴볼 갈래다. 이름 · 전화 · 주소는 모두 지어낸 것이다.

날짜는 비교 시각 2026-12-16(수요일) 14:00 에 맞췄다. 저장 API 를 부르지 않고 DB 에 바로 넣어 알림이 나가지 않는다.
주문의 날짜 줄은 저장할 때 저절로 생긴다.
"""
from __future__ import annotations

from datetime import datetime
from typing import Any

from tools.qa.fixtures import people
from tools.qa.fixtures.completion import FIRST, SECOND, Desk, item_uid

TODAY, TOMORROW, NEXT_WEEK = "2026-12-16", "2026-12-17", "2026-12-22"
INSTALLER, ENGINEER = people.LOGINS["installer"]["name"], people.LOGINS["as_installer"]["name"]
HELPER, SECOND_INSTALLER = "시험조수", "시험둘째"  # 계정이 없는 시공자
PARTNER_CREW, OUTSOURCE_CREW = "시험협력시공", "시험외주시공"
FREELANCER = people.LOGINS["freelancer"]["name"]
THIRD = item_uid(3)


def item(uid: str, name: str, width: int = 0, **more: Any) -> dict[str, Any]:
    """품목 한 줄. `width` 는 밀리미터다."""
    size = {"spec_width": width, "spec_height": 2300, "spec_depth": 600} if width else {}
    return {"uid": uid, "product_name": name, "color": "화이트", **size, **more}


def two_items(**second: Any) -> list[dict[str, Any]]:
    """붙박이장과 화장대. `second` 는 화장대에만 붙는 칸이다."""
    return [item(FIRST, "붙박이장", 3000), item(SECOND, "화장대", 2400, **second)]


def workers(*names: str, **more: Any) -> dict[str, Any]:
    """출고 칸. 시공자 이름과 그 밖의 값을 함께 적는다."""
    return {"construction_workers": list(names), **more}


def build(desk: Desk, name: str, day: str | None = TODAY, stage: str = "CONSTRUCTION", *,
          time: str = "오전", **more: Any) -> int:
    """시공 주문 하나. 시간은 일정과 출고 칸에 함께 적는다."""
    more.setdefault("schedule", {"construction": {"date": day, "time": time}})
    more["shipment"] = {"construction_time": time, **more.get("shipment", workers(INSTALLER))}
    return desk.order(name, day, stage, **more)


def seed_crews(desk: Desk) -> None:
    """시공자 갈래: 혼자 · 품목마다 다름 · 없음 · 별도 시공 · 섞임."""
    build(desk, "시험손님두품목", items=two_items(), shipment=workers(INSTALLER, site_extra=["엘리베이터 없음"]))
    build(desk, "시험손님품목별", items=two_items(), time="오후", shipment=workers(
        INSTALLER, ENGINEER, item_workers={FIRST: [INSTALLER], SECOND: [ENGINEER, HELPER]}))
    build(desk, "시험손님시공자없음", items=two_items(), shipment=workers())
    build(desk, "시험손님협력시공", shipment=workers(PARTNER_CREW))
    build(desk, "시험손님외주시공", time="종일", shipment=workers(OUTSOURCE_CREW))
    build(desk, "시험손님섞임", items=two_items(), shipment=workers(
        INSTALLER, PARTNER_CREW, item_workers={FIRST: [INSTALLER], SECOND: [PARTNER_CREW]}, separate_items=[SECOND]))
    build(desk, "시험손님지방상차", "2026-12-18", columns={"is_regional": True, "shipping_scheduled_date": TODAY})
    build(desk, "시험손님지방지남", TOMORROW, columns={"is_regional": True, "shipping_scheduled_date": "2026-12-15"})


def seed_loads(desk: Desk) -> None:
    """상차지 갈래: 한 품목을 두 차에 나눔 · 두 공장 · 고른 뒤 바뀜."""
    build(desk, "시험손님상차나눔", items=two_items(), shipment=workers(INSTALLER, item_load={FIRST: 12, SECOND: 2}))
    build(desk, "시험손님상차바뀜", items=two_items(), time="10:30", shipment=workers(
        ENGINEER, item_load={FIRST: 1, SECOND: 2},
        load_changed={"at": "2026-12-16T09:00:00+09:00", "by": "시험출고", "items": [SECOND]}))


def seed_days(desk: Desk) -> None:
    """시공일 갈래: 품목마다 다른 날 · 앞뒤 날 · 취소한 품목 · 지운 주문."""
    split = [item(FIRST, "붙박이장", 3000, construction_date=TODAY),
             item(SECOND, "화장대", 2400, construction_date=NEXT_WEEK, construction_time="오후")]
    build(desk, "시험손님날나눔", items=split, shipment=workers(INSTALLER, item_workers={SECOND: [HELPER]}))
    build(desk, "시험손님취소품목", items=two_items(cancel={"reason": "손님 변심"}))
    build(desk, "시험손님어제", "2026-12-15", "CS", shipment=workers(
        INSTALLER, packing={"departed_at": "2026-12-15T08:30:00+09:00"}))
    build(desk, "시험손님내일", TOMORROW, shipment=workers(INSTALLER, ENGINEER))
    build(desk, "시험손님다음주", NEXT_WEEK, shipment=workers(SECOND_INSTALLER))
    build(desk, "시험손님지운주문", columns={"status": "DELETED", "deleted_at": "2026-12-15 10:00:00"})


def seed_readiness(desk: Desk) -> None:
    """잔금과 준비 표시. 도면 중 · 제작 중 · 출발한 집, 잔금을 받은 집과 안 받은 집."""
    money = {"total_amount": 3_000_000, "deposit": 1_000_000, "balance": 2_000_000}
    build(desk, "시험손님도면늦음", stage="DRAWING")
    build(desk, "시험손님제작중", stage="PRODUCTION", payment={**money, "balance_confirmed": False})
    build(desk, "시험손님잔금받음", payment={**money, "balance_confirmed": True})
    build(desk, "시험손님출발함", shipment=workers(
        SECOND_INSTALLER, packing={"departed_at": "2026-12-16T08:10:00+09:00"}))
    build(desk, "시험손님끝남", stage="COMPLETED", shipment=workers(SECOND_INSTALLER))
    build(desk, "시험손님프리담당", parties={"customer": {"name": "시험손님프리담당", "phone": "010-0000-0001"},
                                    "manager": {"name": FREELANCER}}, columns={"manager_name": FREELANCER})


def _event(desk: Desk, name: str, kind: str, payload: dict, moment: str, who: str = "admin") -> None:
    """주문 기록 한 줄. `moment` 는 세계 표준시다."""
    import models

    desk.db.add(models.OrderEvent(order_id=desk.ids[name], event_type=kind, payload=payload,
                                  created_by_user_id=desk.users[who][0], created_at=datetime.fromisoformat(moment)))


def seed_alerts(desk: Desk) -> None:
    """시공일이 바뀐 기록: 새 알림 여섯 · 이미 확인한 것 · 옛 날짜 꼴 · 처음 잡은 날(알림이 아님)."""
    moved = "CONSTRUCTION_DATE_CHANGED"
    for number, name in enumerate(("시험손님두품목", "시험손님품목별", "시험손님섞임", "시험손님내일", "시험손님상차나눔")):
        day = TOMORROW if name == "시험손님내일" else TODAY
        _event(desk, name, moved, {"from": "2026-12-14", "to": day}, f"2026-12-16T0{number}:10:00")
    _event(desk, "시험손님취소품목", moved, {"from": TODAY, "to": "2026/12/16,2026/12/22"}, "2026-12-15T05:00:00")
    _event(desk, "시험손님지운주문", moved, {"from": TODAY, "to": TOMORROW}, "2026-12-15T06:00:00")
    _event(desk, "시험손님잔금받음", moved, {"from": "", "to": TODAY}, "2026-12-15T07:00:00")
    _event(desk, "시험손님날나눔", moved, {"from": "2026-12-20", "to": TODAY}, "2026-12-15T01:00:00")
    _event(desk, "시험손님날나눔", "SHIPMENT_CHANGE_ACK", {}, "2026-12-15T02:00:00")
    desk.db.commit()


def seed_drawings(desk: Desk) -> None:
    """도면 그림이 붙은 주문. 옆 창의 도면 칸이 보여 준다."""
    import models

    for number in (1, 2):
        key = f"orders/drawings/qa_{number}.png"
        desk.db.add(models.OrderAttachment(
            order_id=desk.ids["시험손님두품목"], filename=f"도면{number}.png", file_type="image", category="drawing",
            item_index=number - 1, file_size=100, storage_key=key, created_at=datetime(2026, 12, 10, 10, number)))
    desk.db.commit()


def seed_busy_day(desk: Desk) -> None:
    """쉬는 날을 신청한 날에 이미 잡힌 시공. 번호가 밀리지 않게 늘 맨 뒤에 넣는다."""
    build(desk, "시험손님쉬는날겹침", "2026-12-28", shipment=workers(ENGINEER))


def seed(desk: Desk) -> None:
    """시공 주문을 갈래마다 하나씩 넣는다."""
    for part in (seed_crews, seed_loads, seed_days, seed_readiness, seed_alerts, seed_drawings):
        part(desk)
