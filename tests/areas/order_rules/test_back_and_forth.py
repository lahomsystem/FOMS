"""한 주문이 사는 동안 스위치를 켰다 껐다 해도 끝이 같은지 본다.

새 코드로 쓴 것을 옛 코드가 이어 읽고 고칠 수 있어야, 문제가 났을 때 스위치를 되돌릴 수 있다. 같은 이야기를
(모두 옛것) · (모두 새것) · (한 번씩 번갈아 둘)로 돌려 답과 DB 에 남은 줄이 모두 같은지 견준다.
"""

from __future__ import annotations

import copy
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask

from db import db_session, engine
from foms.core.area import one_job, uses_new
from foms.services import audit_writer
from foms.services.datetime_kst import now_utc_naive
from foms.services.erp_actions.lifecycle import propose
from foms.services.jobs import queue
from models import Base, Order, User
from tests.areas.order_quest.conftest import _empty_tables
from tests.areas.order_quest.conftest import plain as without_dates
from tests.support.graft_char import fresh_tick
from tests.support.graft_switches import switches  # noqa: F401
from tests.support.session_login import login_user

AREAS = ("order_rules", "order_list", "order_new", "order_save", "order_edit", "order_detail", "order_changes",
         "order_stage", "order_field", "order_trash", "order_inbox", "order_lookup", "order_quest")
BOSS, SELLER, FIRST = 960_001, 960_002, 1_060_001
#: 이야기를 도는 네 가지 길. 값은 '몇 번째 요청을 새 코드로 받나'.
WAYS: dict[str, Callable[[int], bool]] = {
    "모두 옛것": lambda turn: False,
    "모두 새것": lambda turn: True,
    "새것 다음 옛것": lambda turn: turn % 2 == 0,
    "옛것 다음 새것": lambda turn: turn % 2 == 1,
}


def plain(value: Any) -> str:
    """날짜와 임의 번호에 더해, 분이 바뀌는 순간 달라지는 '시:분' 칸도 가린 글자."""
    return re.sub(r"'\d\d:\d\d'", "'<시:분>'", without_dates(value))


def doc(**changed: Any) -> dict[str, Any]:
    base = {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0001"}, "orderer": {"name": "하우드"},
                        "manager": {"name": "김철수"}},
            "site": {"address_full": "서울 어딘가 1"}, "items": [{"product_name": "붙박이장", "price": "500000"}],
            "schedule": {"construction": {"date": "2026-12-20"}}, "workflow": {"stage": "RECEIVED"}}
    return {**base, **copy.deepcopy(changed)}


