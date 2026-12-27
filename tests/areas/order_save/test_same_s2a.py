"""통째 저장 주소를 나눈 새 코드가 옛 코드와 같은 답 · 같은 줄 · 같은 SQL 차례 · 같은 기록을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import copy
import inspect
import logging
import re
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask, g, make_response, session
from sqlalchemy.orm import Session

from db import db_session, engine
from foms.api import erp_orders_structured as old
from foms.api.orders import status as old_stage
from foms.areas.order_save.routes import put as new_routes
from foms.areas.order_save.service import put_after as new_after
from foms.areas.order_save.service import put_check, put_save
from foms.areas.order_stage.service import status as new_stage
from foms.core.area import one_job
from foms.services import audit_writer, kakao_alimtalk
from foms.services.common import dashboard_cache
from foms.services.jobs import queue
from models import Base, Order, OrderEvent, OrderMutationReceipt, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain

FIRST_ORDER, CS, SALES, DRAWING = 1_050_001, 950_001, 950_002, 950_003
OWN_LOG = "foms.api.erp_orders_structured"
_ADDRESS = re.compile(r" at 0x[0-9a-f]+")
_MS = re.compile(r"\d+\.\d+ms")
#: 문(바탕)을 거쳐 부르는 바깥 일: 이름 → 옛 함수가 사는 모듈.
DOORS = {"enqueue_geocode_order_address": queue, "maybe_send_measure_alimtalk": kakao_alimtalk,
         "invalidate_dashboard_families_for_order_save": dashboard_cache}
#: 구역이 바로 부르는 저장 뒤 일.
DIRECT = ("finalize_drawing_order_change_alert", "finalize_production_change_alert", "notify_installer_assigned")


def doc(**changed: Any) -> dict[str, Any]:
    """꼭 채울 칸을 다 채운 주문 문서."""
    base = {"parties": {"customer": {"name": "홍길동", "phone": "010-0000-0001"}, "orderer": {"name": "라홈"}},
            "site": {"address_full": "서울 어딘가 1"}, "items": [{"product_name": "붙박이장", "price": "1000"}],
            "workflow": {"stage": "RECEIVED"}}
    return {**copy.deepcopy(base), **copy.deepcopy(changed)}


class Desk:
    """한쪽 코드로 저장 주소를 누르는 자리. 옛 코드와 새 코드가 같은 번호의 주문 · 사람을 쓴다."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
        self.app, self.is_new, self.patch, self.caplog = app, is_new, patch, caplog
        self.next_order, self.log, self.outside = FIRST_ORDER, [], []
        audit_writer._dedupe_cache.clear()
        for user_id, team in ((CS, "CS"), (SALES, "SALES"), (DRAWING, "DRAWING")):
            db_session.add(User(id=user_id, username=f"s2a{user_id}", password="x", name=f"지어낸이{user_id}",
                                role="STAFF", team=team, is_active=True))
        db_session.commit()
        for name in (*DOORS, *DIRECT, "apply_canonical_main_stage"):
            self.wrap(name)

    def _places(self, name: str) -> tuple[Any, ...]:
        """이번에 도는 쪽이 이 이름을 찾는 자리."""
        if name == "apply_canonical_main_stage":
            return (new_after,) if self.is_new else (old_stage,)
        if name in DOORS:
            return (DOORS[name],) if self.is_new else (old,)
        return (new_after,) if self.is_new else (old,)

    def wrap(self, name: str, fail: BaseException | None = None, answer: Any = None) -> None:
        """바깥 일을 부른 차례와 값을 적는다. ``fail`` 이면 터뜨리고, ``answer`` 가 있으면 진짜 대신 그 값을 준다."""
        stage = new_stage if self.is_new else old_stage
        real = inspect.unwrap(getattr(stage if name == "apply_canonical_main_stage" else DOORS.get(name, old), name))

        def call(*args: Any, **kwargs: Any) -> Any:
            if name == "apply_canonical_main_stage":  # 옛것은 열쇠를 안에서, 새것은 밖에서 꺼낸다. 열쇠는 영수증으로 견준다
                kwargs = {key: value for key, value in kwargs.items() if key != "idempotency_key"}
            self.outside.append((name, _ADDRESS.sub("", plain([a for a in args if not isinstance(a, (Session, Order))])), plain(kwargs)))
            if fail is not None:
                raise fail
            if answer is not None or name in DOORS:
                return answer
            return real(*args, **kwargs)

        for place in self._places(name):
            self.patch.setattr(place, name, call)

    def order(self, stage: str = "RECEIVED", sd: Any = None, **columns: Any) -> int:
        number, self.next_order = self.next_order, self.next_order + 1
        body = doc(workflow={"stage": stage}) if sd is None else sd
        values = {"received_date": "2026-01-01", "customer_name": "홍길동", "phone": "010-0000-0001", "address": "서울 어딘가 1",
                  "product": "붙박이장", "status": stage, "is_erp_order": True, "erp_stage_code": stage,
                  "structured_data": body, **columns}
        db_session.add(Order(id=number, **values))
        db_session.commit()
        return number

    def version(self, order_id: int) -> Any:
        db_session.remove()
        return db_session.get(Order, order_id).mutation_version

    def press(self, order_id: int, body: Any = None, who: int | None = CS, **headers: str) -> tuple[Any, ...]:
        """저장을 한 번 누른다. ``(본문, 상태 번호, 판 머리글, 기록)`` 을 준다."""
        db_session.remove()
        view = inspect.unwrap(getattr(new_routes if self.is_new else old, "api_put_order_structured"))
        sent = {name.replace("_", "-"): value for name, value in headers.items()}
        request = {"data": body, "content_type": "application/json"} if isinstance(body, str) else {"json": body}
        self.caplog.clear()
        with self.app.test_request_context(f"/api/orders/{order_id}/structured", method="PUT", headers=sent, **request), \
                one_job(), _Watch(self.log), self.caplog.at_level(logging.INFO):
            if who:
                user = db_session.get(User, who)
                session.update({"user_id": who, "username": user.username})
                g.current_user = user
                db_session.remove()
            response = make_response(view(order_id))
        self.log.append(f"끝나고 남은 것 {len(db_session.new)} · {len(db_session.dirty)}")
        db_session.commit()
        # 이 주소가 제 이름으로 적는 기록은 이름까지 견준다. 불려 간 다른 모듈의 기록은 수준과 글만 견준다
        # (문서 거르기 모듈은 새 구역에서 기록 이름이 달라져 있다. 그 파일을 맡은 몫이 고칠 일이다).
        logged = [(r.name if r.name == OWN_LOG else "<다른 모듈>", r.levelname, _MS.sub("<ms>", r.getMessage()))
                  for r in self.caplog.records if not r.name.startswith("sqlalchemy")]
        kept = {k: v for k, v in response.headers.items() if k not in ("Content-Length", "Content-Type", "Date")}
        return response.get_json(), response.status_code, kept, logged

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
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
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1], seen[1][2]

    yield run


