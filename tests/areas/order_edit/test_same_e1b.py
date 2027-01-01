"""주문 고치기 화면을 열고 저장하는 새 코드가 옛 코드와 같은 답 · 화면 값 · SQL 을 내는지 나란히 돌려 본다."""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import datetime
from typing import Any

import pytest
from flask import Flask, g, get_flashed_messages, make_response, session
from sqlalchemy import event

from db import db_session, engine
from foms.areas.order_edit.routes import page as new
from foms.areas.order_edit.service import save_edit, view_context as new_context
from foms.areas.order_edit.service.bootstrap import build_erp_order_bootstrap
from foms.core.area import one_job
from foms.services import order_edit_view_context as old_context
from foms.services.common import dashboard_cache
from foms.services.integrations.naver_commerce.constants import LINKED_MARKER_KEY, SOURCE_MARKER
from foms.services.jobs import queue
from foms.services.orders.order_create import CREATED_EVENT
from foms.services.orders.regional_missing_orders import MISSING_ORDERS_RETURN_TO
from foms.web.orders import edit as old
from models import DomainSideEffectOutbox, ExternalOrderLink, Order, OrderEvent, OrderFieldChange, SecurityLog, User
from tests.support.item_construction_seed import FLAG, UID_A, seed_sd
from tests.support.new_names import find

ORDER, PERSON = 1_190_001, 1_090_001
SCRIPT = {"X-Requested-With": "XMLHttpRequest"}
CHECKS = ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent",
          "regional_order_upload", "regional_cargo_sent", "regional_construction_info_sent")
#: 저장 단추를 눌렀을 때 화면이 보내는 칸. 심은 주문과 값이 같다.
FORM = {"received_date": "2026-01-01", "customer_name": "김철수", "phone": "010-0000-0000", "address": "서울 1",
        "product": "장", "status": "RECEIVED"}
#: 돌릴 때마다 달라지는 때와 묶음 번호.
_VARIES = re.compile(r"\d{4}-\d\d-\d\d[T ]\d\d:\d\d(:\d\d(\.\d+)?)?(\+\d\d:\d\d)?|datetime\.datetime\([^)]*\)"
                     r"|[0-9a-f]{8}(-[0-9a-f]{4}){3}-[0-9a-f]{12}")

View = tuple[int, str | None, str]
PAIR = (old.edit_order, new.edit_order)


def plain(value: Any) -> str:
    """견줄 글. 주문은 칸마다의 값으로 풀고, 돌릴 때마다 달라지는 것은 지운다."""
    if isinstance(value, Order):
        value = {column.name: getattr(value, column.name) for column in Order.__table__.columns}
    if isinstance(value, dict):
        return "{" + ", ".join(f"{name!r}: {plain(value[name])}" for name in sorted(value, key=str)) + "}"
    return _VARIES.sub("<그때그때>", repr(value))


@contextmanager
def watched(log: list[str]) -> Iterator[None]:
    """안에서 나간 SQL 과 커밋 · 되감기를 차례대로 적는다."""
    def ran(_conn: Any, _cursor: Any, statement: str, values: Any, _context: Any, _many: bool) -> None:
        log.append(f"{statement} {plain(values)}")

    def committed(_conn: Any) -> None:
        log.append("커밋")

    def undone(_conn: Any) -> None:
        log.append("되감기")

    hooks = (("after_cursor_execute", ran), ("commit", committed), ("rollback", undone))
    for name, hook in hooks:
        event.listen(engine, name, hook)
    try:
        yield
    finally:
        for name, hook in hooks:
            event.remove(engine, name, hook)


def forget() -> None:
    """시험 주문과 거기 딸린 줄을 지운다."""
    db_session.remove()
    events = db_session.query(OrderEvent.id).filter(OrderEvent.order_id == ORDER)
    db_session.query(DomainSideEffectOutbox).filter(DomainSideEffectOutbox.order_event_id.in_(events)).delete()
    for table in Order.metadata.sorted_tables:  # 남은 일정 줄이 있으면 다음에 돌린 것이 바뀐 날로 보지 않는다
        if "order_id" in table.c:
            db_session.execute(table.delete().where(table.c.order_id == ORDER))
    db_session.query(Order).filter(Order.id == ORDER).delete()
    db_session.query(SecurityLog).filter(SecurityLog.user_id == PERSON).delete()