class Life:
    """주문을 심고, 요청마다 스위치를 정해 보낸다."""

    def __init__(self, app: Flask, patch: pytest.MonkeyPatch, way: Callable[[int], bool]) -> None:
        self.patch, self.way, self.turn = patch, way, 0
        self.answers: list[Any] = []
        self.codes: list[int] = []
        self.client = app.test_client()
        audit_writer._dedupe_cache.clear()
        db_session.add(User(id=BOSS, username="boss", password="x", name="이영희", role="ADMIN", team="CS", is_active=True))
        db_session.add(User(id=SELLER, username="seller", password="x", name="김철수", role="STAFF", team="SALES", is_active=True))
        db_session.commit()
        login_user(self.client, db_session.get(User, BOSS))

    def order(self, number: int = FIRST, **columns: Any) -> int:
        values = {"received_date": "2026-12-10", "customer_name": "홍길동", "phone": "010-0000-0001",
                  "address": "서울 어딘가 1", "product": "붙박이장", "status": "RECEIVED", "is_erp_order": True,
                  "erp_stage_code": "RECEIVED", "structured_data": doc(), "manager_name": "김철수"}
        db_session.add(Order(id=number, **{**values, **columns}))
        db_session.commit()
        db_session.remove()
        return number

    def send(self, method: str, path: str, body: Any = None, *, form: bool = False, **headers: str) -> Any:
        is_new = self.way(self.turn)
        self.turn += 1
        self.patch.setenv("FOMS_NEW_AREAS", ",".join(AREAS) if is_new else "")
        with one_job():
            assert uses_new("order_save") is is_new
        db_session.remove()
        sent = {"data": body} if form else {"json": body} if body is not None else {}
        fresh_tick()  # 앞선 저장과 시각이 같으면 고친 때가 저장문에서 빠진다
        response = self.client.open(path, method=method, headers={k.replace("_", "-"): v for k, v in headers.items()}, **sent)
        self.codes.append(response.status_code)
        said = response.get_json() if response.is_json else response.headers.get("Location", "<화면>")
        if isinstance(said, dict) and isinstance(said.get("events"), list):
            # 한 요청이 남긴 두 기록은 시각이 같을 수 있고, 그때는 나오는 차례가 정해져 있지 않다.
            said["events"].sort(key=lambda event: event["id"], reverse=True)
        self.answers.append((method, path, response.status_code, said))
        db_session.remove()
        return said

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        same = {"request_hash": "<본문의 때로 바뀌는 값>"}
        with engine.connect() as conn:
            found = {table.name: [plain({**row._mapping, **{k: v for k, v in same.items() if row._mapping.get(k)}}) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


Told = Callable[[Callable[[Life], None]], tuple[list[int], dict[str, list[str]]]]


@pytest.fixture
def told(app: Flask) -> Iterator[Told]:
    """이야기를 네 길로 돌려 답과 모든 표의 줄이 '모두 옛것'과 같은지 보고, 그 번호들과 줄을 준다."""
    with engine.connect() as conn:
        seeded = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}
    empty = {t.name for t in Base.metadata.sorted_tables} - seeded

    def run(story: Callable[[Life], None]) -> tuple[list[int], dict[str, list[str]]]:
        first: Life | None = None
        for name, way in WAYS.items():
            _empty_tables(empty)
            with pytest.MonkeyPatch.context() as patch:
                patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
                patch.setenv("FOMS_INLINE_EDIT_ENABLED", "1")
                patch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "true")
                patch.setattr(queue, "enqueue_geocode_order_address", lambda *a, **k: None)
                life = Life(app, patch, way)
                story(life)
                rows = life.rows()
            if first is None:
                first, first_rows = life, rows
            assert plain(life.answers) == plain(first.answers), name
            assert rows == first_rows, name
        return first.codes, first_rows

    yield run
    _empty_tables(empty)


def saved(order_id: int) -> Order:
    db_session.remove()
    return db_session.get(Order, order_id)


def test_save_and_fix_cells(told: Told) -> None:
    """통째 저장 · 칸 하나 고치기 · 목록 칸 · 고치기 화면을 번갈아 쓴다."""
    def story(life: Life) -> None:
        one = life.order()
        url = f"/api/orders/{one}"
        for turn in range(2):
            life.send("PUT", f"{url}/structured", {"structured_data": doc(notes=f"비고 {turn}")}, Idempotency_Key=f"k{turn}")
            life.send("PATCH", f"{url}/structured/fields", {"field": "site.address_full", "value": f"부산 {turn}"})
            life.send("POST", "/api/update_order_field", {"order_id": one, "field": "manager_name", "value": f"영업{turn}"})
            life.send("GET", f"{url}/structured")
            life.send("POST", f"{url}/call-log", {"result": "connected", "memo": f"통화 {turn}"})
        # 같은 열쇠로 다시 보낸 저장은 다른 쪽 코드가 받아도 한 번만 된다.
        life.send("PUT", f"{url}/structured", {"structured_data": doc(notes="비고 0")}, Idempotency_Key="k0")
        life.send("GET", f"{url}/change-events")
        life.send("GET", f"{url}/field-changes")

    codes, _ = told(story)
    assert set(codes[:10]) == {200}


