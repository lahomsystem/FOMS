"""주문 등록 화면의 새 주소가 옛 주소와 같은 화면 값 · 같은 알림 글 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import datetime
import io
import json
import logging
import uuid
from collections.abc import Callable
from typing import Any

import pytest
from flask import (
    Flask,
    g,
    get_flashed_messages,
    make_response,
    render_template,
    session,
)
from sqlalchemy.orm import Session

from db import db_session, engine
from foms.areas.order_new.routes import page as new
from foms.areas.order_new.service import page_form
from foms.core.area import one_job
from foms.platform import area_switch
from foms.services.orders.estimate_defaults import (
    ERP_DRAFT_PLACEHOLDER_CUSTOMER,
    ERP_DRAFT_PLACEHOLDER_PHONE,
    ERP_DRAFT_PLACEHOLDER_PRODUCT,
)
from foms.web.orders import listing as old
from models import Base, Order, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain

STAFF, ADMIN, SELLER, BUILDER, GONE = 870_001, 870_002, 870_003, 870_004, 870_005
FIRST_ORDER = 970_001
PEOPLE = [(STAFF, "홍길동", "STAFF", "CS", True), (ADMIN, "김철수", "ADMIN", None, True), (SELLER, "이영희", "STAFF", "SALES", True),
          (BUILDER, " 시공이 ", "STAFF", "CONSTRUCTION", True), (GONE, "떠난이", "STAFF", "SALES", False),
          (870_006, "이영희", "STAFF", "SALES", True), (870_007, "시공이", "STAFF", "CONSTRUCTION", True), (870_008, " ", "ADMIN", "CONSTRUCTION", True),
          (870_009, "공장이", "ADMIN", "CONSTRUCTION", True)]
NEEDED = ("customer_name", "phone", "address", "product")
PLAIN = {"customer_name": "손님", "phone": "010-0000-0000", "address": "-", "product": "장", "received_date": "2026-01-02"}
SHEET = {"parties": {"customer": {"name": " 손님 ", "phone": "010-0000-0000"}}, "site": {"address_main": "-서울 "},
         "items": [{"product_name": "붙박이장", "price": "1,000"}]}
MOBILE = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 Mobile/15E148"}
ADD, HOME = "/add", "/"
Both = Callable[[Callable[["Desk"], Any]], tuple[Any, dict[str, list[str]]]]


def erp(sheet: Any = None, **form: str) -> dict[str, str]:
    """ERP 주문서 폼. ``sheet`` 가 글자면 그대로 싣는다."""
    text = sheet if isinstance(sheet, str) else json.dumps(SHEET if sheet is None else sheet, ensure_ascii=False)
    return {"create_mode": "erp_order ", "structured_data_json": text, **form}


class Desk:
    """빈 DB 에 사람을 심고 등록 화면을 열거나 저장하는 자리."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.log: list[str] = []
        self.drawn: list[tuple[str, dict[str, Any]]] = []
        patch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "1")
        # 스위치 값은 몇 초 동안 기억된다. 먼저 도는 옛것만 DB 에서 읽지 않게 둘 다 이미 읽은 것으로 둔다
        patch.setattr(area_switch, "_remembered", area_switch.Remembered(float("inf"), {}))
        for module in (old, new, page_form):
            patch.setattr(module, "now_kst", lambda: datetime.datetime(2026, 1, 2, 3, 4))
            patch.setattr(module, "get_today_kst", lambda: datetime.date(2026, 1, 3))
        for module in (old, new):
            patch.setattr(module, "render_template", self.draw)
        for number, name, role, team, is_active in PEOPLE:
            db_session.add(User(id=number, username=f"n2b_{number}", password="x", name=name, role=role, team=team, is_active=is_active))
        db_session.add(Order(id=FIRST_ORDER, received_date="2026-01-01", customer_name="앞손님", phone="010", address="서울", product="장"))
        db_session.commit()

    def draw(self, name: str, **values: Any) -> str:
        self.drawn.append((name.replace("order_new/", "orders/"), values))  # 새 템플릿은 폴더 이름만 다르다
        return render_template(name, **values)

    def call(self, user: int, url: str = ADD, **request: Any) -> tuple[int, str | None, str, list[Any]]:
        """``(상태 번호, 보내는 주소, 본문, 알림 글)`` 을 준다. 로그인 문지기는 옛것 · 새것이 같아 그 안쪽을 부른다."""
        db_session.remove()
        view: Any = (new if self.is_new else old).add_order
        with self.app.test_request_context(url, **request), one_job(), _Watch(self.log):
            session["user_id"], g.current_user = user, db_session.get(User, user)
            answer = make_response(view.__wrapped__.__wrapped__())
            flashed = get_flashed_messages(with_categories=True)
        self.log.append(f"끝나고 남은 것 {len(db_session.new)} {len(db_session.dirty)} {len(db_session.deleted)}")
        return answer.status_code, answer.headers.get("Location"), answer.get_data(as_text=True), flashed

    def save(self, form: dict[str, str], user: int = STAFF) -> tuple[str | None, list[Any]]:
        status, where, _, flashed = self.call(user, method="POST", data=form)
        assert status == (302 if where else 200)
        return where, flashed

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


