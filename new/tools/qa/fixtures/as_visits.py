"""AS 저장 주소 비교용 준비물 — 갈래마다 주문 하나. 손님 이름이 곧 붙잡는 갈래다.

주문 · 접수 · 방문 · 기록 · 사진은 모두 저장 주소를 불러 만든다. DB 에 바로 넣는 것은 계정뿐이다(`people.py`).
주소 목록 `tools/qa/urls/as_visits_write.txt` 가 만든 차례대로의 주문 번호와 심은 AS 건 · 기록 번호를 그대로 적으므로,
차례를 바꾸면 목록도 고친다. 번호는 서버가 뜰 때 `SEEDED as_visits …` 줄로 찍는다.
실행: python -m tools.qa.fixtures.as_visits --db <파일> --egress-log <파일> [--port N]
"""
from __future__ import annotations

import json
import secrets
from itertools import count
from typing import Any
from unittest import mock

from tools.qa.fixtures import completion, people, serve
from tools.qa.fixtures.completion_as import AsDesk

LOGINS = people.LOGINS
#: 남이 저장 중인 주문을 오래 기다리지 않게, 운영 서버처럼 DB 가 한 문장을 기다리는 시간에 끝을 둔다.
ENV = {"ERP_MOBILE_V2_ENABLED": "1", "FLASK_USE_RELOADER": "0", "STORAGE_TYPE": "local", "FOMS_DB_STATEMENT_TIMEOUT_MS": "5000"}

#: 주문을 처음 적은 시각.
WRITTEN = "2026-10-01T09:00"


class VisitDesk(completion.Desk):
    """주문까지 저장 주소로 만드는 도우미."""

    def order(self, name: str, day: str | None = None, stage: str = "COMPLETED", *,
              seller: str = "sales", measured: str = "", **_unused: Any) -> int:
        """주문 화면의 [저장]과 관리자의 단계 바꾸기로 주문을 만들고 번호를 돌려준다."""
        data = {"parties": {"customer": {"name": name, "phone": "010-0000-0000"}, "manager": {"name": LOGINS[seller]["name"]}},
                "site": {"address_full": "서울 어딘가 1"}, "items": [{"product_name": "붙박이장"}],
                "schedule": {"construction": {"date": day, "time": "오전"}, "measurement": {"date": measured or None}},
                "shipment": {"construction_workers": [completion.INSTALLER]}}
        form = {"create_mode": "ERP_ORDER", "structured_data_json": json.dumps(data, ensure_ascii=False),
                "sales_owner_id": str(self.users[seller][0])}
        with self._client("admin", WRITTEN) as client:
            resp = client.post("/add", data=form)
            with client.session_transaction() as kept:
                said = kept.get("_flashes")
        number = self._newest(name)
        if resp.status_code != 302 or not number:
            raise RuntimeError(f"/add {name} {resp.status_code} {resp.location} {said}")
        self.stage(number, stage)
        self.ids[name] = number
        return number

    def _newest(self, name: str) -> int | None:
        """그 이름으로 저장된 주문 번호."""
        import models

        self.db.rollback()  # 다른 연결이 저장한 것을 새로 읽는다
        return self.db.query(models.Order.id).filter_by(customer_name=name).scalar()

    def stage(self, number: int, stage: str) -> None:
        """관리자가 단계를 바꾼다. 완료로는 CS 단계를 거쳐야 간다."""
        for step in ("CS", "COMPLETED") if stage == "COMPLETED" else (stage,):
            self.post("admin", "2026-10-02T09:00", f"/api/orders/{number}/workflow/stage-override",
                      {"to_stage": step, "reason": "준비물", "confirm": True})


def seed_intake(work: AsDesk) -> None:
    """접수 — 시공이 끝난 주문 · 안 끝난 주문 · 두 번째 접수 · 협력사 · 사진 먼저 · 도면 부탁 · 유상 · 시공팀."""
    desk = work.desk
    desk.order("홍길동끝남", "2026-12-01")
    desk.order("홍길동안끝남", "2026-12-10", "CONSTRUCTION")
    desk.order("홍길동시공전", "2026-12-20", "CONSTRUCTION")
    again = work.opened("홍길동두번째", "2026-11-20", "2026-11-23")
    work.post(again, "admin", "2026-11-23T13:00", "start", reason="현장 도착",
              description="경첩이 휘었습니다")
    work.post(again, "admin", "2026-11-23T15:00", "complete", note="경첩을 바꿨습니다")
    work.opened("홍길동열림", "2026-12-14", "2026-12-18")
    _partner_intake(desk)
    photo_first = desk.order("홍길동사진먼저", "2026-12-01")
    desk.ids["먼저올린사진"] = desk.photo(photo_first, "cs_manager", "2026-12-15T10:00", "as_first.png", category="as")
    desk.order("홍길동도면", "2026-12-01")
    desk.order("홍길동유상", "2026-12-01")
    crew = desk.order("홍길동시공팀", "2026-12-15", "CONSTRUCTION")
    work.post(crew, "installer", "2026-12-15T17:00", "register", as_content="문짝이 긁혔습니다", installer_fault=True,
              source_screen="erp_construction_dashboard")
    desk.order("홍길동저장중", "2026-12-01")