def test_undo_a_change(told: Told) -> None:
    """실측일을 고치며 단계가 함께 넘어간 것을, 다른 쪽 코드가 까닭을 달고 되돌린다."""
    def story(life: Life) -> None:
        one = life.order()
        url = f"/api/orders/{one}"
        for turn, day in enumerate(("2026-12-18", "2026-12-19")):
            planned = doc(schedule={"measurement": {"date": day}, "construction": {"date": "2026-12-20"}})
            life.send("PUT", f"{url}/structured", {"structured_data": planned}, Idempotency_Key=f"day{turn}")
            change = life.send("GET", f"{url}/field-changes")["data"]["change_sets"][0]
            life.send("POST", f"{url}/change-reason", {"change_set": change["change_set"], "code": "customer_request"})
            back = next(row["id"] for row in change["changes"] if row["restorable"])
            life.send("POST", f"{url}/field-changes/{back}/restore", {"reason": "날짜를 잘못 적음"})
            life.send("GET", f"{url}/change-events")

    codes, rows = told(story)
    assert set(codes) == {200}, codes
    assert any("STAGE_CHANGED" in row for row in rows["order_events"])


def test_stage_and_quest(told: Told) -> None:
    """상태 바꾸기 · 강제로 옮기기 · 할 일 승인을 번갈아 한다."""
    def story(life: Life) -> None:
        one, two = life.order(), life.order(FIRST + 1)
        url = f"/api/orders/{one}"
        life.send("POST", f"{url}/quest", {"stage": "RECEIVED", "owner_person": "김철수"})
        life.send("POST", f"{url}/quest/approve", {"team": "CS"})
        life.send("POST", "/api/update_order_status", {"order_id": one, "status": "MEASURE"})
        life.send("POST", f"{url}/workflow/stage-override", {"confirm": True, "to_stage": "DRAWING", "reason": "잘못 눌렀어요"})
        life.send("PUT", f"{url}/quest/status", {"status": "IN_PROGRESS", "owner_person": "이영희"})
        life.send("POST", f"{url}/workflow/stage-override", {"confirm": True, "to_stage": "CS", "reason": "잘못 눌렀어요"})
        life.send("POST", f"{url}/cs/complete", {}, Idempotency_Key="done")
        life.send("POST", f"{url}/cs/complete", {}, Idempotency_Key="done")
        life.send("POST", "/api/bulk_update_order_status", {"order_ids": [one, two], "status": "MEASURE",
                                                            "admin_override": True, "override_reason": "급함"})
        life.send("GET", f"{url}/quest")

    codes, _ = told(story)
    assert codes.count(200) >= 8


def test_unfinished_order(told: Told) -> None:
    """쓰다 만 주문: 한쪽이 저장한 초안을 다른 쪽이 읽고 이어 쓰고 등록한다."""
    def story(life: Life) -> None:
        def draft(key: str, step: int, address: str) -> dict[str, Any]:
            return {"draft_key": key, "step": step, "payload": {"schema_version": 1, "step": step, "data": {
                "customer_name": "홍길동", "phone": "010-0000-0001", "address": address, "orderer": "하우드",
                "items": [{"product_name": "붙박이장", "price": "500000"}], "deposit": "100000",
                "schedule": {"measurement_date": "2026-12-20", "measurement_time": "10:00", "sales_manager": "김철수"}}}}
        for key in ("new.a", "new.b"):
            life.send("PUT", "/api/erp/order-draft", draft(key, 2, "서울 5"))
            life.send("GET", f"/api/erp/order-draft?key={key}")
            life.send("PUT", "/api/erp/order-draft", draft(key, 3, "서울 7"))
            life.send("POST", "/api/erp/order-draft/submit", {"draft_key": key})
            life.send("GET", "/api/erp/order-draft/list")
        life.send("PUT", "/api/erp/order-draft", draft("new.c", 2, "서울 9"))
        life.send("DELETE", "/api/erp/order-draft?key=new.c")

    codes, rows = told(story)
    assert set(codes) <= {200, 201}, codes
    assert len(rows["orders"]) == 2


def test_autosaved_order(told: Told) -> None:
    """임시 저장: 한쪽이 저절로 저장한 주문을 다른 쪽이 이어 저장하고 버린다."""
    def story(life: Life) -> None:
        for token in ("t1", "t2"):
            made = life.send("POST", "/api/orders/erp/draft", {"draft_token": token})
            life.send("POST", "/api/orders/erp/draft/autosave", {"draft_token": token, "structured_data": doc()})
            life.send("POST", "/api/orders/erp/draft/autosave", {"draft_token": token, "structured_data": doc(notes="더 씀")})
            life.send("GET", f"/api/orders/{made['order_id']}/structured")
            life.send("POST", "/api/orders/erp/draft/discard", {"draft_token": token})

    codes, _ = told(story)
    assert set(codes) == {200}, codes