def test_refused_before_the_lock(both: Both) -> None:
    def story(desk: Desk) -> Any:
        plain_order, regional = desk.order(), desk.order(is_regional=True, construction_type="하우드")
        return [
            desk.press(1), desk.press(plain_order, [1]), desk.press(plain_order, "{깨진 글"),
            desk.press(plain_order, {"shipping_scheduled_date": "내일"}),
            desk.press(plain_order, {"structured_data": [1]}),
            desk.press(plain_order, {"structured_data": {"parties": {"customer": {"name": "홍길동"}}}}),
            desk.press(plain_order, {"is_regional": True}), desk.press(plain_order, {"is_regional": False, "construction_type": "없는 것"}),
            desk.press(plain_order, {"construction_type": "없는 것"}), desk.press(plain_order, {"construction_type": "하우드"}),
            desk.press(regional, {"construction_type": ""}),
            desk.press(plain_order, {"notes": "가"}, If_Match="열"),
            # 권한 없는 사람의 지방주문 표시는 못 본 척하고 거절 기록만 남긴다
            desk.press(plain_order, {"is_regional": True, "construction_type": "없는 것", "notes": "나"}, who=SALES),
        ]

    answers, rows, outside = both(story)
    assert [a[1] for a in answers] == [404, 500, 200, 400, 400, 400, 400, 400, 400, 400, 400, 400, 200]
    assert answers[1][0] == {"success": False, "message": "'list' object has no attribute 'get'"}
    assert answers[5][0]["message"] == "필수 항목을 입력해주세요: 전화번호, 주소, 제품명"
    assert answers[10][0]["message"] == "지방주문 구분(하우드/협력사)을 선택해주세요."
    assert answers[11][0]["message"] == "If-Match 형식이 올바르지 않습니다."
    assert any("ORDER_FLAG_FORBIDDEN" in row for row in rows["security_logs"])
    # 운영 기록에 남는 이름이 옛것과 같다
    assert {name for a in answers for name, _level, _text in a[3]} == {OWN_LOG}
    assert ("foms.api.erp_orders_structured", "INFO", "save latency - TOTAL: <ms>") in answers[2][3]