@pytest.fixture
def both(app: Flask) -> Both:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · 틀에 넘긴 값 · SQL 과 커밋 · 되감는 차례가 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)
                answers = story(desk)
            seen.append((answers, desk.rows(), desk.drawn, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert plain(now) == plain(was)
        return seen[1][0], seen[1][1]

    return run


def failed(message: str) -> tuple[str, list[Any]]:
    return ADD, [("error", message)]


def test_open_page_on_pc(both: Both) -> None:
    def story(desk: Desk) -> Any:
        pages = [desk.call(STAFF), desk.call(STAFF, f"{ADD}?key=mine", method="HEAD", headers=MOBILE), desk.call(STAFF, f"{ADD}?open=erp-beta&b=2&a=1"),
                 desk.call(STAFF, f"{ADD}?open=erp-beta", method="HEAD")]
        return [page[:2] for page in pages], list(desk.drawn)

    (pages, drawn), _ = both(story)
    assert pages == [(200, None), (200, None), (302, f"{ADD}?a=1&b=2&open=erp-order"), (200, None)]
    assert [name for name, _ in drawn] == ["orders/add_order.html", "orders/wizard/wizard_shell.html", "orders/add_order.html"]
    assert drawn[0][1] == {"today": "2026-01-03", "current_time": "03:04"}


@pytest.mark.parametrize("query, step, key", [
    ("", 1, "new.0123456789abcdef"), ("?key=%20new.mine%20&step=3", 3, "new.mine"), ("?key=%20&step=9", 4, "new.0123456789abcdef"),
    ("?step=-2", 1, "new.0123456789abcdef"), ("?step=두번", 1, "new.0123456789abcdef")])
def test_open_wizard_on_phone(both: Both, query: str, step: int, key: str) -> None:
    def story(desk: Desk) -> Any:
        desk.patch.setattr(uuid, "uuid4", lambda: uuid.UUID("0123456789abcdef0123456789abcdef"))
        return desk.call(STAFF, ADD + query, headers=MOBILE)[0], list(desk.drawn)

    (status, drawn), _ = both(story)
    assert status == 200 and drawn == [("orders/wizard/wizard_shell.html", {
        "today": "2026-01-03", "current_time": "03:04", "draft_key": key, "initial_step": step,
        "wizard_sales_staff": ["공장이", "김철수", "이영희"], "wizard_construction_staff": ["시공이", "공장이"]})]


def test_wizard_opens_without_staff_list(both: Both) -> None:
    def story(desk: Desk) -> Any:
        def broken() -> Any:
            raise RuntimeError("DB 가 잠깐 끊김")

        for module in (old, new):
            desk.patch.setattr(module, "get_db", broken)
        return desk.call(STAFF, f"{ADD}?key=mine", headers=MOBILE)[0], list(desk.drawn)

    (status, drawn), _ = both(story)
    assert status == 200 and drawn[0][1]["wizard_sales_staff"] == drawn[0][1]["wizard_construction_staff"] == []


def test_save_plain_order(both: Both) -> None:
    dates = {name: f"2026-02-{day:02d}" for day, name in enumerate(
        ("received_date", "measurement_date", "completion_date", "scheduled_date", "as_received_date", "as_completed_date"), 1)}
    full = {**PLAIN, **dates, "received_time": "09:10", "measurement_time": "11:12", "notes": "비고", "manager_name": "김철수",
            "status": "MEASURED", "payment_amount": "1,234,000", "options_online": "온라인 옵션", "create_mode": "legacy"}
    direct = {"option_type": "direct", **{f"direct_{key}": f"값-{key}" for key in (
        "product_name", "standard", "internal", "color", "option_detail", "handle", "quote")}}

    def story(desk: Desk) -> Any:
        return [desk.save(full), desk.save({**PLAIN, **direct, "sales_owner_id": f" {SELLER} "}, ADMIN), desk.save(PLAIN)]

    answers, rows = both(story)
    assert answers == [(HOME, [("success", "주문이 성공적으로 추가되었습니다.")])] * 3
    assert "'payment_amount': 1234000" in rows["orders"][1] and "값-handle" in rows["orders"][2] and "온라인 옵션" in rows["orders"][1]
    assert [line for line in rows["security_logs"] if f"주문 #{FIRST_ORDER + 1} (손님) 추가 - 담당자: 홍길동" in line]


@pytest.mark.parametrize("extra", [
    ("is_regional", "measurement_completed", "regional_order_upload"), ("is_regional", "regional_sales_order_upload", "regional_blueprint_sent"),
    ("measurement_completed", "regional_sales_order_upload", "regional_blueprint_sent", "regional_order_upload"),
    ("is_self_measurement",), ("is_cabinet", "is_regional"), ("is_self_measurement", "is_cabinet")])
def test_regional_self_measured_and_cabinet(both: Both, extra: tuple[str, ...]) -> None:
    form = {**PLAIN, "construction_type": "협력사 시공", **dict.fromkeys(extra, "on")}
    (where, _), rows = both(lambda desk: desk.save(form))
    saved = rows["orders"][1]
    assert where == HOME and ("협력사 시공" in saved) is ("is_regional" in extra)
    for name in ("is_self_measurement", "is_cabinet", "measurement_completed", "regional_order_upload"):
        checked = name in extra and (name.startswith("is_") or "is_regional" in extra)
        assert f"'{name}': {checked}" in saved


def test_plain_order_with_missing_fields(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return [desk.save({**PLAIN, name: ""}) for name in NEEDED] + [desk.save({})]

    answers, rows = both(story)
    assert answers == [failed(f"{name} 필드는 필수입니다.") for name in [*NEEDED, "customer_name"]] and len(rows["orders"]) == 1


def test_payment_that_is_not_a_number(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return [desk.save({**PLAIN, "payment_amount": amount}) for amount in ("십만원", " ", ",")], list(desk.drawn)

    (answers, drawn), rows = both(story)
    refused = (None, [("error", "결제금액은 숫자만 입력해주세요.")])
    assert answers[:2] == [refused, refused] and answers[2][0] == HOME and len(rows["orders"]) == 2
    assert drawn == [("orders/add_order.html", {"today": "2026-01-03", "current_time": "03:04"})] * 2


def test_phone_is_saved_as_typed(both: Both) -> None:
    phones = ["01012345678", "02-123-4567", " 010 1234 5678 ", "전화 없음"]

    def story(desk: Desk) -> Any:
        return [desk.save({**PLAIN, "phone": phone}) for phone in phones] + [desk.save(erp({**SHEET, "parties": {}}, erp_customer_name="손님", erp_customer_phone=phone)) for phone in phones]

    answers, rows = both(story)
    assert {where for where, _ in answers} == {HOME}
    assert all(f"'phone': {phone!r}" in row for phone, row in zip(phones, rows["orders"][1:5], strict=True))
    assert all(f"'phone': {phone.strip()!r}" in row for phone, row in zip(phones, rows["orders"][5:], strict=True))


@pytest.mark.parametrize("form", [
    erp(), erp(erp_urgent="1", erp_urgent_reason=" 급한 납기 ", erp_owner_team=" CS "), erp(erp_urgent="1"), erp(erp_urgent="on", erp_urgent_reason="안 급함"),
    erp(erp_stage=" MEASURE ", erp_measurement_date=" 2026-02-01 ", erp_construction_date="2026-03-01"), erp(erp_stage=" ", notes=""),
    erp({**SHEET, "schedule": {"measurement": {"time": "10:00"}, "construction": {"date": "2026-04-01"}}}, erp_measurement_date="2026-02-02"),
    erp(received_date="2026-01-09", received_time="08:07", notes="비고", raw_order_text=" 받은 글 "),
    erp({**SHEET, "site": {"address_full": "부산", "address_main": "서울"}}, erp_address="대구"),
    erp("[1]", erp_customer_name=" 손님 ", erp_customer_phone="010", erp_address=" 대구 ", erp_product=" 장 "),
    erp("", erp_customer_name="손님", erp_customer_phone="010", erp_address="대구", erp_product="장")])
def test_save_erp_order(both: Both, form: dict[str, str]) -> None:
    answer, rows = both(lambda desk: desk.save(form))
    assert answer == (HOME, [("success", "ERP Order 주문이 성공적으로 추가되었습니다.")]) and len(rows["orders"]) == 2
    assert not any("추가 - 담당자" in line for line in rows.get("security_logs", []))


def test_erp_order_with_missing_fields(both: Both) -> None:
    def sheet(name: str, phone: str, address: str, product: str) -> dict[str, str]:
        return erp("{}", erp_customer_name=name, erp_customer_phone=phone, erp_address=address, erp_product=product)

    waiting = (ERP_DRAFT_PLACEHOLDER_CUSTOMER, ERP_DRAFT_PLACEHOLDER_PHONE, "-", ERP_DRAFT_PLACEHOLDER_PRODUCT)
    good = ("손님", "010", "서울", "장")

    def story(desk: Desk) -> Any:
        one_waiting = [desk.save(sheet(*good[:at], waiting[at], *good[at + 1:])) for at in range(4)]
        return [*one_waiting, desk.save(sheet(*waiting)), desk.save(erp("{}"))]

    answers, rows = both(story)
    labels = ["고객명", "전화번호", "주소", "제품명"]
    everything = ", ".join(labels)
    assert answers == [failed(f"필수 항목을 입력해주세요: {names}") for names in [*labels, everything, everything]] and len(rows["orders"]) == 1


def test_unreadable_sheet_is_logged_and_refused(both: Both, caplog: pytest.LogCaptureFixture) -> None:
    def story(desk: Desk) -> Any:
        caplog.clear()
        with caplog.at_level(logging.WARNING):
            answers = [desk.save(erp("{틀림")), desk.save(erp("[" * 100_000))]
        return answers, [(r.name, r.levelname, r.getMessage(), bool(r.exc_info)) for r in caplog.records]

    (answers, logged), _ = both(story)
    assert answers == [failed("ERP Order 데이터 형식이 올바르지 않습니다.")] * 2
    assert [(name, level, has_trace) for name, level, _, has_trace in logged] == [("app", "WARNING", True)] * 2


NOT_SAVED = "주문을 등록하지 못했습니다. 잠시 뒤 다시 해 주세요."


@pytest.mark.parametrize("sheet", [
    {**SHEET, "workflow": "접수"}, {**SHEET, "workflow": None}, {**SHEET, "schedule": []}, {**SHEET, "schedule": {"measurement": None}}, {**SHEET, "flags": 1},
    {**SHEET, "assignments": "CS"}, {**SHEET, "parties": ["손님"]}, {**SHEET, "parties": {"customer": {"name": 5}}}, {**SHEET, "site": "서울"},
    {"parties": {"customer": {"name": 1, "phone": 2.5}}, "site": 3}])
def test_oddly_shaped_sheet(both: Both, sheet: dict[str, Any]) -> None:
    form = erp(sheet, erp_measurement_date="2026-02-01", erp_urgent="1", erp_owner_team="CS")
    (where, flashed), rows = both(lambda desk: desk.save(form))
    assert where == ADD and flashed[0][1].startswith(("오류가 발생했습니다: ", "주문을 등록하지 못했습니다.")) and len(rows["orders"]) == 1


@pytest.mark.parametrize("form", [PLAIN, erp()])
def test_owner_rules(both: Both, form: dict[str, str]) -> None:
    def story(desk: Desk) -> Any:
        return [desk.save(form, ADMIN), desk.save({**form, "sales_owner_id": "이영희"}, ADMIN), desk.save({**form, "sales_owner_id": str(SELLER)}),
                desk.save({**form, "sales_owner_id": str(GONE)}, ADMIN), desk.save({**form, "sales_owner_id": str(STAFF)}),
                desk.save({**form, "sales_owner_id": str(SELLER)}, ADMIN), desk.save({**form, "sales_owner_id": " "}, ADMIN)]

    answers, rows = both(story)
    assert [where for where, _ in answers] == [ADD, ADD, ADD, ADD, HOME, HOME, ADD] and len(rows["orders"]) == 3
    assert answers[6] == answers[0] != answers[1]
    assert answers[1] == failed("오류가 발생했습니다: 영업 담당자 지정이 올바르지 않습니다.")


@pytest.mark.parametrize("form", [PLAIN, erp()])
@pytest.mark.parametrize("broken", ["flush", "commit"])
def test_crash_while_saving_is_rolled_back(both: Both, form: dict[str, str], broken: str) -> None:
    def story(desk: Desk) -> Any:
        def crash(*_args: Any, **_kwargs: Any) -> None:
            raise RuntimeError("저장하다 끊김")

        desk.patch.setattr(Session, broken, crash)
        return desk.save(form)

    answer, rows = both(story)
    assert answer == failed(NOT_SAVED) and len(rows["orders"]) == 1


def test_database_refuses_the_row(both: Both) -> None:
    def story(desk: Desk) -> Any:
        return [desk.save({name: PLAIN[name] for name in NEEDED}), desk.save(PLAIN)]

    ((where, flashed), after), rows = both(story)
    assert where == ADD and flashed[0][1] == NOT_SAVED and after[0] == HOME and len(rows["orders"]) == 2


def test_no_database_at_all(both: Both) -> None:
    def story(desk: Desk) -> Any:
        def broken() -> Any:
            raise RuntimeError("DB 가 안 열림")

        for module in (old, new):
            desk.patch.setattr(module, "get_db", broken)
        return desk.save(PLAIN)

    assert both(story)[0] == failed(NOT_SAVED)


def test_attached_file_is_ignored(both: Both) -> None:
    """이 화면의 저장은 파일을 읽지 않는다. 함께 실려 와도 주문만 생긴다."""
    def story(desk: Desk) -> Any:
        return desk.save({**PLAIN, "file": (io.BytesIO(b"abc"), "그림.jpg")})  # type: ignore[dict-item]

    (where, _), rows = both(story)
    assert where == HOME and "order_attachments" not in rows
