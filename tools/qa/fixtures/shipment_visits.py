"""출고 준비물의 AS 방문 · 재시공 · 협력사 희망일. 손님 이름이 곧 그 주문으로 살펴볼 갈래다.

모두 DB 에 바로 넣는다. 추천에 쓰는 자리(위도 · 경도)도 미리 적어 두어 주소를 바깥에 묻지 않는다.
"""
from __future__ import annotations

from datetime import date, datetime
from typing import Any

from tools.qa.fixtures.completion import SECOND, Desk
from tools.qa.fixtures.shipment_orders import (
    ENGINEER, HELPER, INSTALLER, SECOND_INSTALLER, TODAY, TOMORROW, build, two_items, workers,
)

NEAR, NEAR_TOO, FAR = (37.5010, 127.0010), (37.5100, 127.0100), (35.1500, 129.0500)
BASE = (37.5000, 127.0000)


def spot(where: tuple[float, float]) -> dict[str, Any]:
    """이미 찾아 둔 주소 자리."""
    return {"lat": where[0], "lng": where[1], "geocode_status": "success"}


def _cycle(number: str, visit: str, done: bool, text: str) -> dict[str, Any]:
    """AS 회차 하나: 접수하고, 방문일이 있으면 잡고, 끝났으면 끝낸다."""
    steps = [("AS_REGISTER", "NONE", "RECEIVED", {})]
    if visit:
        steps.append(("AS_SCHEDULE", "RECEIVED", "SCHEDULED", {"visit_date": visit, "visit_time": "14:00"}))
    if done:
        steps.append(("AS_COMPLETE", "SCHEDULED", "COMPLETED", {"completed_date": TODAY}))
    turns = [{"seq": n, "command": command, "from": before, "to": after, "payload": payload, "actor_id": 1,
              "at": f"2026-12-10T0{n}:00:00"} for n, (command, before, after, payload) in enumerate(steps, 1)]
    return {"cycle_id": number, "opened_at": "2026-12-10T01:00:00", "opened_by": 1, "opened_by_name": "시험상담장",
            "initial_content": text, "initial_shipping_date": "", "received_date": "2026-12-10", "recurrence": False,
            "classification": {}, "transitions": turns}


def service(desk: Desk, name: str, visit: str = "", where: tuple[float, float] | None = NEAR, *,
            done: bool = False, text: str = "문이 처집니다", **shipment: Any) -> int:
    """2026-10-05 에 시공한 집의 AS. `visit` 이 비면 아직 방문일을 안 잡은 것이다."""
    number, status = f"qa-cycle-{len(desk.ids) + 1}", "AS_COMPLETED" if done else "AS_RECEIVED"
    schedule: dict[str, Any] = {"construction": {"date": "2026-10-05", "time": "오전"}}
    if visit:
        schedule["as_visit"] = {"date": visit, "time": "14:00"}
    log = [{"ts": "2026-12-10T10:00:00", "type": "reception", "text": text, "cycle_id": number},
           {"ts": "2026-12-11T10:00:00", "type": "material", "text": "경첩 두 개", "cycle_id": number}]
    columns = {"as_received_date": "2026-12-10", **(spot(where) if where else {})}
    if done:
        columns["as_completed_date"] = TODAY
    crew = {**workers(ENGINEER), "as_content": text, "as_log": log, **shipment}
    return desk.order(name, "2026-10-05", status, columns=columns, schedule=schedule, shipment=crew,
                      as_lifecycle={"current_cycle_id": number, "cycles": [_cycle(number, visit, done, text)]})


def seed_services(desk: Desk) -> None:
    """오늘 가는 AS 와, 오늘 시공 옆에서 함께 갈 만한 AS."""
    build(desk, "시험손님추천기준", columns=spot(BASE), shipment=workers(SECOND_INSTALLER))
    service(desk, "시험손님에이오늘", TODAY, as_seq={"date": TODAY, "n": 1})
    service(desk, "시험손님에이본시공", TODAY, NEAR_TOO, main_installers=[INSTALLER, HELPER],
            main_installers_until="2026-12-10",
            as_note={"text": "초인종을 누르지 마세요", "cycle_id": f"qa-cycle-{len(desk.ids) + 1}"})
    service(desk, "시험손님에이완료", TODAY, done=True)
    service(desk, "시험손님에이가까움")
    service(desk, "시험손님에이또가까움", "", NEAR_TOO, text="서랍이 안 닫힙니다")
    service(desk, "시험손님에이멂", "", FAR)
    service(desk, "시험손님에이날잡힘", TOMORROW)
    build(desk, "시험손님날없음", None)


