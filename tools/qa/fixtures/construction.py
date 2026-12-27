"""시공 화면(`/erp/construction/dashboard`) · 시공 처리 · AS 기사 화면 비교용 준비물 — 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`시공손님시작` = 시공을 시작한 집). 시작 · 사진 · 완료 · 시공 불가 · 재시공 · AS 는 그날로
시계를 옮겨 놓고 저장 API 를 불러 만든다. 날짜는 비교 시각 2026-12-16 14:00(수요일)에 맞춰 골랐다.
주문 번호는 심는 차례로 매겨진다. 견줄 주소가 번호를 쓰므로 새 주문은 맨 뒤에 붙인다.
실행: python -m tools.qa.fixtures.construction --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import os
from typing import Any

from tools.qa.fixtures import completion, people, serve
from tools.qa.fixtures.completion import FIRST, SECOND, Desk
from tools.qa.fixtures.completion_as import AsDesk

LOGINS = people.LOGINS
#: 제품별로 나눠 시공하는 기능은 켜 둔다. 끈 쪽은 명령 앞에 `FOMS_ITEM_CONSTRUCTION_DONE_ENABLED=0` 을 붙인다.
ENV = {**completion.ENV, "FOMS_ITEM_CONSTRUCTION_DONE_ENABLED": os.environ.get("FOMS_ITEM_CONSTRUCTION_DONE_ENABLED", "1")}

TODAY = "2026-12-16"
INSTALLER, ENGINEER = LOGINS["installer"]["name"], LOGINS["as_installer"]["name"]
HELPER = "시험조수"  # 계정이 없는 시공자


def _place(desk: Desk, name: str, day: str | None, stage: str = "CONSTRUCTION", *, time: str = "오전",
           address: str = "서울 강남구 시험로 1", workers: tuple = (INSTALLER,), **more: Any) -> int:
    """시공일 줄까지 갖춘 주문 하나를 넣고 번호를 돌려준다."""
    shipment = {"construction_workers": list(workers), **more.pop("shipment", {})}
    columns = {"address": address, **more.pop("columns", {})}
    schedule = {"construction": {"date": day, "time": time}, "measurement": {"date": "2026-11-20", "time": "14:00"}}
    number = desk.order(name, day, stage, columns=columns, schedule=schedule, site={"address_full": address},
                        shipment=shipment, **more)
    _match_dates(desk, number)
    return number


def _match_dates(desk: Desk, number: int) -> None:
    """날짜로 찾는 표를 주문에 맞춘다."""
    import models
    from foms.services.order_date_sync import sync_order_dates

    sync_order_dates(desk.db.get(models.Order, number), desk.db)
    desk.db.commit()


def _split(first: str, second: str) -> list[dict]:
    """시공일이 다른 품목 둘."""
    return completion.split_items(first, second)


def seed_waiting(desk: Desk) -> None:
    """아직 시공하지 않은 집 — 날 · 시간 · 지역 · 시공자 · 단계."""
    _place(desk, "시공손님오전", TODAY, time="09:00", items=[
        {"uid": FIRST, "product_name": "붙박이장", "color": "백색", "spec_width": "3200", "spec_height": "2300"},
        {"uid": SECOND, "product_name": "화장대", "color": "회색"}], shipment={"site_notes": "주차는 지하 2층"})
    _place(desk, "시공손님오후", TODAY, time="14:00", address="경기 성남시 분당구 시험로 2", workers=(INSTALLER, HELPER))
    _place(desk, "시공손님남의집", TODAY, time="11:00", address="인천 서구 시험로 3", workers=(HELPER,))
    _place(desk, "시공손님기사없음", TODAY, time="", workers=())
    _place(desk, "시공손님내일", "2026-12-17", address="부산 해운대구 시험로 4")
    _place(desk, "시공손님급함", "2026-12-18", orderer={"name": "발주처"}, flags={"urgent": True, "urgent_reason": "입주일"})
    _place(desk, "시공손님다음주", "2026-12-22", workers=(ENGINEER,))
    _place(desk, "시공손님새해", "2027-01-01")
    _place(desk, "시공손님지난날", "2026-12-10")
    _place(desk, "시공손님날짜없음", None)
    _place(desk, "시공손님생산중", TODAY, "PRODUCTION", time="16:00")
    _place(desk, "시공손님생산내일", "2026-12-17", "PRODUCTION")
    _place(desk, "시공손님도면대기", "2026-12-21", "DRAWING")
    _place(desk, "시공손님옛주문", TODAY, columns={"is_erp_order": False})
    _place(desk, "시공손님지움", TODAY, columns={"deleted_at": "2026-12-09 10:00:00", "status": "DELETED"})
    _place(desk, "시공손님<b>글자</b>", TODAY, address='서울 "따옴표" & 1', items=[
        {"uid": FIRST, "product_name": "<i>장</i> & 'x'"}])
    for n in range(1, 56):  # 한 쪽에 보이는 50건을 넘긴다
        _place(desk, f"쪽손님{n:02}", f"2027-02-{1 + n % 28:02}", workers=(HELPER,))


def seed_partner(desk: Desk) -> None:
    """협력사 주문 — 우리 시공일이 있는 집과 희망일만 있는 집."""
    import models

    org = desk.db.query(models.PartnerOrg).filter_by(name=people.PARTNER_NAME).one()
    owned = {"partner_org_id": org.id}
    _place(desk, "협력손님시공일", TODAY, columns=owned, time="13:00")
    for name, day, stage in (("협력손님희망오늘", TODAY, "CONSTRUCTION"), ("협력손님희망내일", "2026-12-17", "PRODUCTION")):
        _place(desk, name, None, stage, columns=owned,
               partner_intake={"requested_construction": {"date": day, "time": "오후"}})


def _begin(desk: Desk, number: int, day: str = TODAY, hour: str = "10:00") -> str:
    """시공을 시작하고 시공 주소의 앞부분을 돌려준다."""
    base = f"/api/orders/{number}/construction"
    desk.post("installer", f"{day}T{hour}", f"{base}/start")
    return base


def _last_undo(desk: Desk, number: int) -> str:
    """맨 뒤에 한 시공 처리의 취소 번호."""
    import models

    desk.db.expire_all()
    return desk.db.get(models.Order, number).structured_data["construction"]["undo"][-1]["id"]


def _prove(desk: Desk, number: int, *kinds: str, day: str = TODAY) -> None:
    """사진 · 사인을 올려 증빙으로 묶는다."""
    for nth, kind in enumerate(kinds):
        name = f"signature_{number}_{nth}.png" if kind == "signature" else f"{kind}_{nth}.png"
        photo = desk.photo(number, "installer", f"{day}T10:1{nth}", name)
        desk.post("installer", f"{day}T10:3{nth}", f"/api/orders/{number}/construction/evidence",
                  {"kind": kind, "attachment_id": photo})


def seed_working(desk: Desk) -> None:
    """시작한 집 · 사진이나 사인이 모자란 집 · 끝낸 집."""
    _begin(desk, _place(desk, "시공손님시작", TODAY, time="10:00"))
    lone = _place(desk, "시공손님사진한장", TODAY, time="10:30")
    _begin(desk, lone)
    _prove(desk, lone, "before", "after")
    unsigned = _place(desk, "시공손님사인없음", TODAY, time="11:30")
    _begin(desk, unsigned)
    _prove(desk, unsigned, "after", "after")
    ready = _place(desk, "시공손님완료직전", TODAY, time="12:00")
    _begin(desk, ready)
    _prove(desk, ready, "after", "after", "signature")
    done = _place(desk, "시공손님오늘끝", TODAY, time="08:00")
    base = _begin(desk, done, hour="08:10")
    _prove(desk, done, "before", "after", "after", "signature")
    desk.post("installer", f"{TODAY}T11:00", f"{base}/complete", {"completion_note": "문 높이를 맞췄습니다"})
    old = _place(desk, "시공손님어제끝", "2026-12-15")
    desk.finish_visit(old, "2026-12-15")


def seed_failed(desk: Desk) -> None:
    """시공 불가 — 오늘 옮긴 집과 지난번에 못 한 집, 오늘 취소한 집."""
    for name, day, reason in (("시공손님불가오늘", TODAY, "site_issue"), ("시공손님불가전", "2026-12-14", "product_defect")):
        number = _place(desk, name, day)
        base = _begin(desk, number, day)
        desk.post("installer", f"{day}T12:00", f"{base}/fail", {
            "reason": reason, "detail": "엘리베이터를 못 씁니다", "reschedule_date": "2026-12-23"})
        _match_dates(desk, number)
    undone = _place(desk, "시공손님불가취소", TODAY)
    base = _begin(desk, undone)
    desk.post("installer", f"{TODAY}T12:10", f"{base}/fail", {"reason": "etc", "detail": "잘못 누름"})
    desk.post("installer", f"{TODAY}T12:20", f"{base}/undo", {"undo_id": _last_undo(desk, undone)})
    _match_dates(desk, undone)


def seed_split(desk: Desk) -> None:
    """제품마다 나눠 시공하는 집 — 첫날 · 둘째 날 · 생산 중에 먼저 가는 집 · 오늘 한쪽만 끝낸 집."""
    _place(desk, "나눔손님첫날", TODAY, items=_split(TODAY, "2026-12-20"))
    second = _place(desk, "나눔손님둘째날", "2026-12-14", items=_split("2026-12-14", TODAY))
    desk.finish_visit(second, "2026-12-14", done_item_uids=[FIRST])
    _match_dates(desk, second)
    _place(desk, "나눔손님생산중", TODAY, "PRODUCTION", items=_split(TODAY, "2026-12-28"))
    half = _place(desk, "나눔손님오늘반", TODAY, items=_split(TODAY, "2026-12-29"))
    base = _begin(desk, half)
    _prove(desk, half, "after", "after", "signature")
    desk.post("installer", f"{TODAY}T12:30", f"{base}/complete", {"done_item_uids": [FIRST]})
    _match_dates(desk, half)


def seed_remake(desk: Desk) -> None:
    """재시공 — 접수만 한 집과 오늘 다시 가는 집."""
    for name, day in (("다시손님접수", TODAY), ("다시손님방문", "2026-12-07")):
        number = _place(desk, name, day, items=_split(day, day))
        _begin(desk, number, day)
        photo = desk.photo(number, "installer", f"{day}T10:30", "bad_1.png")
        desk.post("installer", f"{day}T11:00", f"/api/orders/{number}/remake", {
            "item_refs": [SECOND], "reason": "make", "rest_installed": False, "note": "문짝이 휘었습니다", "photo_ids": [photo]})
    url = f"/api/orders/{number}/remake"
    desk.post("admin", "2026-12-08T14:00", f"{url}/decide", {"route": "factory", "decided_reason": "make"})
    for minute, step in enumerate(("start", "done")):
        desk.post("admin", f"2026-12-09T15:0{minute}", f"{url}/make", {"step": step})
    desk.post("admin", "2026-12-09T16:00", f"{url}/visit", {"date": TODAY, "time": "오후", "workers": [INSTALLER]})
    _match_dates(desk, number)


def seed_as(desk: Desk) -> None:
    """AS — 시공팀 · AS 담당 기사 · 다른 기사 · 방문일 없음 · 미결 · 오늘 끝낸 건 · 어제 끝낸 건."""
    work = AsDesk(desk)
    for name, visit, workers in (
            ("에이손님내것", TODAY, (INSTALLER,)), ("에이손님담당", TODAY, (ENGINEER,)), ("에이손님둘이", TODAY, (ENGINEER, INSTALLER)),
            ("에이손님남의것", TODAY, (HELPER,)), ("에이손님내일", "2026-12-17", (INSTALLER, ENGINEER)),
            ("에이손님지난주", "2026-12-09", (ENGINEER,)), ("에이손님다음주", "2026-12-23", (ENGINEER,))):
        work.opened(name, "2026-12-08", visit, workers=workers)
    undated = _place(desk, "에이손님날짜없음", "2026-10-05", "COMPLETED")
    work.receive(undated, "2026-12-08")
    again = work.opened("에이손님미결", "2026-12-05", "2026-12-14", text="서랍이 걸립니다")
    work.judge(again, "2026-12-14T15:00", "unresolved", "레일이 필요합니다")
    work.post(again, "admin", "2026-12-15T10:00", "schedule", visit_date=TODAY)
    for name, who, worker in (("에이손님오늘끝", "installer", INSTALLER), ("에이손님담당오늘끝", "as_installer", ENGINEER)):
        number = work.opened(name, "2026-12-08", TODAY, workers=(worker,))
        work.post(number, who, f"{TODAY}T11:00", "installer-done", note="경첩을 바꿨습니다")
        desk.photo(number, who, f"{TODAY}T11:05", "as_done.png", category="as")
    old = work.opened("에이손님어제끝", "2026-12-08", "2026-12-15", workers=(INSTALLER,))
    work.post(old, "installer", "2026-12-15T15:00", "installer-done", note="손잡이를 바꿨습니다")
    solved = work.opened("에이손님완결", "2026-12-08", TODAY)
    work.judge(solved, f"{TODAY}T12:00", "resolved", "경첩 교체")
    for name in list(desk.ids):
        if name.startswith("에이손님"):
            _match_dates(desk, desk.ids[name])


def seed_pictures(desk: Desk) -> None:
    """도면과 실측 사진이 붙은 집."""
    number = desk.ids["시공손님오전"]
    for nth, category in enumerate(("drawing", "drawing", "measurement")):
        desk.photo(number, "admin", f"2026-12-11T10:0{nth}", f"{category}_{nth}.png", category=category)


def seed_one_photo_done(desk: Desk) -> None:
    """관리자가 사진 한 장만으로 끝낸 집. 다시 올릴 때 지울 옛 사진이 하나라 요청 차례가 늘 같다."""
    done = _place(desk, "시공손님한장끝", TODAY, time="09:00")
    base = _begin(desk, done, hour="09:10")
    _prove(desk, done, "after")
    desk.post("admin", f"{TODAY}T11:30", f"{base}/complete", {"admin_override": True, "override_reason": "나머지 사진은 나중에"})


def seed_workers(desk: Desk) -> None:
    """출고 설정의 시공자 명단 — 하루에 갈 수 있는 집 수와 쉬는 날."""
    import models
    from foms.services.erp_shipment_settings import ERP_SHIPMENT_SETTINGS_KEY

    crew = [{"name": INSTALLER, "capacity": 3, "off_dates": ["2026-12-19"]},
            {"name": ENGINEER, "capacity": 2, "off_dates": [TODAY]}, {"name": HELPER, "capacity": 1, "off_dates": []}]
    desk.db.add(models.SystemSetting(setting_key=ERP_SHIPMENT_SETTINGS_KEY, version=3, setting_value={"construction_workers": crew}))
    desk.db.commit()


def seed(ctx: Any) -> None:
    """계정을 채우고 시공 화면의 갈래마다 주문을 만든다."""
    people.finish(ctx)
    completion._use_temp_uploads()
    completion._match_postgres_indexes(ctx.db_session)
    desk = Desk(ctx)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    os.environ["FOMS_REMAKE_ENABLED"] = os.environ["FOMS_ITEM_CONSTRUCTION_DONE_ENABLED"] = "1"  # 끈 쪽을 볼 때도 자료는 같게 만든다
    with completion._numbered_uuids():
        for part in (seed_workers, seed_waiting, seed_partner, seed_working, seed_failed, seed_split, seed_remake, seed_as, seed_pictures,
                     seed_one_photo_done):
            part(desk)
    os.environ.update({name: ENV[name] for name in ("FOMS_REMAKE_ENABLED", "FOMS_ITEM_CONSTRUCTION_DONE_ENABLED")})
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    print("SEEDED construction " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
