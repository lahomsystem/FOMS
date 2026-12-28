"""완료 화면 준비물의 AS 자료 — `completion.py` 가 부른다. 손님 이름이 곧 붙잡는 갈래다.

접수 · 일정 · 판정 · 완료는 저장 API 로 만들고, 지금은 만들 수 없는 옛 꼴만 구조화 자료에 바로 적는다.
"""
from __future__ import annotations

import json
import os
from datetime import datetime
from typing import Any

from tools.qa.fixtures import people
from tools.qa.leaving import WHOLE_RECORDS_ENV

INSTALLER = people.LOGINS["installer"]["name"]
ENGINEER, SALES = people.LOGINS["as_installer"]["name"], people.LOGINS["sales"]["name"]
HELPER = "시험조수"  # 계정이 없는 기사


class AsDesk:
    """AS 저장 API 를 부르는 도우미. `desk` 는 `completion.Desk` 다."""

    def __init__(self, desk: Any) -> None:
        self.desk = desk

    def post(self, number: int, who: str, moment: str, action: str, **body: Any) -> dict:
        """`/as/<action>` 을 부르고 응답을 돌려준다."""
        return self.desk.post(who, moment, f"/api/orders/{number}/as/{action}", body)

    def receive(self, number: int, day: str, visit: str = "", workers: tuple = (ENGINEER,), text: str = "문이 처집니다") -> None:
        """`day` 아침에 접수하고, `visit` 이 있으면 방문일을 잡는다."""
        self.post(number, "admin", f"{day}T09:00", "register", as_content=text, as_worker_names=list(workers))
        if visit:
            self.post(number, "admin", f"{day}T09:30", "schedule", visit_date=visit)

    def opened(self, name: str, day: str, visit: str = "", built: str = "2026-10-05", **more: Any) -> int:
        """`built` 에 시공한 집을 만들어 `day` 에 AS 를 접수하고 주문 번호를 돌려준다."""
        number = self.desk.order(name, built)
        self.receive(number, day, visit or day, **more)
        return number

    def judge(self, number: int, moment: str, verdict: str, text: str = "") -> str:
        """AS 기사가 완결(resolved) · 미결(unresolved)을 정하고 기사 기록 번호를 돌려준다."""
        return self.post(number, "as_installer", moment, "installer-verdict", verdict=verdict, text=text)["data"]["log_id"]

    def finished_date(self, number: int, moment: str, day: str) -> None:
        """사무실이 완료일 칸만 적어 AS 를 끝낸다. 기사 기록은 남지 않는다."""
        self.desk.post("admin", moment, "/api/update_order_field",
                       {"order_id": number, "field": "as_completed_date", "value": day})


def seed_visits(work: AsDesk) -> None:
    """방문 한 번이 한 줄 — 기사 판정 · 사무실 판정 · 판정 없는 완료."""
    done = work.opened("시험손님에이완결", "2026-12-08", "2026-12-10")
    log = work.judge(done, "2026-12-10T15:20", "resolved", "경첩을 바꿨습니다")
    for minute, who in enumerate(("as_installer", "installer", "cs_manager")):  # 올린 사람이 시공팀 · 사무실
        work.desk.photo(done, who, f"2026-12-10T15:3{minute}", f"as_{minute}.png", category="as", as_log_id=log)
    twice = work.opened("시험손님에이미결", "2026-11-28", "2026-12-01")
    work.judge(twice, "2026-12-01T00:10", "unresolved", "부품이 모자랍니다")  # 우리 시각으로는 1일, 세계 표준시로는 30일
    work.post(twice, "admin", "2026-12-02T10:00", "schedule", visit_date="2026-12-14")
    work.judge(twice, "2026-12-14T16:00", "resolved")
    old = work.opened("시험손님에이옛날", "2026-10-20", "2026-10-22")  # 최근 30일 밖
    work.judge(old, "2026-10-22T11:00", "resolved", "손잡이 교체")
    helper = work.opened("시험손님에이남", "2026-12-07", "2026-12-09", workers=(HELPER,))  # 다른 기사가 간 집
    work.post(helper, "admin", "2026-12-09T18:00", "verdict", verdict="unresolved", text="자재를 기다립니다")
    empty = work.opened("시험손님에이기사없음", "2026-12-07", "2026-12-08", workers=())
    work.post(empty, "admin", "2026-12-08T18:00", "verdict", verdict="resolved")
    noted = work.opened("시험손님에이처리", "2026-12-09", "2026-12-11")
    work.post(noted, "as_installer", "2026-12-11T14:00", "installer-done", note="문 높이를 맞췄습니다")
    wrong = work.opened("시험손님에이지움", "2026-12-09", "2026-12-12")
    log = work.judge(wrong, "2026-12-12T14:00", "unresolved", "다시 가야 합니다")
    gone = work.desk.photo(wrong, "as_installer", "2026-12-12T14:10", "as_gone.png", category="as", as_log_id=log)
    _remove_photo(work.desk, gone)