def _partner_intake(desk: VisitDesk) -> None:
    """협력사 직원이 보낸 주문을 시공까지 끝낸 뒤, 그 직원이 AS 를 접수한다."""
    body = {"customer_name": "홍길동협력", "customer_phone": "010-0000-0000", "address": "서울 어딘가 2",
            "measured_on": "2026-10-01", "memo": "현관 좁음",
            "items": [{"product_name": "붙박이장", "width": "2400", "depth": "600", "height": "2300", "quantity": "1"}]}
    number = desk.post("partner", WRITTEN, "/api/partner/orders", body)["data"]["order_id"]
    desk.stage(number, "COMPLETED")
    desk.post("partner", "2026-12-14T10:00", f"/api/partner/orders/{number}/as", {"content": "서랍이 안 닫힙니다"})
    desk.ids["홍길동협력"] = number


def seed_visits(work: AsDesk) -> None:
    """방문 흐름 — 잡고 출발하고 끝낼 집, 취소할 집 둘, 방문 없이 끝낼 집, 불량 표시할 집."""
    work.receive(work.desk.order("김철수방문", "2026-12-01"), "2026-12-14")
    work.receive(work.desk.order("김철수취소", "2026-12-01"), "2026-12-14")
    linked = work.desk.order("김철수취소연결", "2026-12-01")
    work.receive(linked, "2026-12-14")
    near = work.desk.order("김철수기준", "2026-12-20", "CONSTRUCTION")
    work.desk.post("admin", "2026-12-14T11:00", f"/api/orders/{linked}/as/schedule-link",
                   {"action": "link", "ref_order_id": near})
    work.receive(work.desk.order("김철수종료", "2026-12-01"), "2026-12-14")
    work.opened("김철수불량", "2026-12-14", "2026-12-15")


def seed_logs(work: AsDesk) -> None:
    """기록 — 관리자 · 영업 · 상담장이 쓴 글과 사진이 붙은 글."""
    number = work.opened("이영희기록", "2026-12-10", "2026-12-12")
    for hour, (label, who) in enumerate((("관리자글", "admin"), ("영업글", "sales"), ("상담글", "cs_manager")), 13):
        answer = work.post(number, who, f"2026-12-12T{hour}:00", "log", type="memo", text=f"{label} 남깁니다")
        work.desk.ids[label] = answer["entry"]["id"]
    work.desk.ids["글사진"] = work.desk.photo(number, "cs_manager", "2026-12-12T16:00", "as_log.png", category="as",
                                              as_log_id=work.desk.ids["상담글"])


def seed_links(work: AsDesk) -> None:
    """일정 연결 · 영업 택배 — AS 를 받은 집과 기준이 될 주문."""
    desk = work.desk
    desk.post("admin", WRITTEN, "/api/erp/shipment-settings",
              {"measurement_managers": [{"name": LOGINS["sales"]["name"]}], "settings_version": 0})
    work.receive(desk.order("이영희연결", "2026-12-01"), "2026-12-14")
    work.opened("이영희방문있음", "2026-12-14", "2026-12-19")
    desk.order("이영희기준다름", "2026-12-22", "CONSTRUCTION")
    desk.order("이영희날짜없음", None, "MEASURE")
    work.receive(desk.order("이영희전달", "2026-12-01"), "2026-12-14")
    work.receive(desk.order("이영희택배", "2026-12-01"), "2026-12-14")
    desk.order("이영희실측", None, "MEASURE", measured="2026-12-18")
    desk.order("이영희실측다름", None, "MEASURE", measured="2026-12-21")
    desk.order("이영희프리실측", None, "MEASURE", measured="2026-12-18", seller="freelancer")
    own = desk.order("이영희프리주문", "2026-12-01", seller="freelancer")
    work.receive(own, "2026-12-14")
    gone = desk.order("이영희지움", "2026-12-01")
    with desk._client("admin", "2026-12-02T09:00") as client:
        client.post(f"/delete/{gone}")


def _print_cycles(desk: VisitDesk) -> None:
    """주소 목록에 적을 AS 건 번호를 찍는다."""
    import models

    desk.db.rollback()
    for number, data in desk.db.query(models.Order.id, models.Order.structured_data).order_by(models.Order.id):
        cycle = ((data or {}).get("as_lifecycle") or {}).get("current_cycle_id")
        if cycle:
            print(f"SEEDED cycle {number}={cycle}", flush=True)


#: 서버가 도는 동안 놓지 않는 연결. 치워지면 잠금도 풀리므로 모듈이 쥐고 있는다.
_HELD: list[Any] = []


def _hold_row(desk: VisitDesk, number: int) -> None:
    """남이 저장 중인 주문 — 다른 연결이 그 줄을 잠근 채로 둔다. SQLite 에는 줄 잠금이 없어 PostgreSQL 에서만 한다."""
    import models
    from sqlalchemy import select

    if desk.db.get_bind().dialect.name != "postgresql":
        return
    other = desk.db.get_bind().connect()
    other.execute(select(models.Order.id).where(models.Order.id == number).with_for_update())
    _HELD.append(other)


def seed(ctx: Any) -> None:
    """계정을 채우고 갈래마다 주문을 만든다."""
    people.finish(ctx)
    completion._use_temp_uploads()
    completion._match_postgres_indexes(ctx.db_session)
    desk = VisitDesk(ctx)
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = False  # 심는 동안만
    tails = count(1)
    with completion._numbered_uuids(), mock.patch.object(secrets, "token_hex", lambda size=32: f"{next(tails):0{size * 2}x}"):
        for part in (seed_intake, seed_visits, seed_logs, seed_links):
            part(AsDesk(desk))
    ctx.flask_app.config["WRITE_GUARD_ENABLED"] = True
    _print_cycles(desk)
    _hold_row(desk, desk.ids["홍길동저장중"])
    print("SEEDED as_visits " + " ".join(f"{name}={number}" for name, number in desk.ids.items()), flush=True)


if __name__ == "__main__":
    serve(seed, logins=LOGINS)
