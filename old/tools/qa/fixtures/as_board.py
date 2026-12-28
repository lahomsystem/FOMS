"""AS 화면(`/erp/as`) 비교용 준비물 — 목록과 기록 창의 갈래마다 주문 하나.

손님 이름이 곧 붙잡는 갈래다(`홍길동지남` = 방문일이 지난 집). 접수 · 일정 · 비용 · 완료 · 취소 · 영업 택배는
그날로 시계를 옮겨 놓고 저장 API 를 불러 만들고, 여러 번 받은 집과 옛 꼴 기록은 `completion_as.py` 를 불러 쓴다.
날짜는 비교 시각의 날(`TODAY`)에서 며칠 앞뒤인지로 적는다.
실행: python -m tools.qa.fixtures.as_board --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import secrets
from datetime import date, timedelta
from itertools import count
from typing import Any
from unittest import mock

from tools.qa.fixtures import completion, completion_as, people, serve

LOGINS = people.LOGINS
ENV = completion.ENV

TODAY = date(2026, 12, 16)

ENGINEER, INSTALLER = completion_as.ENGINEER, completion_as.INSTALLER
SALES, FREELANCER = completion.SALES, completion.FREELANCER

#: 한 쪽(100건)을 넘기는 오래된 접수의 수.
CROWD = 105


def day(offset: int) -> str:
    """오늘에서 `offset` 일 떨어진 날."""
    return (TODAY + timedelta(days=offset)).isoformat()


class Board(completion_as.AsDesk):
    """AS 저장 API 에 칸 고치기 · 영업 택배를 더한 도우미."""

    def house(self, name: str, **more: Any) -> int:
        """시공을 마친 집 하나."""
        return self.desk.order(name, day(-60), **more)

    def take(self, name: str, received: int, visit: int | None = None, *, number: int | None = None, **body: Any) -> int:
        """`received` 일에 접수하고, `visit` 이 있으면 방문일을 잡는다. `body` 는 접수 내용에 더한다."""
        number = number or self.house(name)
        content = {"as_content": "문이 처집니다", "as_worker_names": [ENGINEER], **body}
        self.post(number, "admin", f"{day(received)}T09:00", "register", **content)
        if visit is not None:
            self.post(number, "admin", f"{day(received)}T09:30", "schedule", visit_date=day(visit), visit_time="10:00")
        return number

    def field(self, number: int, received: int, name: str, value: Any) -> None:
        """목록 칸 하나를 고친다."""
        self.desk.post("admin", f"{day(received)}T10:00", "/api/update_order_field",
                       {"order_id": number, "field": name, "value": value})

    def finish(self, number: int, end: int) -> None:
        """`end` 일에 방문을 시작하고 끝낸다."""
        self.post(number, "admin", f"{day(end)}T15:00", "start", reason="방문", description="도착")
        self.post(number, "admin", f"{day(end)}T16:00", "complete", note="경첩을 바꿨습니다")

    def tap(self, number: int, place: str, action: str, **body: Any) -> None:
        """단추 이름(`action`)을 함께 보내는 저장을 사흘 전에 부른다. `place` 는 주문 번호 뒤의 주소다."""
        self.desk.post("admin", f"{day(-3)}T11:00", f"/api/orders/{number}/{place}", {"action": action, **body})


def seed_crowd(board: Board) -> None:
    """목록을 두 쪽으로 넘기는 오래된 접수."""
    for number in range(CROWD):
        board.take(f"많은손님{number:03}", -45)


def seed_buckets(board: Board) -> None:
    """미완료 묶음 · 비용 갈래."""
    board.take("홍길동방문", -4, 3)
    board.take("홍길동오늘", -4, 0)
    board.take("홍길동지남", -9, -5)
    board.take("홍길동대기", -4, as_worker_names=[])
    board.field(board.take("홍길동미결", -8, -6), -5, "as_pending", True)
    board.field(board.take("홍길동가능", -3), -2, "as_visit_availability", {"days": "weekend", "time": "pm"})
    board.take("김철수유상", -4, 2, billing_type="paid")
    board.take("김철수확정", -4, 2, billing_type="paid", amount=50000)
    board.take("김철수무상", -4, 4, billing_type="free", installer_fault=True, recurrence=True)
    turned = board.take("김철수전환", -4, 5, billing_type="free")
    board.post(turned, "admin", f"{day(-3)}T10:00", "billing", type="paid", amount=30000, reason="손님이 떨어뜨림")
    board.take("김철수시공팀", -4, 1, as_worker_names=[INSTALLER])
    for name in ("이영희", "이영희"):  # 이름이 같은 두 손님 — 찾으면 한 집으로 바로 가지 않는다
        board.take(name, -4, 6)


def seed_ends(board: Board) -> None:
    """끝난 건과 취소한 건."""
    for name, end in (("이영희완료", -1), ("이영희지난완료", -20)):
        number = board.take(name, end - 5, end)
        board.finish(number, end)
    phone = board.take("이영희전화", -6)
    board.post(phone, "admin", f"{day(-5)}T10:00", "close-no-visit", reason="전화로 해결")
    first = board.take("이영희취소", -6)
    board.post(first, "admin", f"{day(-5)}T10:00", "cancel", reason="잘못 접수")
    second = board.take("이영희다시취소", -20, -18)
    board.finish(second, -18)
    board.take("", -6, number=second)
    board.post(second, "admin", f"{day(-5)}T10:00", "cancel", reason="손님이 거절")


def seed_records(board: Board) -> None:
    """기록 창 — 종류가 다른 기록 · 지운 기록 · 사진이 붙은 줄."""
    number = board.take("홍길동기록", -10, -7, drawing_request={"memo": "문짝 도면"})
    logs = {}
    for minute, kind in enumerate(("memo", "call", "material", "plan")):
        entry = board.post(number, "cs_manager", f"{day(-9)}T10:0{minute}", "log", type=kind, text=f"{kind} 기록입니다")
        logs[kind] = _log_id(entry)
    board.post(number, "cs_manager", f"{day(-9)}T10:10", f"log/{logs['plan']}/delete")
    verdict = board.judge(number, f"{day(-7)}T15:00", "unresolved", "부품이 모자랍니다")
    for minute, who in enumerate(("as_installer", "installer")):
        board.desk.photo(number, who, f"{day(-7)}T15:1{minute}", f"visit_{minute}.png", category="as", as_log_id=verdict)
    board.desk.photo(number, "cs_manager", f"{day(-9)}T10:20", "call.png", category="as", as_log_id=logs["call"])
    board.desk.photo(number, "cs_manager", f"{day(-9)}T10:30", "alone.png", category="as")  # 기록에 묶이지 않은 사진
    board.desk.photo(number, "cs_manager", f"{day(-9)}T10:40", "plan.png", category="drawing")


def _log_id(answer: dict) -> str:
    """기록을 적은 응답에서 기록 번호를 꺼낸다."""
    data = answer.get("data") or answer
    return data.get("log_id") or (data.get("entry") or data.get("log"))["id"]


def seed_links(board: Board) -> None:
    """시공 일정에 묶은 AS — 그대로 · 시공일이 바뀜 · 둘 다 바뀜 · 시공 주문이 지워짐."""
    for name in ("그대로", "바뀜", "둘다", "지워짐"):
        base = board.desk.order(f"시공집{name}", day(5), "CONSTRUCTION")
        number = board.take(f"홍길동묶음{name}", -4, 5)
        board.tap(number, "as/schedule-link", "link", ref_order_id=base)
        if name in ("바뀜", "둘다"):
            board.desk.change(base, {"erp_construction_date": day(8)},
                              schedule={"construction": {"date": day(8), "time": "오전"}})
        if name == "둘다":
            board.post(number, "admin", f"{day(-2)}T10:00", "schedule", visit_date=day(7))
        if name == "지워짐":
            board.desk.change(base, {"status": "DELETED"})


def _measured(offset: int) -> dict:
    """실측일이 있는 일정."""
    return {"measurement": {"date": day(offset), "time": "오전"}}


def seed_deliveries(board: Board) -> None:
    """영업 택배 — 미배정 · 배정 · 전달 · 택배 · 실측일이 바뀜 · 실측 주문이 없어짐."""
    for name in ("미배정", "배정", "전달", "택배", "바뀜", "없어짐"):
        number = board.take(f"김철수영업{name}", -5, as_worker_names=[])
        board.field(number, -4, "sales_delivery", True)
        if name == "미배정":
            continue
        if name == "택배":
            board.tap(number, "sales-delivery", "parcel", carrier="시험택배", tracking_no="0000")
            continue
        base = board.desk.order(f"실측집{name}", None, "MEASURE", schedule=_measured(2),
                                columns={"measurement_date": day(2)})
        board.tap(number, "sales-delivery", "assign", ref_order_id=base)
        if name == "전달":
            board.tap(number, "sales-delivery", "deliver")
        if name == "바뀜":
            board.desk.change(base, {"measurement_date": day(4)}, schedule=_measured(4))
        if name == "없어짐":
            board.desk.change(base, {"status": "DELETED"})


def seed_outsiders(board: Board) -> None:
    """협력사 주문과 프리랜서가 맡은 주문."""
    import models

    org = board.desk.db.query(models.PartnerOrg).filter_by(name=people.PARTNER_NAME).one()
    board.take("", -4, 3, number=board.house("이영희협력", columns={"partner_org_id": org.id}))
    free = board.house("이영희프리", columns={"manager_name": FREELANCER}, parties={
        "customer": {"name": "이영희프리", "phone": "010-0000-0000"}, "manager": {"name": FREELANCER}})
    board.take("", -4, 3, number=free)


def seed_old_forms(board: Board) -> None:
    """건 번호 없이 적던 때의 기록과, 표에 없는 건을 가리키는 기록. 지금은 만들어지지 않아 바로 적는다.

    기록 자리에 글이 들어간 더 깨진 꼴은 넣지 않는다. SQLite 에서 찾기가 오류로 멈춰 다른 장면까지 비게 된다.
    """
    entry, cycle = completion_as._entry, completion_as._cycle

    def old(name: str, log: list, cycles: list, current: str, stage: str = "AS_RECEIVED") -> None:
        shipment = {"construction_workers": [ENGINEER], "as_log": log, "as_content": "<p>지금 <b>AS</b> 글</p>"}
        board.house(name, stage=stage, shipment=shipment, as_lifecycle={"cycles": cycles, "current_cycle_id": current})

    old("옛손님기록만", [
        entry(1, "reception", "2026-12-04T01:00:00", text="<p>처음 접수 글</p>"),
        entry(2, "verdict", "2026-12-05T02:00:00", verdict="unresolved", by_id="글"),
        entry(3, "verdict", "글", verdict="unresolved", round=2),   # 못 읽는 시각
        entry(4, "memo", None, round=2),                            # 시각이 없다
        entry(5, "completion", "2026-12-06T03:00:00", round=2, deleted=True),
        entry(6, "completion", "2026-12-06T04:00:00", round=3, by="", text="")], [], "")
    old("옛손님여러건", [
        entry(11, "reception", "2026-11-20T01:00:00", cycle_id="c1", text="<p>첫 접수 글</p>"),
        entry(12, "verdict", "2026-11-25T02:00:00", cycle_id="c1", verdict="resolved"),
        entry(13, "reception", "2026-11-26T01:00:00", cycle_id="c2", text=""),
        entry(14, "verdict", "2026-12-03T02:00:00", cycle_id="없는건", verdict="unresolved")],
        [cycle("c1", "2026-11-20", "2026-11-25"), cycle("c2", "2026-11-26", "2026-12-02", initial_content="둘째 접수 글"),
         cycle("c4", "2026-12-04", "2026-12-05", no_visit={"reason": "전화"}), cycle("c5", "2026-12-08")], "c5")
    old("옛손님끝난건", [entry(21, "completion", "2026-12-04T02:00:00")],
        [cycle("d1", "2026-12-01", "2026-12-04")], "d1", "AS_COMPLETED")


def seed_undecided(board: Board) -> None:
    """비용을 미정으로 접수한 집."""
    board.take("김철수미정", -4, 2, billing_type="undecided")


def _numbered_tokens() -> Any:
    """심는 동안 만드는 기록 번호의 무작위 꼬리를 1번부터 차례로 나오게 한다.

    기록을 지운 저장은 그 번호가 든 주소를 잘게 섞어 남겨, 비교 도구가 번호를 가리지 못한다.
    """
    numbers = count(1)
    return mock.patch.object(secrets, "token_hex", lambda size=32: f"{next(numbers):0{size * 2}x}")


def seed(ctx: Any) -> None:
    """계정을 채우고 AS 화면의 갈래마다 주문을 만든다."""
    people.finish(ctx)
    completion._use_temp_uploads()
    completion._match_postgres_indexes(ctx.db_session)
    board = Board(completion.Desk(ctx))
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    with completion._numbered_uuids(), _numbered_tokens():
        for part in (seed_buckets, seed_ends, seed_records, seed_links, seed_deliveries, seed_outsiders,
                     completion_as.seed_visits, completion_as.seed_cycles, seed_old_forms, seed_undecided,
                     seed_crowd):  # 많은 접수는 맨 뒤에 넣어 이름 붙은 주문의 번호가 앞에 온다
            part(board)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    named = {name: number for name, number in board.desk.ids.items() if not name.startswith("많은손님")}
    print("SEEDED as_board " + " ".join(f"{name}={number}" for name, number in named.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
