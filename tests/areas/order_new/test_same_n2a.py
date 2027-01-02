"""초안을 읽고 저장하고 올리는 새 주소가 옛 주소와 같은 답 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import datetime
import io
import re
from collections.abc import Callable
from typing import Any

import pytest
from flask import Flask, g, make_response, session
from sqlalchemy import event

from db import db_session, engine
from foms.api import erp_order_draft as old
from foms.areas.order_new.routes import drafts as new
from foms.areas.order_new.service import draft_attachments as new_files
from foms.areas.order_new.service import draft_save as new_save
from foms.areas.order_new.service import draft_submit as new_submit
from foms.core.area import one_job
from foms.services import order_draft_attachments as old_files
from foms.services import order_draft_service as old_store
from models import Base, Order, OrderDraft, User
from tests.areas.order_quest.conftest import _empty_tables, _Watch, plain
from tests.support.new_names import name_in

ME, OTHER, FIRST_ORDER = 830_001, 830_002, 930_001
KEY = "new-n2a"
Answer = tuple[Any, int]
Both = Callable[[Callable[["Desk"], Any]], tuple[Any, dict[str, list[str]]]]


def paper(**changed: Any) -> dict[str, Any]:
    """다 채운 초안 한 장."""
    data = {"customer_name": " 손님 ", "phone": "010-0000-0000", "address": "서울 어딘가", "orderer": "첫발주사",
            "received_date": "2026-01-02", "items": [{"product_name": "장", "price": "1,000"}], **changed}
    return {"schema_version": 1, "step": 4, "data": data}


def _without_minutes(value: Any) -> str:
    """때를 지운 글자. 목록에 분까지만 적는 저장 시각은 해가 없어 ``plain`` 이 못 알아보니 여기서 지운다."""
    return re.sub(r"('updated_label': )'\d\d-\d\d \d\d:\d\d'", r"\1'<때>'", plain(value))


class Shelf:
    """올린 파일을 받아 적기만 하는 가짜 보관함."""

    storage_type = "r2"

    def __init__(self) -> None:
        self.answer: dict[str, Any] | None = None
        self.got: list[Any] = []

    def upload_file(self, file: Any, filename: str, folder: str) -> dict[str, Any]:
        self.got.append((file.read(), filename, folder))
        return {"success": True, "key": f"{folder}/{filename}"} if self.answer is None else self.answer

    def object_exists(self, key: str) -> bool:
        return "없는" not in key

    def get_file_type(self, filename: str) -> str:
        return "image" if filename.endswith(".jpg") else "file"


class Desk:
    """빈 DB 에 사람과 주문을 심고 초안 주소를 부르는 자리."""

    def __init__(self, app: Flask, is_new: bool, patch: pytest.MonkeyPatch) -> None:
        self.app, self.is_new, self.patch = app, is_new, patch
        self.log: list[str] = []
        self.shelf = Shelf()
        patch.setenv("FOMS_WIZARD_NEW_ORDER_ENABLED", "1")
        for module in (old, old_files, new_save, new_files):
            patch.setattr(module, "get_storage", lambda: self.shelf)
        for module in (old, new_submit):
            patch.setattr(module, "now_kst", lambda: datetime.datetime(2026, 1, 2, 3, 4))
            patch.setattr(module, "get_today_kst", lambda: datetime.date(2026, 1, 3))
        for number in (ME, OTHER):
            db_session.add(User(id=number, username=f"n2a_{number}", password="x", name="작업자", role="STAFF", team="CS", is_active=True))
        db_session.add(Order(id=FIRST_ORDER, received_date="2026-01-01", customer_name="앞손님", phone="010", address="서울", product="장"))
        db_session.commit()

    def call(self, name: str, user: int | None = ME, **request: Any) -> Answer:
        """주소 함수를 한 번 부르고 ``(본문, 상태 번호)`` 를 준다. 로그인 문지기는 옛것 · 새것이 같아 그 안쪽을 부른다."""
        db_session.remove()
        view: Any = getattr(new if self.is_new else old, name)
        with self.app.test_request_context("/", method="POST", **request), one_job(), _Watch(self.log):
            if user is not None:
                session["user_id"], g.current_user = user, db_session.get(User, user)
                answer = make_response(view())
            else:
                answer = make_response(view.__wrapped__.__wrapped__())
        self.log.append(f"끝나고 남은 것 {len(db_session.new)} {len(db_session.dirty)} {len(db_session.deleted)}")
        return answer.get_json(), answer.status_code

    def put(self, payload: Any = None, user: int | None = ME, headers: dict[str, str] | None = None, **body: Any) -> Answer:
        return self.call("api_put_order_draft", user, headers=headers,
                         json={"draft_key": KEY, "step": 2, "payload": paper() if payload is None else payload, **body})

    def submit(self, user: int | None = ME, **body: Any) -> Answer:
        return self.call("api_submit_order_draft", user, json={"draft_key": KEY, **body})

    def upload(self, name: str | None = "그림.jpg", content: bytes = b"abc", **form: Any) -> Answer:
        data: dict[str, Any] = {"draft_key": KEY, **form}
        if name is not None:
            data["file"] = (io.BytesIO(content), name)
        return self.call("api_upload_order_draft_attachment", data=data)

    def sent(self, user: int = ME) -> None:
        """이 초안으로 안내를 이미 보낸 것으로 적는다."""
        for kind in (old_store.SEND_KIND_ALIMTALK, old_store.SEND_KIND_CHANNEL_MEASURE):
            old_store.record_draft_send(db_session, draft_key=KEY, user_id=user, kind=kind, entry={"status": "sent", "kind": kind})
        db_session.commit()

    def order(self, number: int) -> Order:
        db_session.expire_all()
        return db_session.get(Order, number)

    def rows(self) -> dict[str, list[str]]:
        db_session.remove()
        with engine.connect() as conn:
            found = {table.name: [plain(dict(row._mapping)) for row in conn.execute(table.select())]
                     for table in Base.metadata.sorted_tables if table is not User.__table__}
        return {name: rows for name, rows in found.items() if rows}


@pytest.fixture
def both(app: Flask) -> Both:
    """이야기를 옛 코드 · 새 코드로 돌려 답 · 모든 표의 줄 · SQL 차례 · 잠금 · 커밋 자리 · 보관함이 같은지 본다."""
    with engine.connect() as conn:
        before = {t.name for t in Base.metadata.sorted_tables if conn.execute(t.select().limit(1)).first()}

    def run(story: Callable[[Desk], Any]) -> tuple[Any, dict[str, list[str]]]:
        seen = []
        for is_new in (False, True):
            _empty_tables({t.name for t in Base.metadata.sorted_tables} - before)
            with pytest.MonkeyPatch.context() as patch:
                desk = Desk(app, is_new, patch)

                def note_lock(state: Any, log: list[str] = desk.log) -> None:
                    # 메모리 DB 의 SQL 에는 줄 잠금이 나오지 않아 따로 적는다
                    if getattr(state.statement, "_for_update_arg", None) is not None:
                        log.append("줄 잠금")

                event.listen(db_session, "do_orm_execute", note_lock)
                try:
                    answers = story(desk)
                finally:
                    event.remove(db_session, "do_orm_execute", note_lock)
            seen.append((answers, desk.rows(), desk.shelf.got, desk.log))
        for was, now in zip(seen[0], seen[1], strict=True):
            assert _without_minutes(now) == _without_minutes(was)
        return seen[1][0], seen[1][1]

    return run


KEYED = ("api_get_order_draft", "api_put_order_draft", "api_delete_order_draft", "api_upload_order_draft_attachment", "api_submit_order_draft")


@pytest.mark.parametrize("name", [*KEYED, "api_list_order_drafts"])
def test_gate_then_key_then_login(both: Both, name: str) -> None:
    def story(desk: Desk) -> Any:
        full = {"query_string": {"key": KEY}, **({"data": {"draft_key": KEY}} if "upload" in name else {"json": {"key": KEY}})}
        answers = [desk.call(name, None), desk.call(name, None, **full)]
        desk.patch.delenv("FOMS_WIZARD_NEW_ORDER_ENABLED")
        desk.patch.setattr(new if desk.is_new else old, "wizard_new_order_enabled", lambda user_id: False)
        # 꺼져 있으면 본문이 엉터리여도 읽기 전에 거절한다
        return [*answers, desk.call(name, None, json=[1])]

    (no_key, no_login, turned_off), _ = both(story)
    assert no_key == (({"success": False, "error": "MISSING_KEY"}, 400) if name in KEYED else no_login)
    assert no_login == ({"success": False, "error": "UNAUTHORIZED"}, 401)
    assert turned_off == ({"success": False, "error": "WIZARD_DISABLED"}, 403)


def test_read_list_and_delete(both: Both) -> None:
    mine = f"order-drafts/{ME}/{KEY}/a.jpg"

    def story(desk: Desk) -> Any:
        ask = {"query_string": {"key": f" {KEY} "}}
        spaces = desk.call("api_get_order_draft", query_string={"key": "  "})
        assert spaces == ({"success": False, "error": "MISSING_KEY"}, 400)
        empty = [desk.call("api_get_order_draft", **ask), desk.call("api_delete_order_draft", **ask)]
        items = [{"product_name": "장", "attachments": [{"tmp_key": mine}, {"tmp_key": "order-drafts/1/x.jpg"}]}]
        desk.put(paper(items=items))
        return [*empty, desk.call("api_get_order_draft", **ask), desk.call("api_get_order_draft", OTHER, **ask),
                desk.call("api_list_order_drafts"), desk.call("api_list_order_drafts", OTHER),
                desk.call("api_delete_order_draft", OTHER, **ask), desk.call("api_delete_order_draft", **ask)]

    (nothing, gone, mine_read, not_mine, listed, other_list, _, deleted), rows = both(story)
    assert nothing == not_mine == ({"success": True, "draft": None}, 200) and gone == deleted == ({"success": True}, 200)
    assert mine_read[0]["draft"]["step"] == 2
    assert len(listed[0]["data"]["drafts"]) == 1 and other_list[0]["data"]["drafts"] == []
    assert "order_drafts" not in rows and sum(mine in line for line in rows["domain_side_effect_outbox"]) == 1


def test_save_and_versions(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first = desk.put()
        now, past = {"X-If-Match": first[0]["updated_at"]}, {"X-If-Match": "2020-01-01T00:00:00"}
        late = {"X-Foms-Late": "1"}
        return [first, desk.put(headers=now), desk.put(headers=past), desk.put(paper(address="부산"), headers=past),
                desk.put(headers=late), desk.put(paper(address="부산"), headers=late),
                desk.put(headers={**late, **past}, draft_key="new-gone"), desk.put(paper(address="대구"), step="3", order_id=str(FIRST_ORDER))]

    (first, same_version, resent, conflict, late_same, late_other, gone, last), rows = both(story)
    assert list(first[0]) and first[0]["saved"] is True and first[0]["step"] == 2 and same_version[1] == 200
    assert "unchanged" not in same_version[0] and resent[0]["unchanged"] is late_same[0]["unchanged"] is True
    assert set(resent[0]) == {"success", "saved", "unchanged", "updated_at", "step"}
    assert conflict[1] == late_other[1] == 409 and conflict[0]["current"]["payload"]["data"]["address"] == "서울 어딘가"
    assert gone == ({"success": False, "error": "DRAFT_GONE"}, 410) and last[0]["step"] == 3
    assert len(rows["order_drafts"]) == 1 and f"'order_id': {FIRST_ORDER}" in rows["order_drafts"][0]


def test_save_refused_or_blank(both: Both) -> None:
    def story(desk: Desk) -> Any:
        blank = {"schema_version": 1, "step": 1, "data": {}}
        answers = [desk.put(step="셋"), desk.put(step=[1]), desk.put("글자"), desk.put({"data": 1}), desk.put(blank),
                   desk.put(order_id="12가"), desk.call("api_put_order_draft", json={"key": KEY, **paper(), "step": 0}),
                   desk.call("api_put_order_draft", json={"key": KEY, **paper()}),
                   desk.call("api_put_order_draft", data="{망가짐", content_type="application/json")]

        def broken(*_args: Any, **_kw: Any) -> None:
            raise ValueError("저장할 수 없음")

        desk.patch.setattr(new_save if desk.is_new else old, "upsert_draft", broken)
        return [*answers, desk.put()]

    (word, listed, text, odd, blank, odd_order, step_zero, flat, no_json, broken), rows = both(story)
    assert [answer[1] for answer in (word, listed, text, odd)] == [400] * 4
    assert blank == ({"success": True, "saved": False, "updated_at": "", "step": 2}, 200)
    assert odd_order[1] == 200 and step_zero[1] == 400 and flat[0]["step"] == 4
    assert no_json[0]["error"] == "MISSING_KEY"
    assert broken == ({"success": False, "error": "저장할 수 없음"}, 400)
    assert len(rows["order_drafts"]) == 1 and "'order_id': None" in rows["order_drafts"][0]


@pytest.mark.parametrize("name", ["api_put_order_draft", "api_submit_order_draft"])
def test_body_that_is_a_list_still_crashes(both: Both, name: str) -> None:
    def story(desk: Desk) -> Any:
        with pytest.raises(AttributeError) as crash:
            desk.call(name, json=[1])
        return str(crash.value)

    both(story)


def test_odd_digit_order_number_still_crashes(both: Both) -> None:
    def story(desk: Desk) -> Any:
        with pytest.raises(ValueError) as crash:
            desk.put(order_id="²")
        return str(crash.value)

    _, rows = both(story)
    assert "order_drafts" not in rows


def test_upload(both: Both) -> None:
    def story(desk: Desk) -> Any:
        too_big = "foms.api.files.common.get_erp_media_max_size"
        answers = [desk.upload(None), desk.upload(""), desk.upload("나쁜.exe"), desk.upload()]
        with pytest.MonkeyPatch.context() as patch:
            for module in (old_files, new_files):
                patch.setattr(module, too_big.rsplit(".", 1)[1], lambda _name: 2)
            answers += [desk.upload(content=b"ab"), desk.upload(content=b"abc")]
        for answer in ({"success": False, "message": "꽉 참"}, {"success": False}, {"success": True, "key": " "}, {"success": True}):
            desk.shelf.answer = answer
            answers.append(desk.upload())
        return answers, len(desk.shelf.got), desk.shelf.got[0]

    ((none, no_name, bad, good, fits, big, full, failed, blank, no_key), count, first), _ = both(story)
    assert none == no_name == ({"success": False, "error": "NO_FILE"}, 400) and bad[1] == big[1] == 400 and fits[1] == 200
    assert good[1] == 200 and good[0]["data"]["filename"] == "그림.jpg" and good[0]["data"]["tmp_key"] in good[0]["data"]["view_url"]
    assert full == ({"success": False, "error": "꽉 참"}, 500)
    assert failed == blank == no_key == ({"success": False, "error": "UPLOAD_FAILED"}, 500)
    assert count == 6 and first == (b"abc", "그림.jpg", f"order-drafts/{ME}/{KEY}")


def test_submit_refused(both: Both) -> None:
    def story(desk: Desk) -> Any:
        waiting = old.ERP_DRAFT_PLACEHOLDER_CUSTOMER, old.ERP_DRAFT_PLACEHOLDER_PHONE, old.ERP_DRAFT_PLACEHOLDER_PRODUCT
        placeholders = paper(customer_name=waiting[0], phone=waiting[1], address="-", items=[{"product_name": waiting[2]}])
        region = {"regional_order": True, "regional_construction_type": "엉뚱"}
        return [desk.submit(), desk.submit(payload="글자"), desk.submit(payload={"data": 1}), desk.submit(payload={"data": {}}),
                desk.submit(payload=placeholders), desk.submit(payload=paper(phone=" ", flags=region)),
                desk.submit(payload=paper(flags=region))]

    (none, text, odd, empty, placeholders, one, region), rows = both(story)
    assert none == text == odd == ({"success": False, "error": "NO_DRAFT"}, 400)
    every = {"success": False, "error": "VALIDATION", "fields": ["고객명", "전화번호", "주소", "제품명"]}
    assert empty == placeholders == (every, 400) and one[0]["fields"] == ["전화번호"]
    assert region[0]["fields"] == ["지방주문 구분 (하우드/협력사)"] and len(rows["orders"]) == 1


def test_submit_what_the_screen_sent(both: Both) -> None:
    """화면이 보낸 것이 저장된 초안을 이긴다. 지방주문 칸 · 상차일 · 메모 · 첨부가 주문에 간다."""
    folder = f"order-drafts/{ME}/{KEY}"

    def story(desk: Desk) -> Any:
        desk.put(paper(customer_name="옛 이름"))
        files = [{"tmp_key": f"{folder}/a.jpg", "filename": "a.jpg"}, {"tmp_key": f"{folder}/없는.jpg", "filename": "b.jpg"}]
        sent = paper(received_date="", phone=" 010-0000-0000 ", address=" 서울 어딘가 ", flags={"regional_order": True, "regional_construction_type": "협력사 시공"},
                     schedule={"load_date": "2026-02-01", "notes": "조심", "measurement_date": "2026-01-20"},
                     items=[{"product_name": "장", "price": "1000", "attachments": files}, "엉뚱"])
        answer = desk.submit(payload=sent)
        order = desk.order(FIRST_ORDER + 1)
        return answer, [order.received_date, order.received_time, order.customer_name, order.is_regional, order.construction_type,
                        order.shipping_scheduled_date, order.notes, order.product, order.phone, order.address]

    (answer, columns), rows = both(story)
    assert answer == ({"success": True, "data": {"order_id": FIRST_ORDER + 1}}, 200)
    assert [str(value) for value in columns] == ["2026-01-03", "03:04", "손님", "True", "협력사 시공", "2026-02-01", "조심", "장", "010-0000-0000", "서울 어딘가"]
    assert len(rows["order_attachments"]) == 1 and "order_drafts" not in rows and "order_events" in rows
    assert sum("ORDER_DRAFT_SUBMITTED" in line and "'items': 2" in line for line in rows["security_logs"]) == 1


def test_submit_saved_draft_after_sending(both: Both) -> None:
    """안내를 보낸 초안은 보낸 흔적이 새 주문으로 옮겨 간다. 품목이 엉뚱한 모양이면 거절한다."""
    def story(desk: Desk) -> Any:
        desk.put()
        desk.sent()
        order_id = desk.submit()[0]["data"]["order_id"]
        order = desk.order(order_id)
        return order.structured_data, order.status, desk.submit(payload=paper(items={"0": 1}))

    (doc, status, odd_items), rows = both(story)
    assert {old_store.SEND_KIND_ALIMTALK, old_store.SEND_KIND_CHANNEL_MEASURE} <= set(doc)
    assert doc["meta"][old.WIZARD_DRAFT_KEY_META] == KEY and status == doc["workflow"]["stage"]
    assert odd_items[0]["fields"] == ["제품명"] and "order_drafts" not in rows


def test_unknown_stage_becomes_received(both: Both) -> None:
    def story(desk: Desk) -> Any:
        module = new_submit if desk.is_new else old
        name = name_in(module, "_draft_payload_to_structured")
        real = getattr(module, name)
        answers = []
        for number, stage in enumerate(("없는단계", None, " MEASURE ")):
            desk.patch.setattr(module, name, lambda data, stage=stage: {**real(data), "workflow": {"stage": stage}})
            answers.append(desk.submit(draft_key=f"new-{number}", payload=paper())[0]["data"]["order_id"])
        return [desk.order(number).status for number in answers]

    statuses, _ = both(story)
    assert statuses == ["RECEIVED", "RECEIVED", "MEASURE"]


def test_submit_twice(both: Both) -> None:
    """같은 초안을 또 올리면 앞 주문을 준다. 그사이 다시 저장된 초안은 지운다. 남이 같은 열쇠로 올리면 새 주문이다."""
    def story(desk: Desk) -> Any:
        desk.put()
        answers = [desk.submit(payload=paper()), desk.submit(payload=paper())]
        desk.put()
        answers += [desk.submit(), desk.call("api_get_order_draft", query_string={"key": KEY})]
        return [*answers, desk.submit(OTHER, payload=paper()), desk.submit(payload=paper(customer_name="다른 손님"))]

    (first, again, after_save, left, other, renamed), rows = both(story)
    made = first[0]["data"]["order_id"]
    assert again == after_save == ({"success": True, "data": {"order_id": made, "already_submitted": True}}, 200)
    assert left[0]["draft"] is None and other[0]["data"]["order_id"] == made + 1 and renamed[0]["data"]["order_id"] == made + 2
    assert len(rows["orders"]) == 4 and "order_drafts" not in rows


def test_draft_tied_to_an_order(both: Both) -> None:
    """이미 주문에 이어진 초안은 목록에서 빠지지만, 읽고 올리는 것은 된다."""
    def story(desk: Desk) -> Any:
        desk.put(order_id=FIRST_ORDER)
        tied = db_session.query(OrderDraft.order_id).scalar()
        return tied, desk.call("api_list_order_drafts"), desk.call("api_get_order_draft", query_string={"key": KEY}), desk.submit()

    (tied, listed, read, submitted), _ = both(story)
    assert tied == FIRST_ORDER and listed[0]["data"]["drafts"] == [] and read[0]["draft"] and submitted[1] == 200


def test_crash_while_creating_leaves_everything_unsaved(both: Both) -> None:
    def story(desk: Desk) -> Any:
        desk.put()
        asked: list[Any] = []

        def broken(*args: Any, **options: Any) -> None:
            asked.append((args, options))
            raise ZeroDivisionError

        desk.patch.setattr(new_submit if desk.is_new else old, "log_access", broken)
        with pytest.raises(ZeroDivisionError):
            desk.submit()
        return asked

    [(_, options)], rows = both(story)
    assert options["auto_commit"] is False
    assert len(rows["orders"]) == 1 and len(rows["order_drafts"]) == 1


def test_locks_the_draft_once(app: Flask, both: Both) -> None:
    logs: list[list[str]] = []

    def story(desk: Desk) -> Any:
        logs.append(desk.log)
        return desk.submit()

    both(story)
    assert [log.count("줄 잠금") for log in logs] == [1, 1]