class Desk:
    """같은 주문을 옛 코드와 새 코드로 한 번씩 열고 저장해 보는 자리."""

    def __init__(self, app: Flask, monkeypatch: pytest.MonkeyPatch) -> None:
        self.app, self.columns, self.log = app, {}, []
        self.screens: list[tuple[str, dict[str, Any]]] = []
        db_session.add(User(id=PERSON, username="same_e1b", password="x", name="홍길동", role="ADMIN", team="CS"))
        db_session.commit()

        def draw(template: str, **values: Any) -> str:
            self.screens.append((template, {name: plain(value) for name, value in values.items()}))
            return "그린 화면"

        def locate(order_id: int) -> None:
            self.log.append(f"위치 찾기 {order_id}")

        def clear(why: str) -> None:
            self.log.append(f"숫자 비우기 {why}")

        for module in (old, new):
            monkeypatch.setattr(module, "render_template", draw)
        for module in (old, queue):  # 새 코드는 문을 거쳐 queue 의 것을 부른다
            monkeypatch.setattr(module, "enqueue_geocode_order_address", locate)
        monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_caches_after_delete_transition", clear)

    def person(self, role: str, team: str | None) -> None:
        db_session.query(User).filter(User.id == PERSON).update({"role": role, "team": team})
        db_session.commit()

    def order(self, **changed: Any) -> None:
        """시험할 주문의 칸을 정한다. 한 번 돌릴 때마다 이 값으로 새로 심는다."""
        self.columns = {**FORM, "is_erp_order": False, **changed}

    def _seed(self) -> None:
        forget()
        db_session.add(Order(id=ORDER, **self.columns))
        db_session.add(OrderEvent(order_id=ORDER, event_type=CREATED_EVENT, payload={}, created_by_user_id=PERSON,
                                  created_at=datetime(2026, 1, 1, 3, 0)))
        db_session.commit()
        db_session.remove()

    def both(self, query: str = "", form: dict[str, Any] | None = None,
             headers: dict[str, str] | None = None) -> tuple[View, list[tuple[str, str]]]:
        """둘을 돌려 답 · 안내 글 · 화면에 넘긴 값 · SQL · 남은 줄이 같은지 보고 (답, 안내 글)을 준다."""
        seen = []
        for code in PAIR:
            self._seed()
            self.log, self.screens = [], []
            method = "GET" if form is None else "POST"
            with self.app.test_request_context(f"/edit/{ORDER}{query}", method=method, data=form, headers=headers):
                session["user_id"] = PERSON
                g.current_user = db_session.get(User, PERSON)
                with watched(self.log):
                    answer = make_response(code(ORDER))
                view = answer.status_code, answer.headers.get("Location"), answer.get_data(as_text=True)
                told = get_flashed_messages(with_categories=True)
            db_session.remove()
            seen.append((view, told, self.screens, self.log, self._left()))
        assert {name for name, _ in seen[0][2]} <= {"orders/edit_order.html"}
        assert {name for name, _ in seen[1][2]} <= {"order_edit/edit_order.html"}
        assert len(seen[0][2]) == len(seen[1][2])
        # 템플릿 길은 바로 위에서 보았으니, 아래에서는 화면에 넘긴 값만 견준다
        seen = [(*one[:2], [values for _, values in one[2]], *one[3:]) for one in seen]
        for was, now in zip(*seen, strict=True):
            assert now == was
        return view, told

    @staticmethod
    def _left() -> list[str]:
        """돌리고 난 뒤 DB 에 남은 주문과 기록."""
        changes = db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == ORDER).order_by(OrderFieldChange.id)
        logs = db_session.query(SecurityLog).filter(SecurityLog.user_id == PERSON).order_by(SecurityLog.id)
        rows = [(row.path, row.before_value, row.after_value, row.op, row.actor_user_id) for row in changes]
        rows += [(row.message, row.action, row.target_id, row.detail) for row in logs]
        return [plain(db_session.get(Order, ORDER)), *map(plain, rows)]

    def paths(self) -> set[str]:
        """마지막에 돌린 것이 남긴 기록의 칸 이름."""
        return {row.path for row in db_session.query(OrderFieldChange).filter(OrderFieldChange.order_id == ORDER)}

    def saved(self) -> Order:
        return db_session.get(Order, ORDER)