def test_deleted_order(told: Told) -> None:
    """지운 주문: 한쪽이 지운 것을 다른 쪽이 되살리고 다시 고친다."""
    def story(life: Life) -> None:
        one, two = life.order(), life.order(FIRST + 1)
        for turn in range(2):
            life.send("POST", f"/delete/{one}", {"reason_code": "customer_request"}, form=True)
            life.send("POST", "/restore_orders", {"selected_order": str(one)}, form=True)
            life.send("PUT", f"/api/orders/{one}/structured", {"structured_data": doc(notes=f"되살린 뒤 {turn}")})
            life.send("POST", f"/api/orders/{two}/mobile-delete", {"reason_code": "other", "reason_note": "두 번 넣음"})
            life.send("GET", "/trash")
            life.send("POST", f"/api/orders/{two}/mobile-restore", {})
            life.send("POST", "/api/update_order_field", {"order_id": two, "field": "manager_name", "value": f"영업{turn}"})

    codes, _ = told(story)
    assert set(codes) == {200, 302}, codes


def test_list_edit_and_copy(told: Told) -> None:
    """목록에서 여러 건 옮기기 · 복사 · 옛 방식 주문 고치기 · 입금 확인."""
    def story(life: Life) -> None:
        one = life.order()
        old_way = life.order(FIRST + 1, is_erp_order=False, structured_data=None, erp_stage_code=None)
        form = {"received_date": "2026-12-10", "customer_name": "홍길동", "phone": "010-0000-0001", "address": "서울 1",
                "product": "붙박이장", "status": "RECEIVED"}
        for turn in range(2):
            life.send("POST", "/bulk_action", {"selected_order": str(one), "action": "status_MEASURE"}, form=True)
            life.send("POST", f"/edit/{old_way}", {**form, "notes": f"비고 {turn}"}, form=True)
            life.send("POST", "/api/orders/copy", {"order_ids": [one], "owner_user_id": SELLER})
            life.send("POST", f"/api/orders/{one}/payment-confirm",
                      {"type": "balance", "confirmed": turn == 0, "balance_method": "transfer"})
            life.send("GET", f"/api/orders/{one}/events")

    codes, rows = told(story)
    assert set(codes) <= {200, 201, 302}, codes
    assert len(rows["orders"]) == 4


@pytest.mark.usefixtures("switches")
def test_inbox_answers(told: Told) -> None:
    """받은 요청: 한쪽이 미룬 할 일을 다른 쪽이 허락하고, 한쪽이 바꾼 주문을 다른 쪽이 읽는다."""
    def story(life: Life) -> None:
        planned = doc(workflow={"stage": "CONFIRM"})
        one = life.order(status="CONFIRM", erp_stage_code="CONFIRM", structured_data=planned)
        for turn, note in enumerate(("자재 먼저 내림", "엘리베이터 없음", "주차 어려움")):
            row = propose(db_session, action="add_construction_note", proposed_by="agent:cs", order=db_session.get(Order, one),
                          params={"note": note}, reason="지어낸 까닭", evidence=[], source_kind="sweep",
                          source_ref=str(turn), level=2, now=now_utc_naive())
            assert row is not None
            url, answer = f"/api/erp-actions/proposals/{row.id}", {"base_version": row.base_version, "view_ms": 900}
            db_session.commit()
            life.send("POST", f"{url}/snooze", {})
            if turn == 1:
                life.send("POST", f"{url}/reject", {"code": "misread", "view_ms": 900})
            else:
                life.send("POST", f"{url}/approve", answer)
            life.send("GET", url)
            life.send("GET", "/api/erp-actions/inbox")
            life.send("POST", "/api/update_order_field", {"order_id": one, "field": "manager_name", "value": f"영업{turn}"})

    codes, rows = told(story)
    assert set(codes) == {200}, codes
    assert "주차 어려움" in rows["orders"][0]