def _remove_photo(desk: Any, number: int) -> None:
    """사진을 지운 것으로 표시한다."""
    import models

    desk.db.get(models.OrderAttachment, number).deleted_at = datetime(2026, 12, 12, 6, 0)
    desk.db.commit()


def seed_cycles(work: AsDesk) -> None:
    """AS 를 여러 번 받은 집 — 지난 건의 기사와 내용, 완료일만 적어 끝낸 건."""
    again = work.opened("시험손님에이또", "2026-11-20", "2026-11-23", text="서랍이 안 닫힙니다")
    work.post(again, "as_installer", "2026-11-23T13:00", "installer-done", note="레일을 바꿨습니다")
    work.receive(again, "2026-12-15", "2026-12-18", workers=(HELPER,), text="문이 긁혔습니다")
    dated = work.opened("시험손님에이완료일", "2026-12-01", "2026-12-03", text="선반이 휘었습니다")
    work.finished_date(dated, "2026-12-04T10:00", "2026-12-03")
    work.receive(dated, "2026-12-14", "2026-12-17", text="다시 휘었습니다")
    mixed = work.opened("시험손님에이미결뒤", "2026-12-01", "2026-12-02")
    work.judge(mixed, "2026-12-02T15:00", "unresolved", "부품 주문")
    work.finished_date(mixed, "2026-12-06T10:00", "2026-12-06")
    work.receive(mixed, "2026-12-12", "2026-12-19")
    last = work.opened("시험손님에이끝", "2026-12-04", "2026-12-06")  # 마지막 건은 주문 줄이 대신 보인다
    work.finished_date(last, "2026-12-07T10:00", "2026-12-07")
    skipped = work.opened("시험손님에이종료", "2026-12-04", "2026-12-20")
    work.post(skipped, "admin", "2026-12-05T10:00", "close-no-visit", reason="전화로 해결")
    work.receive(skipped, "2026-12-13", "2026-12-21")
    undone = work.opened("시험손님에이다시엶", "2026-12-04", "2026-12-05")
    work.post(undone, "as_installer", "2026-12-05T15:00", "installer-done", note="끝")
    work.post(undone, "admin", "2026-12-06T09:00", "reopen", reason="또 처짐")
    work.opened("시험손님에이접수", "2026-10-10", built="2026-09-01")  # 시공한 지 오래됐어도 최근 목록에 남는다
    moving = work.opened("시험손님에이진행", "2026-12-15", "2026-12-16", built="2026-12-09")
    work.post(moving, "admin", "2026-12-16T09:30", "start", reason="방문", description="출발")


def _cycle(name: str, day: str, done: str = "", **more: Any) -> dict:
    """옛 AS 건 하나. `done` 이 있으면 그날 끝난 건이다."""
    steps = [{"to": "COMPLETED", "at": f"{done}T05:00:00"}] if done else []
    return {"cycle_id": name, "received_date": day, "completed_date": done or None, "transitions": steps, **more}


def _entry(number: int, kind: str, ts: Any, **more: Any) -> dict:
    """옛 AS 기록 한 줄."""
    return {"id": f"old-{number}", "type": kind, "ts": ts, "round": 1, "by": ENGINEER, "text": f"옛 기록 {number}", **more}