@pytest.fixture
def desk(app: Flask, monkeypatch: pytest.MonkeyPatch) -> Iterator[Desk]:
    yield Desk(app, monkeypatch)
    forget()
    db_session.query(User).filter(User.id == PERSON).delete()
    db_session.commit()


def document(stage: str = "MEASURE", **more: Any) -> dict[str, Any]:
    """ERP 주문의 문서 하나."""
    return {"workflow": {"stage": stage}, "parties": {"customer": {"name": "이영희", "phone": "010-1111-1111"}},
            "site": {"address_full": "서울 2"}, "items": [{"uid": UID_A, "product_name": "장"}], **more}


# ---- 화면 열기

@pytest.mark.parametrize("query", ["", "?return_to=" + MISSING_ORDERS_RETURN_TO, "?return_to=erp_dashboard",
                                   "?return_to=%20모름%20", "?search=김&status=RECEIVED&page=2"])
@pytest.mark.parametrize("erp", [False, True])
def test_open(desk: Desk, query: str, erp: bool) -> None:
    desk.order(is_erp_order=erp, structured_data=document() if erp else None, options='{"제품명": "장"}')
    view, _ = desk.both(query)
    template, values = desk.screens[0]
    assert (view[0], template, len(desk.screens)) == (200, "order_edit/edit_order.html", 1)
    assert values["erp_order_active"] == repr(erp)
    assert ("regional-missing-orders" in values["mobile_shell_back_href"]) == (MISSING_ORDERS_RETURN_TO in query)
    assert "홍길동" in values["order_creator"]


def test_open_old_address_moves(desk: Desk) -> None:
    desk.order()
    view, _ = desk.both("?open=erp-beta&page=2")
    assert view[0] == 302 and "open=erp-order" in view[1]
    desk.both("?open=erp-beta", {**FORM})


@pytest.mark.parametrize("form", [None, FORM])
def test_no_such_order(desk: Desk, form: dict[str, str] | None) -> None:
    desk.order(deleted_at="2026-01-02 00:00:00", status="DELETED")
    view, told = desk.both(form=form)
    assert view[0] == 302 and told == [("error", "주문을 찾을 수 없거나 이미 삭제되었습니다.")]


@pytest.mark.parametrize(("role", "team"), [
    ("ADMIN", None), ("STAFF", "CS"), ("STAFF", "SALES"), ("MANAGER", "SHIPMENT"), ("STAFF", "SHIPMENT"),
    ("STAFF", "DRAWING"), ("STAFF", None), ("VIEWER", "CS"),
])
@pytest.mark.parametrize("form", [None, FORM])
@pytest.mark.parametrize("erp", [False, True])
def test_who_may_edit(desk: Desk, role: str, team: str | None, form: dict[str, str] | None, erp: bool) -> None:
    desk.person(role, team)
    desk.order(is_erp_order=erp, structured_data=document() if erp else None)
    view, told = desk.both(form=form)
    shut = erp and team in ("SHIPMENT", "DRAWING", None) and role != "ADMIN" and not (team == "SHIPMENT" and form is None)
    assert any("수정 권한이 없습니다" in text for _, text in told) == shut
    if form is None and view[0] == 200:
        assert desk.screens[0][1]["erp_construction_only"] == repr(erp and team == "SHIPMENT")


@pytest.mark.parametrize("team", ["SHIPMENT", "CS"])
@pytest.mark.parametrize("kind", ["partial", "plain", "all_done"])
@pytest.mark.parametrize("flag", ["0", "1"])
def test_pick_a_construction_day(desk: Desk, monkeypatch: pytest.MonkeyPatch, team: str, kind: str, flag: str) -> None:
    monkeypatch.setenv(FLAG, flag)
    desk.person("STAFF", team)
    desk.order(is_erp_order=True, status="CONSTRUCTION", structured_data=seed_sd("CONSTRUCTION", kind))
    desk.both()
    picks = desk.screens[0][1]["erp_construction_dates"] != "[]"
    assert picks == (team == "SHIPMENT" and kind != "plain" and flag == "1")


# ---- 저장하기