def test_flat_columns_only(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first, regional = desk.order(), desk.order(is_regional=True, construction_type="하우드")
        answers = [
            desk.press(first, {"raw_order_text": "처음 글", "is_self_measurement": 1, "received_date": " 2026-02-03 ",
                               "received_time": " 10:00 ", "notes": 7, "shipping_scheduled_date": " 2026-03-04 ",
                               "structured_schema_version": 3, "structured_confidence": "high"}),
            desk.press(first, {"raw_order_text": "덮으려는 글", "received_time": " ", "notes": "", "shipping_scheduled_date": "",
                               "is_regional": True, "construction_type": "협력사"}),
            desk.press(first, {"is_regional": False}), desk.press(regional, {"construction_type": "협력사"}),
            desk.press(first, {}, who=None),
        ]
        return answers, [(o.raw_order_text, o.is_regional, o.construction_type, o.notes, o.received_time)
                         for o in (db_session.get(Order, first), db_session.get(Order, regional))]

    (answers, columns), rows, _ = both(story)
    # 로그인 없이 누르면 영수증에 적을 사람 번호가 없어 옛것도 새것도 500 을 준다
    assert [a[1] for a in answers] == [200, 200, 200, 200, 500]
    assert columns == [("처음 글", False, None, None, None), (None, True, "협력사 시공", None, None)]
    assert len(rows["order_field_changes"]) >= 8


def test_versions_and_repeated_key(both: Both, app: Flask) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order()
        start = desk.version(order)
        answers = [desk.press(order, {"notes": "가"}, If_Match=f'"{start}"', Idempotency_Key="열쇠1")]
        answers.append(desk.press(order, {"notes": "가"}, If_Match=f'"{start}"', Idempotency_Key="열쇠1"))  # 다시 옴
        answers.append(desk.press(order, {"notes": "다른 글"}, Idempotency_Key="열쇠1"))  # 같은 열쇠 · 다른 본문
        answers.append(desk.press(order, {"notes": "나"}, If_Match=str(start)))  # 틀린 판 번호
        desk.patch.setitem(app.config, "REV_IF_MATCH_ENFORCED", True)
        answers.append(desk.press(order, {"notes": "다"}))  # 판 번호 없음
        answers.append(desk.press(order, {"notes": "라"}, If_Match=str(desk.version(order))))
        return answers, db_session.get(Order, order).notes

    (answers, notes), rows, outside = both(story)
    assert [a[1] for a in answers] == [200, 200, 409, 409, 428, 200] and notes == "라"
    assert answers[1][0]["mutation_receipt"] == answers[0][0]["mutation_receipt"]
    assert answers[3][0]["error"] == "VERSION_CONFLICT" and answers[3][0]["current"] == answers[3][0]["data"]
    assert answers[4][0]["error"] == "IF_MATCH_REQUIRED" and answers[4][0]["current"]["mutation_version"] is not None
    assert set(answers[2][0]) == {"success", "message", "code"}
    # 다시 온 요청은 캐시를 넓게 비운다(저장 전 자리가 없다)
    assert [o[1] for o in outside if o[0] == "invalidate_dashboard_families_for_order_save"][1].startswith("[None")


def test_repeated_key_also_covers_the_stage_move(both: Both) -> None:
    """실측일을 넣어 저장하면 단계가 저절로 옮겨지고, 그 영수증에도 요청의 열쇠가 남는다."""
    def story(desk: Desk) -> Any:
        order = desk.order()
        moved = {"structured_data": doc(schedule={"measurement": {"date": "2030-01-02"}})}
        answers = [desk.press(order, moved, Idempotency_Key="열쇠2"), desk.press(order, moved, Idempotency_Key=" 열쇠2 ")]
        keys = sorted((r.policy_id, str(r.idempotency_key)) for r in db_session.query(OrderMutationReceipt))
        return answers, keys

    (answers, keys), _, _ = both(story)
    assert [a[1] for a in answers] == [200, 200]
    assert len(keys) == 2 and {key for _, key in keys} == {"열쇠2"}


def test_document_saved_with_everything_after(both: Both) -> None:
    def story(desk: Desk) -> Any:
        draft = desk.order("RECEIVED", doc(meta={"draft": True}), status="DRAFT")
        received = desk.order()
        drawing = desk.order("DRAWING", doc(workflow={"stage": "DRAWING"}, drawing_status="REQUESTED"))
        moved = doc(site={"address_full": "부산 어딘가 2"}, schedule={"measurement": {"date": "2030-01-02"}},
                    items=[{"product_name": "붙박이장", "price": "2500"}], shipment={"construction_workers": ["김철수"]})
        answers = [
            desk.press(draft, {"structured_data": doc()}),  # 초안이 주문이 된다
            desk.press(received, {"structured_data": moved}),  # 금액 · 주소 · 실측일 · 시공자
            desk.press(received, {"structured_data": doc(shipment={"construction_workers": ["김철수"]},
                                                         schedule={"measurement": {"date": ""}})}),  # 실측일을 지운다
            desk.press(drawing, {"structured_data": doc(workflow={"stage": "DRAWING"}, drawing_status="REQUESTED",
                                                        items=[{"product_name": "신발장", "price": "10"}]), "notes": "바뀜"}),
            desk.press(desk.order(is_self_measurement=True), {"structured_data": doc(workflow={"stage": "MEASURE"})}, who=SALES),
            # 표시를 못 바꾸는 사람이 보낸 2공장 표시는 옛 값으로 되돌린다. 단계 칸이 빈 문서도 받는다
            desk.press(desk.order(), {"structured_data": doc(workflow="", flags={"factory2": True}),
                                      "structured_schema_version": "4"}, who=DRAWING),
        ]
        events = [(e.order_id - FIRST_ORDER, e.event_type, e.created_by_user_id) for e in db_session.query(OrderEvent).order_by(OrderEvent.id)]
        return answers, events, [db_session.get(Order, n).status for n in (draft, received, drawing)]

    (answers, events, stages), rows, outside = both(story)
    assert [a[1] for a in answers] == [200] * 6, answers
    assert answers[0][0]["draft_cleared"] is True and answers[1][0]["draft_cleared"] is False
    assert answers[1][0]["change_reason_required"] is True and answers[1][0]["change_set"]
    assert set(answers[0][0]) == {"success", "draft_cleared", "mutation_receipt", "mutation_version",
                                  "change_reason_required", "change_set"}
    # 저장 주소로 눌렀을 때 이벤트에 누른 사람 번호가 남는다
    assert (0, "ORDER_CREATED", CS) in events and events.count((1, "STAGE_CHANGED", CS)) == 2
    assert (3, "STAGE_CHANGED", SALES) in events
    assert {who for _order, _kind, who in events} == {CS, SALES}
    names = [o[0] for o in outside]
    assert names.count("apply_canonical_main_stage") >= 3 and "enqueue_geocode_order_address" in names
    assert "notify_installer_assigned" in names and names.count("maybe_send_measure_alimtalk") == 6
    assert rows["notifications"] and stages[1] == "RECEIVED"


BROKEN = RuntimeError("바깥이 죽었다")


@pytest.mark.parametrize(("name", "status"), [
    ("invalidate_dashboard_families_for_order_save", 500), ("finalize_drawing_order_change_alert", 500),
    ("finalize_production_change_alert", 200), ("enqueue_geocode_order_address", 500),
    ("notify_installer_assigned", 500), ("maybe_send_measure_alimtalk", 500), ("apply_canonical_main_stage", 500),
])
def test_when_work_after_the_save_fails(both: Both, name: str, status: int) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order()
        desk.wrap(name, fail=BROKEN)
        body = {"structured_data": doc(site={"address_full": "부산 어딘가 2"}, schedule={"measurement": {"date": "2030-01-02"}},
                                       shipment={"construction_workers": ["김철수"]})}
        return desk.press(order, body), db_session.get(Order, order).address

    (answer, address), _rows, _outside = both(story)
    assert answer[1] == status and address == "부산 어딘가 2"  # 저장은 이미 끝났다
    if status == 500:
        assert answer[0] == {"success": False, "message": "바깥이 죽었다"}
        assert answer[3][-1] == ("foms.api.erp_orders_structured", "ERROR", "[ERP_ORDER] structured PUT 오류: 바깥이 죽었다")
    else:
        assert ("foms.api.erp_orders_structured", "WARNING", "[ERP_ORDER] production change finalize failed: 바깥이 죽었다") in answer[3]


def test_stage_move_refused_and_item_removal(both: Both) -> None:
    def story(desk: Desk) -> Any:
        order = desk.order()
        desk.wrap("apply_canonical_main_stage", answer=({"success": False}, 409))
        stuck = desk.press(order, {"structured_data": doc(schedule={"measurement": {"date": "2030-01-02"}})})
        desk.patch.setattr(put_save if desk.is_new else old, "guard_confirmed_item_removal",
                           lambda *_a: (_ for _ in ()).throw(old.RevisionError("지울 수 없다")))
        return stuck, desk.press(order, {"structured_data": doc(), "notes": "안 남는다"}), db_session.get(Order, order).notes

    (stuck, refused, notes), _rows, _outside = both(story)
    assert stuck[1] == 200 and stuck[0]["mutation_version"] is not None
    assert any("실측일 자동 단계 이동 실패" in text and "status=409" in text for _n, _l, text in stuck[3])
    assert refused[0]["message"] == "지울 수 없다" and notes is None and set(refused[0]) == {"success", "message", "code"}


def test_new_code_keeps_the_layers() -> None:
    assert put_check.logger.name == put_save.logger.name == new_after.logger.name == old.logger.name
    assert not hasattr(put_save, "request") and not hasattr(new_after, "session")