def _redo(status: str, visit: dict[str, Any] | None = None) -> dict[str, Any]:
    """재시공 한 회차."""
    cycle = {"cycle_id": f"qa-remake-{status.lower()}", "no": 1, "status": status, "reason": "make",
             "decided_reason": "make", "opened_at": "2026-12-14T02:00:00", "opened_by": INSTALLER, "note": "문짝이 휘었습니다",
             "items": [{"uid": SECOND, "ref": SECOND, "name": "화장대"}], "first_installers": {"workers": [INSTALLER]}}
    if visit:
        cycle["visit"] = visit
    return {"current_cycle_id": cycle["cycle_id"], "cycles": [cycle]}


def seed_remakes(desk: Desk) -> None:
    """재시공: 막 접수 · 공장에서 만드는 중 · 다 만들어 오늘과 내일 다시 가는 집."""
    for name, status, day in (("시험손님재시공접수", "RECEIVED", ""), ("시험손님재시공공장", "MAKING", ""),
                              ("시험손님재시공오늘", "MADE", TODAY), ("시험손님재시공내일", "MADE", TOMORROW)):
        visit = {"date": day, "time": "오후", "workers": [HELPER]} if day else None
        build(desk, name, "2026-12-14", items=two_items(), remake=_redo(status, visit), columns={"remake_status": status})


def _wish(desk: Desk, name: str, org: int, day: str, time: str = "오전", **more: Any) -> int:
    """협력사가 희망일만 적은 주문. 우리 시공일은 아직 없다."""
    wish = {"date": day, "time": time}
    more.setdefault("partner_intake", {"requested_construction": wish})
    return build(desk, name, None, "PRODUCTION", time="", shipment=workers(), columns={"partner_org_id": org}, **more)


def _record_decision(desk: Desk, order_id: int, day: str) -> None:
    """희망일을 받아 시공일로 정한 기록."""
    import models

    where = "schedule.construction.date"
    desk.db.add(models.OrderFieldChange(
        change_set_id="qa-change-set-1", order_id=order_id, path=where, path_template=where, op="set", before_value=None,
        after_value=day, actor_user_id=desk.users["shipper"][0], created_at=datetime(2026, 12, 15, 3, 0)))


def seed_partner(desk: Desk) -> None:
    """협력사 희망일: 가까운 날 · 2주 안 · 먼 날 · 날짜 없음 · 이미 정함 · 입금을 기다림."""
    import models

    org = desk.db.query(models.PartnerOrg).order_by(models.PartnerOrg.id).first().id
    for name, day in (("시험협력손님내일", TOMORROW), ("시험협력손님성탄", "2026-12-24"),
                      ("시험협력손님먼날", "2027-01-20"), ("시험협력손님날없음", ""), ("시험협력손님오늘", TODAY)):
        _wish(desk, name, org, day)
    unpaid = _wish(desk, "시험협력손님입금전", org, "2026-12-18", "10:30")
    decided = build(desk, "시험협력손님정함", "2026-12-19", "PRODUCTION", columns={"partner_org_id": org}, items=two_items(),
                    partner_intake={"requested_construction": {"date": "2026-12-19", "time": "오전"}})
    _record_decision(desk, decided, "2026-12-19")
    desk.db.add(models.PartnerStatement(partner_org_id=org, order_id=unpaid, doc_no="QA-0001", status="ISSUED",
                                        statement_date=date(2026, 12, 10), total=1_100_000, supply=1_000_000, vat=100_000,
                                        issued_at=datetime(2026, 12, 10, 1, 0), issued_by=desk.users["admin"][0]))
    desk.db.commit()


def seed(desk: Desk) -> None:
    """방문 자료를 갈래마다 하나씩 넣는다."""
    for part in (seed_services, seed_remakes, seed_partner):
        part(desk)