@pytest.mark.parametrize("headers", [None, SCRIPT])
@pytest.mark.parametrize("query", ["", "?return_to=" + MISSING_ORDERS_RETURN_TO])
@pytest.mark.parametrize("changed", [
    {}, {"status": "MEASURE"}, {"address": "부산 3"}, {"phone": "010-2222-2222"}, {"is_cabinet": "on"},
    {"option_type": "direct", "direct_color": "흰색"}, {"option_type": "online", "options_online": "검정"},
    {"notes": "메모", "received_time": "10:00", "completion_date": "2026-02-02", "manager_name": "이영희",
     "measurement_date": "2026-01-05", "measurement_time": "11:00", "scheduled_date": "2026-01-20",
     "as_received_date": "2026-03-01", "as_completed_date": "2026-03-02", "shipping_scheduled_date": "2026-01-19",
     "payment_amount": "120000", "is_self_measurement": "on", "received_date": "2026-01-03", "product": "문"},
    {"referrer": "http://localhost/orders?page=2"}, {"referrer": "http://example.com/"},
])
@pytest.mark.parametrize("erp", [False, True])
def test_save(desk: Desk, changed: dict[str, str], query: str, headers: dict[str, str] | None, erp: bool) -> None:
    desk.order(is_erp_order=erp, structured_data=document() if erp else None)
    view, told = desk.both(query, {**FORM, **changed}, headers)
    assert told[-1] == ("success", "주문이 성공적으로 수정되었습니다.")
    assert view[0] == (200 if headers else 302) and "숫자 비우기 order_edit_form" in desk.log
    for name in ("address", "status", "notes", "product", "completion_date", "as_received_date"):
        assert getattr(desk.saved(), name) == {**FORM, **changed}.get(name, getattr(desk.saved(), name))
    assert (f"위치 찾기 {ORDER}" in desk.log) == ("address" in changed or erp)


@pytest.mark.parametrize("site", [None, {}, {"address_full": "서울 1"}, {"address_full": "서울 2"}, {"address_main": "서울 1"}])
@pytest.mark.parametrize("address", ["서울 1", "부산 3"])
def test_address_and_map_point(desk: Desk, site: Any, address: str) -> None:
    """문서의 주소만 어긋나 있던 주문도 좌표를 비우고 위치를 다시 찾는다."""
    desk.order(is_erp_order=True, lat=37.5, lng=127.0, structured_data=document(site=site))
    desk.both(form={**FORM, "address": address})
    asked = f"위치 찾기 {ORDER}" in desk.log
    assert asked == (desk.saved().lat is None)
    assert asked or address == "서울 1"


@pytest.mark.parametrize("was", [None, False, True])
@pytest.mark.parametrize("shelf", [None, "RECEIVED", "IN_PRODUCTION"])
@pytest.mark.parametrize("form", [{}, {"is_cabinet": "on"}])
def test_cabinet_mark(desk: Desk, was: bool | None, shelf: str | None, form: dict[str, str]) -> None:
    desk.order(is_cabinet=was, cabinet_status=shelf)
    desk.both(form={**FORM, **form})
    assert desk.saved().cabinet_status == ((shelf or "RECEIVED") if form else None)
    assert ("cabinet_status" in desk.paths()) == (desk.saved().cabinet_status != shelf)
    assert ("is_cabinet" in desk.paths()) == (bool(was) != bool(form))


@pytest.mark.parametrize("team", ["CS", "DRAWING"])
@pytest.mark.parametrize("regional", [False, True])
@pytest.mark.parametrize("sent", [(), CHECKS[:1], CHECKS[3:], CHECKS])
def test_regional_checklist(desk: Desk, team: str, regional: bool, sent: tuple[str, ...]) -> None:
    desk.person("STAFF", team)
    desk.order(is_regional=regional, construction_type="하우드 시공", **{CHECKS[0]: True, CHECKS[5]: True})
    kind = {"is_regional": "on", "construction_type": "하우드 시공"} if regional else {}
    desk.both(form={**FORM, "notes": "새 메모", **kind, **dict.fromkeys(sent, "on")})
    left = {name for name in CHECKS if getattr(desk.saved(), name)}
    assert left == (set(sent) if regional else {CHECKS[0], CHECKS[5]})
    assert desk.paths() & set(CHECKS) == left ^ {CHECKS[0], CHECKS[5]}


@pytest.mark.parametrize("logistics", ["NONE", "SCHEDULED", "SHIPPING_PENDING", "IN_TRANSIT", "모름"])
@pytest.mark.parametrize("status", ["PRODUCTION", "CONSTRUCTION", "CS", "AS_RECEIVED"])
def test_status_closes_shipping_first(desk: Desk, logistics: str, status: str) -> None:
    sd = document("CONSTRUCTION", shipment={"logistics_status": logistics})
    desk.order(is_erp_order=True, status="PRODUCTION", erp_stage_code="PRODUCTION", structured_data=sd)
    desk.both(form={**FORM, "status": status})