def seed_old_records(desk: Any) -> None:
    """지금은 만들어지지 않는 옛 꼴의 AS 기록."""
    def old(name: str, log: Any, cycles: Any = None, current: str = "", workers: Any = (ENGINEER,), stage: str = "AS_RECEIVED",
            **more: Any) -> int:
        shipment = {"construction_workers": list(workers), "as_log": log, "as_content": "<p>지금 <b>AS</b> 글</p>"}
        lifecycle = {"cycles": cycles, "current_cycle_id": current}
        return desk.order(name, "2026-10-05", stage, shipment=shipment, as_lifecycle=lifecycle, **more)

    photo_owner = old("시험손님옛기록", [
        _entry(1, "verdict", "2026-12-05T02:00:00", verdict="resolved", round="둘째", by_id="글"),
        _entry(2, "verdict", "2026-12-05T03:00:00", verdict="보류"),      # 모르는 판정
        _entry(3, "verdict", "글", verdict="unresolved"),                 # 못 읽는 시각
        _entry(4, "verdict", None, verdict="unresolved"),                 # 시각이 없다
        _entry(5, "completion", "2026-12-06T03:00:00", round=2, deleted=True),
        _entry(6, "completion", "2026-12-06T04:00:00", round=3, by="", text="", by_id=desk.users["installer"][0]),
        "글"])
    _photo_owners(desk, photo_owner)
    old("시험손님옛건", [
        _entry(11, "reception", "2026-11-20T01:00:00", cycle_id="c1", text="<p>첫 접수 글</p>"),
        _entry(12, "verdict", "2026-11-25T02:00:00", cycle_id="c1", verdict="resolved", by=ENGINEER),
        _entry(13, "reception", "2026-11-26T01:00:00", cycle_id="c2", text=""),
        _entry(14, "verdict", "2026-11-27T02:00:00", cycle_id="c2", verdict="unresolved"),
        _entry(15, "verdict", "2026-12-03T02:00:00", cycle_id="없는건", verdict="unresolved"),
    ], [_cycle("c1", "2026-11-20", "2026-11-25"), _cycle("c2", "2026-11-26", "2026-12-02", initial_content="둘째 접수 글"),
        _cycle("c3", "2026-12-01", "글"), _cycle("c4", "2026-12-04", "2026-12-05", no_visit={"reason": "전화"}), "글",
        _cycle("", "2026-12-05", "2026-12-06"), _cycle("c5", "2026-12-08")], "c5", workers=(ENGINEER, HELPER))
    old("시험손님옛건번호없음", [_entry(21, "completion", "2026-12-04T02:00:00")],  # 건 번호가 없으면 날짜로 가린다
        [_cycle("d1", "2026-12-01", "2026-12-04"), _cycle("d2", "2026-12-10")], "d2")
    old("시험손님기록글", json.dumps([_entry(31, "verdict", "2026-12-05T02:00:00", verdict="resolved")]))
    old("시험손님기록깨짐", "글", "글")
    old("시험손님에이영업", [_entry(41, "verdict", "2026-12-08T02:00:00", verdict="resolved", by=HELPER)],
        parties={"customer": {}, "manager": {"name": SALES}}, workers=())
    broken = "글" if os.environ.get(WHOLE_RECORDS_ENV) else "글<![a>"  # 글로 바꾸다 오류가 나는 기록
    old("시험손님에이시공", [_entry(51, "verdict", "2026-12-08T03:00:00", verdict="resolved", by=INSTALLER,
                                    text=broken)], workers=(INSTALLER,), stage="AS_COMPLETED")


def _photo_owners(desk: Any, number: int) -> None:
    """올린 사람을 적지 않은 AS 사진 — 묶인 기록을 쓴 사람으로 시공팀인지 가린다."""
    import models

    for minute, log in enumerate(("old-6", "old-1", "없는기록", None)):  # 시공팀이 씀 · 번호가 깨짐 · 기록 없음 · 안 묶임
        desk.db.add(models.OrderAttachment(
            order_id=number, filename=f"as_old_{minute}.png", file_type="image", category="as", as_log_id=log,
            storage_key=f"orders/{number}/as_old_{minute}.png", created_at=datetime(2026, 12, 6, 4, minute)))
    desk.db.commit()


def seed_as(desk: Any) -> None:
    """AS 갈래마다 주문 하나."""
    work = AsDesk(desk)
    seed_visits(work)
    seed_cycles(work)
    seed_old_records(desk)
