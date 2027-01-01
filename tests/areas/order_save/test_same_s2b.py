"""칸 하나 고치기 · 입금 확인 · 문서 읽기 주소의 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례 · 같은 기록을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import datetime
import inspect
import logging
import re
import types
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, g, make_response, session
from sqlalchemy.orm import Session

from db import db_session, engine
from foms.api import erp_orders_structured as old
from foms.areas.order_save.routes import patch as patch_routes
from foms.areas.order_save.routes import payment_confirm as pay_routes
from foms.areas.order_save.routes import read as read_routes
from foms.areas.order_save.service import patch_fields
from foms.areas.order_save.service import payment_confirm as pay
from foms.core.area import one_job
from foms.services import audit_writer, kakao_alimtalk
from foms.services.common import dashboard_cache
from models import Base, Order, User
from tests.areas.order_quest.conftest import _UUID, _empty_tables, _Watch, plain

FIRST_ORDER, CS, SECOND, GONE = 1_060_001, 960_001, 960_002, 960_099
OWN_LOG = "foms.api.erp_orders_structured"
START = datetime.datetime(2031, 1, 2, 3, 4, 5, 678)
_ADDRESS = re.compile(r" at 0x[0-9a-fA-F]+")
NEW_ROUTES = {"api_patch_order_structured_fields": patch_routes, "api_payment_confirm": pay_routes,
              "api_get_order_structured": read_routes, "api_get_order_detail_payload": read_routes}
#: 문(바탕)을 거쳐 부르는 바깥 일: 이름 → 옛 함수가 사는 모듈.
DOORS = {"maybe_send_measure_alimtalk": kakao_alimtalk, "invalidate_dashboard_families": dashboard_cache,
         "invalidate_dashboard_families_for_order_save": dashboard_cache}
#: 구역이 바로 부르는 저장 뒤 일.
DIRECT = ("finalize_drawing_order_change_alert", "finalize_production_change_alert")
BROKEN = RuntimeError("바깥이 죽었다")


def doc(**changed: Any) -> dict[str, Any]:
    base = {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0001"}}, "site": {"address_full": "서울 어딘가 1"},
            "items": [{"product_name": "붙박이장", "price": "1000"}], "workflow": {"stage": "RECEIVED"}}
    return {**copy.deepcopy(base), **copy.deepcopy(changed)}


class Desk:
    """한쪽 코드로 주소를 누르는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람 · 같은 시계를 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
        self.app, self.is_new, self.patch, self.caplog = app, is_new, patch, caplog
        self.next_order, self.log, self.outside, self.now = FIRST_ORDER, [], [], START
        audit_writer._dedupe_cache.clear()
        db_session.add(User(id=CS, username="s2b1", password="x", name="이영희", role="STAFF", team="CS", is_active=True))
        db_session.add(User(id=SECOND, username="s2b2", password="x", name="김철수", role="STAFF", team="CS", is_active=True))
        db_session.commit()
        patch.setenv("FOMS_INLINE_EDIT_ENABLED", "1")
        for name in (*DOORS, *DIRECT):
            self.wrap(name)
        # 시계를 세워 두고 한 번 볼 때마다 1분씩 가게 한다. 두 번 누르면 뒤의 때가 남는지 볼 수 있다.
        clock = types.ModuleType("datetime")
        clock.__dict__.update(datetime.__dict__)
        clock.datetime = type("Clock", (datetime.datetime,), {"now": classmethod(lambda _cls, tz=None: self.tick())})
        patch.setattr(patch_fields if is_new else old, "datetime", clock)
        patch.setattr(pay if is_new else old, "now_utc_naive", self.tick)

    def tick(self) -> datetime.datetime:
        self.now += datetime.timedelta(minutes=1)
        return self.now

    def wrap(self, name: str, fail: BaseException | None = None) -> None:
        """바깥 일을 부른 차례와 값을 적는다. ``fail`` 이면 터뜨린다. 문으로 나가는 일은 진짜를 부르지 않는다."""
        real = inspect.unwrap(getattr(DOORS.get(name, old), name))

        def call(*args: Any, **kwargs: Any) -> Any:
            self.outside.append((name, _ADDRESS.sub("", plain([a for a in args if not isinstance(a, (Session, Order))])), plain(kwargs)))
            if fail is not None:
                raise fail
            return None if name in DOORS else real(*args, **kwargs)

        place = (DOORS[name] if name in DOORS else patch_fields) if self.is_new else old
        self.patch.setattr(place, name, call)

    def order(self, stage: str = "RECEIVED", sd: Any = None, **columns: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        values = {"received_date": "2026-01-01", "customer_name": "홍길동", "phone": "010-0000-0001", "address": "서울 어딘가 1",
                  "product": "붙박이장", "status": stage, "is_erp_order": True, "erp_stage_code": stage,
                  "structured_data": doc(workflow={"stage": stage}) if sd is None else sd, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def press(self, view_name: str, order_id: int, body: Any = None, who: int | None = CS,
              username: str | None = "s2b", **headers: str) -> tuple[Any, ...]:
        """주소를 한 번 누른다. ``(본문, 상태 번호, 기록)`` 을 준다."""
        db_session.remove()
        view = inspect.unwrap(getattr(NEW_ROUTES[view_name] if self.is_new else old, view_name))
        sent = {name.replace("_", "-"): value for name, value in headers.items()}
        self.caplog.clear()
        with self.app.test_request_context(f"/api/orders/{order_id}/structured", method="POST", headers=sent, json=body), \
                one_job(), _Watch(self.log), self.caplog.at_level(logging.INFO):
            if who:
                session.update({"user_id": who, "username": username})
                g.current_user = db_session.get(User, who)
                db_session.remove()
            response = make_response(view(order_id))
        self.log.append(f"끝나고 남은 것 {len(db_session.new)} · {len(db_session.dirty)}")
        db_session.commit()
        logged = [(r.name if r.name == OWN_LOG else "<다른 모듈>", r.levelname, r.getMessage())
                  for r in self.caplog.records if not r.name.startswith("sqlalchemy")]
        return response.get_json(), response.status_code, logged

    def fix(self, order_id: int, field: Any = None, value: Any = None, **more: Any) -> tuple[Any, ...]:
        body = more.pop("body", {"field": field, "value": value})
        return self.press("api_patch_order_structured_fields", order_id, body, **more)

    def pay(self, order_id: int, body: Any = None, **more: Any) -> tuple[Any, ...]:
        return self.press("api_payment_confirm", order_id, body, **more)

    def saved(self, order_id: int) -> Order:
        db_session.remove()
        return db_session.get(Order, order_id)

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [repr(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


Both = Callable[[Callable[[Desk], Any]], tuple[Any, dict[str, list[str]], list[tuple]]]


@pytest.fixture
def both(app: Flask, caplog: pytest.LogCaptureFixture) -> Iterator[Both]:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 바깥 일 · SQL 차례 · 커밋 자리가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]], list[tuple]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch, caplog)
                answers = story(desk)
                seen.append((answers, desk.rows(), desk.outside, desk.log))
        # 답(시각 · 금액 · 사람이 든다)은 임의 번호만 지우고, 나머지는 저절로 찍히는 때도 지우고 견준다
        assert _UUID.sub("", repr(seen[1][0])) == _UUID.sub("", repr(seen[0][0]))
        for was, now in zip(seen[0][1:], seen[1][1:], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1], seen[1][2]

    yield run


def test_patch_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order(structured_updated_at=datetime.datetime(2030, 5, 5, 5, 5, 5, 99))
        gone = [desk.order(status="DELETED"), desk.order(deleted_at=datetime.datetime(2030, 1, 1))]
        answers = [
            desk.fix(1, "notes", "가"), desk.fix(gone[0], "notes", "가"), desk.fix(gone[1], "notes", "가"),
            desk.fix(order, "  ", "가"), desk.fix(order, body=None), desk.fix(order, body=[1]),
            desk.fix(order, "없는.칸", "가"), desk.fix(order, "schedule.measurement", "가"),
            desk.fix(order, "notes", "가", X_If_Match="2030-05-05 05:05:06"),
            desk.fix(desk.order(sd=[1]), "notes", "가"),
        ]
        desk.patch.setenv("FOMS_INLINE_EDIT_ENABLED", "0")
        return [*answers, desk.fix(order, "notes", "가")], desk.saved(order).structured_data

    (answers, kept), rows, outside = both(story)
    assert [a[1] for a in answers] == [404, 404, 404, 400, 400, 500, 400, 400, 409, 200, 403]
    assert answers[3][0] == {"success": False, "error": "MISSING_FIELD"} and answers[10][0] == {"success": False, "error": "INLINE_DISABLED"}
    assert answers[6][0] == {"success": False, "error": "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}
    assert answers[8][0] == {"success": False, "error": "CONFLICT", "current": {"structured_updated_at": "2030-05-05 05:05:05"}}
    assert answers[5][2] == [(OWN_LOG, "ERROR", "[ERP_ORDER] structured PATCH 오류: 'list' object has no attribute 'get'")]
    assert "notes" not in kept and [o[0] for o in outside].count("maybe_send_measure_alimtalk") == 1
    assert "order_field_changes" in rows


def test_patch_each_kind_of_field(both: Both) -> None:
    def story(desk: Desk) -> Any:
        when = datetime.datetime(2030, 5, 5, 5, 5, 5, 99)
        order = desk.order(structured_updated_at=when)
        late = desk.order("CONSTRUCTION", doc(workflow={"stage": "CONSTRUCTION"}, schedule={"construction": {"date": "2030-02-01"}},
                                              payment={"deposit": 100}))
        answers = [
            desk.fix(order, "site.address_full", " 부산 어딘가 2 ", X_If_Match="2030-05-05 05:05:05"),
            desk.fix(order, "site.address_full", "", X_If_Match="알 수 없는 글"),
            desk.fix(order, "parties.customer.phone", " 010-0000-0002 "), desk.fix(order, "parties.customer.name", " 김철수 "),
            desk.fix(order, "items.0.product_name", "신발장"), desk.fix(order, "items.0.product_name", ""),
            desk.fix(order, "items.0.price", "2500"), desk.fix(order, "schedule.measurement.date", "2030-01-02"),
            desk.fix(late, "schedule.construction.date", "2030-02-03"), desk.fix(late, "items.0.price", "900000", who=None),
            desk.fix(late, "notes", None, who=GONE),
        ]
        columns = [(o.address, o.phone, o.customer_name, o.product, o.structured_updated_at, o.structured_data.get("totals"))
                   for o in (desk.saved(order), desk.saved(late))]
        return answers, columns

    (answers, columns), rows, outside = both(story)
    assert [a[1] for a in answers] == [200] * 11, answers
    assert list(answers[0][0]) == ["change_reason_required", "change_set", "critical", "structured_updated_at", "success"]
    assert answers[0][0]["structured_updated_at"] == "2031-01-02 03:05:05" and answers[0][0]["critical"] is True
    assert [a[0]["critical"] for a in answers[3:7]] == [False, False, False, True]
    assert answers[8][0]["change_reason_required"] is True and answers[3][0]["change_reason_required"] is False
    assert columns[0][:4] == ("부산 어딘가 2", "010-0000-0002", "김철수", "신발장")
    assert columns[0][4] == START + datetime.timedelta(minutes=8) and columns[0][5] and columns[1][5]
    names = [o[0] for o in outside]
    assert names.count("maybe_send_measure_alimtalk") == names.count("finalize_production_change_alert") == 11
    assert rows["notifications"] and len(rows["order_field_changes"]) >= 10
    assert any("ORDER_STRUCTURED_SAVED" in row and "'inline'" in row or "inline" in row for row in rows["security_logs"])


def test_patch_keeps_locked_marks_and_names_the_actor(both: Both) -> None:
    def story(desk: Desk) -> Any:
        confirmed = doc(workflow={"stage": "CONFIRM"}, drawing_status="CONFIRMED", schedule={"construction": {"date": "2030-02-01"}},
                        items=[{"item_uid": "u1", "product_name": "붙박이장", "price": "1000"}])
        order = desk.order("CONFIRM", confirmed, notes="옛 비고", is_regional=True, construction_type="하우드")
        answers = [desk.fix(order, "items.0.no_drawing", "true"), desk.fix(order, "items.0.product_name", "신발장"),
                   desk.fix(order, "schedule.construction.date", "2030-02-05", who=GONE, username="지어낸 로그인")]
        return answers, desk.saved(order).structured_data["items"]

    (answers, items), rows, _outside = both(story)
    assert [a[1] for a in answers] == [200, 200, 200]
    assert not items[0].get("no_drawing") and items[0]["product_name"] == "신발장"  # 도면을 확정한 뒤라 표시는 옛 값 그대로다
    assert any("지어낸 로그인" in row for row in rows["notifications"])


@pytest.mark.parametrize(("name", "status"), [
    ("invalidate_dashboard_families_for_order_save", 500), ("finalize_drawing_order_change_alert", 500),
    ("finalize_production_change_alert", 200), ("maybe_send_measure_alimtalk", 500),
])
def test_patch_when_work_after_the_save_fails(both: Both, name: str, status: int) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order("CONSTRUCTION", doc(workflow={"stage": "CONSTRUCTION"}, schedule={"construction": {"date": "2030-02-01"}}))
        desk.wrap(name, fail=BROKEN)
        return desk.fix(order, "schedule.construction.date", "2030-02-03"), desk.saved(order).structured_data["schedule"]

    (answer, schedule), _rows, outside = both(story)
    assert answer[1] == status and schedule == {"construction": {"date": "2030-02-03"}}  # 저장은 이미 끝났다
    if status == 500:
        assert answer[0] == {"success": False, "message": "저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}
        assert answer[2][-1] == (OWN_LOG, "ERROR", "[ERP_ORDER] structured PATCH 오류: 바깥이 죽었다")
    else:
        assert (OWN_LOG, "WARNING", "[ERP_ORDER] production change finalize failed: 바깥이 죽었다") in answer[2]
        assert outside[-1][0] == "maybe_send_measure_alimtalk"


def test_payment_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order, draft = desk.order(), desk.order(sd=doc(meta={"draft": True}), status="DRAFT")
        answers = [desk.pay(1, {"type": "deposit", "confirmed": True}), desk.pay(draft, {"type": "deposit", "confirmed": True}),
                   desk.pay(desk.order(status="DELETED"), {"type": "deposit", "confirmed": True}),
                   desk.pay(order), desk.pay(order, {"type": "잔금", "confirmed": True}), desk.pay(order, [1])]
        return answers, desk.saved(order).structured_data

    (answers, kept), rows, outside = both(story)
    assert [a[1] for a in answers] == [404, 404, 404, 400, 400, 500]
    assert answers[0][0] == {"success": False, "message": "주문을 찾을 수 없습니다."}
    assert answers[3][0] == {"success": False, "message": "잘못된 결제 타입입니다."}
    assert answers[5][2] == [(OWN_LOG, "ERROR", "[ERP_ORDER] payment-confirm 오류: 'list' object has no attribute 'get'")]
    assert "payment" not in kept and outside == [] and "security_logs" not in rows


def test_payment_confirmed_cleared_and_pressed_twice(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order(sd=doc(payment={"deposit": 300000, "discount": 5000, "cash_receipt": None, "balance": 700000}))
        odd = desk.order(sd=doc(payment="깨진 값"))
        answers = [
            desk.pay(order, {"type": "deposit", "confirmed": True}), desk.pay(order, {"type": "deposit", "confirmed": True}),
            desk.pay(order, {"type": "balance", "confirmed": True, "balance_method": "카드", "balance_method_text": "안 쓰는 글"}),
            desk.pay(order, {"type": "balance", "confirmed": True, "balance_method": "custom", "balance_method_text": " 상품권 "},
                     who=SECOND),
            desk.pay(order, {"type": "deposit", "confirmed": False}),
            desk.pay(odd, {"type": "balance", "confirmed": "예", "balance_method": "모르는 수단"}, who=None),
            desk.pay(odd, {"type": "deposit"}, who=GONE), desk.pay(odd, {"type": "deposit", "confirmed": 1}, who=GONE, username=None),
            desk.pay(odd, {"type": "balance", "confirmed": False, "balance_method": "카드"}),
            desk.pay(odd, {"type": "deposit", "confirmed": True}, who=GONE),
        ]
        return answers, [desk.saved(n).structured_data["payment"] for n in (order, odd)]

    (answers, saved), rows, outside = both(story)
    assert [a[1] for a in answers] == [200] * 10, answers
    first, again, card, custom, cleared = (a[0]["payment"] for a in answers[:5])
    assert list(answers[0][0]) == ["payment", "success"] and len(first) == 13
    assert (first["deposit"], first["discount"], first["cash_receipt"]) == (300000, 5000, "")
    assert (first["deposit_confirmed"], first["deposit_confirmed_by"], first["deposit_confirmed_by_user_id"]) == (True, "이영희", CS)
    # 두 번 누르면 뒤에 누른 때가 남는다
    assert (first["deposit_confirmed_at"], again["deposit_confirmed_at"]) == ("2031-01-02T03:05:05.000678", "2031-01-02T03:06:05.000678")
    assert (card["balance_method"], card["balance_method_text"], card["balance_confirmed_by"]) == ("카드", None, "이영희")
    assert (custom["balance_method"], custom["balance_method_text"], custom["balance_confirmed_by"], custom["balance_confirmed_by_user_id"]) \
        == ("custom", "상품권", "김철수", SECOND)
    assert [cleared[k] for k in ("deposit_confirmed", "deposit_confirmed_at", "deposit_confirmed_by", "deposit_confirmed_by_user_id")] \
        == [False, None, None, None] and cleared["balance_confirmed"] is True
    assert saved[0]["balance"] == 700000 and saved[0] == {**saved[0], **{k: v for k, v in answers[4][0]["payment"].items() if k != "cash_receipt"}}
    odd_first = answers[5][0]["payment"]
    assert (odd_first["balance_confirmed"], odd_first["balance_confirmed_by"], odd_first["balance_method"], odd_first["deposit"]) \
        == ("예", "SYSTEM", None, 0)
    assert answers[6][0]["payment"]["deposit_confirmed"] is False and answers[7][0]["payment"]["deposit_confirmed_by"] == "SYSTEM"
    assert answers[8][0]["payment"]["balance_method"] is None and answers[9][0]["payment"]["deposit_confirmed_by"] == "s2b"
    assert [o[0] for o in outside] == ["invalidate_dashboard_families"] * 10 and outside[0][1] == "['orders']"
    logs = "".join(rows["security_logs"])
    assert logs.count("PAYMENT_CONFIRM_CLEARED") >= 3 and "PAYMENT_CONFIRMED" in logs and "상품권" in logs


def test_payment_saved_even_when_the_cache_fails(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order()
        desk.wrap("invalidate_dashboard_families", fail=BROKEN)
        return desk.pay(order, {"type": "deposit", "confirmed": True}), desk.saved(order).structured_data["payment"]

    (answer, payment), _rows, _outside = both(story)
    assert answer[:2] == ({"success": False, "message": "입금 확인을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요."}, 500)
    assert payment["deposit_confirmed"] is True
    assert answer[2][-1] == (OWN_LOG, "ERROR", "[ERP_ORDER] payment-confirm 오류: 바깥이 죽었다")


def test_read_answers_and_layers(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order(notes="비고", shipping_scheduled_date="2030-03-04")
        return [desk.press(name, number) for name in ("api_get_order_structured", "api_get_order_detail_payload")
                for number in (order, 1)]

    answers, _rows, _outside = both(story)
    assert [a[1] for a in answers] == [200, 404, 200, 404] and answers[0][0]["notes"] == "비고"
    # 운영 기록에 남는 이름이 옛것과 같고, 서비스는 flask 를 모른다
    assert patch_fields.logger.name == pay.logger.name == read_routes.logger.name == old.logger.name == OWN_LOG
    assert not any(hasattr(module, name) for module in (patch_fields, pay) for name in ("request", "session", "jsonify"))