@pytest.mark.parametrize("error", [ValueError("잘못"), RuntimeError("고장"), KeyError("칸")])
@pytest.mark.parametrize("headers", [None, SCRIPT])
@pytest.mark.parametrize("name", ["김철수", ""])
def test_save_goes_wrong(desk: Desk, monkeypatch: pytest.MonkeyPatch, error: Exception, headers: Any, name: str) -> None:
    """저장하다 오류가 나면 모두 되감고, 화면이면 처음 열 때와 똑같이 다시 그린다."""
    def broken(*_args: Any, **_values: Any) -> None:
        raise error

    for module in (old, save_edit):
        monkeypatch.setattr(module, "record_field_changes", broken)
    desk.order(customer_name=name, options='{"option_type": "online", "online_options_summary": "흰색"}')
    view, told = desk.both(form={**FORM, "customer_name": "이영희", "product": "문"}, headers=headers)
    assert (view[0], desk.saved().product, len(desk.screens)) == (200, "장", 0 if headers else 1)
    assert "커밋" not in desk.log and "되감기" in desk.log and told[0][0] == "error"
    assert told[0][1] == ("입력 데이터 오류가 있습니다." if isinstance(error, ValueError)
                          else "주문을 저장하지 못했습니다. 고친 내용을 다시 적고 저장해 주세요.")
    if not headers:
        drawn = desk.screens[0]
        assert drawn[1]["online_options"] == "'흰색'"
        desk.both()
        assert drawn == desk.screens[0]


def test_save_stands_when_clearing_fails(desk: Desk, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture) -> None:
    def broken(_why: str) -> None:
        raise RuntimeError("비우지 못함")

    monkeypatch.setattr(dashboard_cache, "invalidate_dashboard_caches_after_delete_transition", broken)
    desk.order()
    with caplog.at_level(logging.WARNING):
        _, told = desk.both(form={**FORM, "product": "문"})
    assert told[0][0] == "success" and desk.saved().product == "문"
    assert [row.getMessage() for row in caplog.records].count("post order edit dashboard cache invalidate failed") == 2


# ---- 화면에 넘길 값

def person(role: str = "ADMIN", team: str | None = "CS", number: Any = PERSON) -> User:
    return User(id=number, username="x", name="홍길동", role=role, team=team, is_active=True)


def same_values(app: Flask, was: Callable[..., Any], now: Callable[..., Any], user: User | None, **columns: Any) -> Any:
    """저장하지 않은 주문을 둘에 넣어 값과 SQL 이 같은지 보고 새 코드의 답을 준다."""
    seen = []
    for code in (was, now):
        db_session.remove()
        order, log = Order(id=ORDER, **{**FORM, "is_erp_order": True, **columns}), []
        with app.app_context(), one_job(), watched(log):
            try:
                answer = code(order, user=user)
            except Exception as error:
                answer = type(error).__name__, str(error)
        seen.append((plain(answer if not isinstance(answer, dict) else {**answer, "order": plain(order)}), log))
    assert seen[0] == seen[1]
    db_session.remove()
    return answer


CONTEXT = (old_context.build_order_edit_get_context, new_context.build_order_edit_get_context)
BOOTSTRAP = (find(old, "_build_erp_order_bootstrap"), build_erp_order_bootstrap)


@pytest.mark.parametrize("options", [
    None, "", "그냥 글", " ", "[1]", "3", "null", '"글"', "{}", '{"모름": 1}', "{잘못",
    *(json.dumps(value, ensure_ascii=False) for value in (
        {"option_type": "online", "online_options_summary": "흰색"}, {"option_type": "online"}, {"option_type": "direct"},
        {"option_type": "direct", "details": {"color": "흰색", "quote": 0, "모름": 1}}, {"option_type": "direct", "details": 3},
        {"option_type": "direct", "details": "color"}, {"option_type": None}, {"product_name": "장", "제품명": "문"},
        {"제품명": "장", "규격": "1", "내부": "2", "색상": "3", "상세옵션": "4", "손잡이": "5", "기타": "6", "견적내용": None},
    )),
])
@pytest.mark.parametrize("erp", [False, True])
def test_context_options(app: Flask, options: str | None, erp: bool) -> None:
    same_values(app, *CONTEXT, person(), options=options, is_erp_order=erp, structured_data=document() if erp else None)


@pytest.mark.parametrize("user", [None, person(), person("STAFF", "SALES"), person("STAFF", "DRAWING"), person("VIEWER", None)])
@pytest.mark.parametrize("erp", [False, True])
@pytest.mark.parametrize("more", [
    None, {}, {"drawing_status": "CONFIRMED"}, {"drawing_status": "TRANSFERRED"}, {"drawing_status": "모름"},
])
def test_context_drawing(app: Flask, user: User | None, erp: bool, more: dict[str, Any] | None) -> None:
    files = {"drawing_current_files": [{"key": "a", "filename": "a.png"}, {"key": "b", "filename": "b.png"}]}
    sd = None if more is None else document(**files, **more)
    answer = same_values(app, *CONTEXT, user, is_erp_order=erp, status="MEASURE", structured_data=sd)
    assert (answer["erp_bootstrap"] is None) == (not erp)
    assert (answer["measure_done_cta"] is None) == (not erp or user is None)
    if more == {"drawing_status": "CONFIRMED"} and erp:
        assert answer["ok_scope"] and answer["confirm_result"]
        assert answer["can_cancel_items"] == (user is not None and user.role != "VIEWER")


def test_context_shows_the_document_values(app: Flask) -> None:
    answer = same_values(app, *CONTEXT, person(), structured_data=document())
    assert answer["order"].customer_name == "이영희"


@pytest.mark.parametrize("user", [None, person(), person("STAFF", "SALES"), person("STAFF", "DRAWING", None),
                                  person("STAFF", None, "번호 아님")])
@pytest.mark.parametrize("sd", [
    None, {}, document(), document(source=SOURCE_MARKER), document(**{LINKED_MARKER_KEY: True}), document(source="다른 곳"),
    seed_sd("CONSTRUCTION", "partial"), document(as_drawing={"rounds": [{"files": [], "drafts": [{"key": "a"}]}]}),
])
def test_bootstrap(app: Flask, user: User | None, sd: dict[str, Any] | None) -> None:
    answer = same_values(app, *BOOTSTRAP, user, structured_data=sd, structured_updated_at=datetime(2026, 1, 2, 3, 4, 5))
    assert ("attachment_permissions" in answer) == (user is not None)
    assert ("naver_origin" in answer) == bool(sd and (sd.get("source") == SOURCE_MARKER or sd.get(LINKED_MARKER_KEY)))
    assert answer["structured_updated_at"] == "2026-01-02 03:04:05"
    assert "drafts" not in plain(answer["structured_data"])


@pytest.mark.parametrize("user", [None, person(), person("STAFF", "CS")])
def test_bootstrap_links_to_naver_work(desk: Desk, monkeypatch: pytest.MonkeyPatch, user: User | None) -> None:
    """네이버에서 온 주문이면 관리자에게만 네이버 작업 화면 주소를 준다."""
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_ENABLED", "1")
    monkeypatch.setenv("FOMS_NAVER_WORKBENCH_COHORT", "all")
    desk.order()
    desk._seed()
    db_session.add(ExternalOrderLink(channel="NAVER", external_id="same-e1b", order_id=ORDER, raw_snapshot={}))
    db_session.commit()
    with desk.app.test_request_context():
        answer = same_values(desk.app, *BOOTSTRAP, user, structured_data=document(source=SOURCE_MARKER))
        assert bool(answer["naver_origin"]["workbench_url"]) == (user is not None and user.role == "ADMIN")


@pytest.mark.parametrize("columns", [
    {}, {"raw_order_text": "글", "notes": "메모", "received_time": "10:00", "is_regional": True, "is_self_measurement": True,
         "construction_type": "하우드 시공", "shipping_scheduled_date": "2026-01-19", "mutation_version": 3,
         "structured_schema_version": 2, "structured_confidence": "high"},
    {"received_date": None},
])
def test_bootstrap_columns(app: Flask, columns: dict[str, Any]) -> None:
    answer = same_values(app, *BOOTSTRAP, None, **columns)
    assert answer["mutation_version"] == columns.get("mutation_version")
    assert answer["received_date"] == columns.get("received_date", "2026-01-01") or answer["received_date"] == ""
