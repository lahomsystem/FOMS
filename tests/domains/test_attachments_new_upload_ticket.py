"""올리기 표: 옛 함수와 새 함수에 같은 처음 자료를 주고 답 · DB 에 남은 줄 · 잠그는 차례가 같은지 견준다."""

from __future__ import annotations

import datetime
import re
from types import SimpleNamespace

import pytest
from sqlalchemy import event
from sqlalchemy.dialects import postgresql

import foms.areas.attachments.service.upload_ticket as new
import foms.services.orders.upload_ticket as old
from db import db_session
from foms.services.orders.item_identity import get_or_create_identity
from models import Order, OrderAttachment, OrderItemIdentity, UploadTicket

NOW = datetime.datetime(2026, 5, 4, 9, 0, 0)
STAFF = SimpleNamespace(id=7, role="STAFF", team="CS")
SALES = SimpleNamespace(id=8, role="STAFF", team="SALES")
VIEWER = SimpleNamespace(id=None, role="VIEWER", team="CS")
MB = 1024 * 1024
_SKIP = {"id", "order_id", "item_id", "created_at"}


@pytest.fixture(autouse=True)
def _app(app):
    with app.app_context():
        yield


def _order() -> int:
    order = Order(received_date="2026-05-04", customer_name="홍길동", phone="010-0000-0000",
                  address="서울시", product="붙박이장", status="RECEIVED")
    db_session.add(order)
    db_session.commit()
    return order.id


def _plain(row) -> dict:
    """줄마다 달라지는 번호와 열쇠의 앞머리만 빼고 모든 칸을 꺼낸다."""
    data = {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name not in _SKIP}
    data["묶인 품목"] = row.item_id is not None
    return {name: _hide(value) for name, value in data.items()}


def _hide(value):
    if not isinstance(value, str):
        return value
    return re.sub(r"[0-9a-f]{32}", "<무작위>", re.sub(r"orders/\d+/", "orders/<주문>/", value))


def _left(order_id: int) -> dict:
    """그 주문에 남은 표 · 첨부 · 판 번호."""
    db_session.expire_all()
    order = db_session.get(Order, order_id)
    tickets = db_session.query(UploadTicket).filter_by(order_id=order_id).order_by(UploadTicket.id)
    files = db_session.query(OrderAttachment).filter_by(order_id=order_id).order_by(OrderAttachment.id)
    return {
        "판": order.mutation_version if order else None,
        "표": [_plain(row) for row in tickets],
        "첨부": [_plain(row) for row in files],
    }


def _answer(module, call, order_id: int, ticket_id: int = 0):
    """부른 결과를 견줄 수 있는 꼴로 바꾼다. 오류는 종류와 글을 담는다."""
    try:
        result = call(module)
    except ValueError as exc:
        db_session.rollback()
        text = str(exc).replace(f"주문 {order_id} ", "주문 <주문> ")
        return type(exc).__name__, re.sub(rf"ticket {ticket_id} ", "ticket <표> ", text)
    rows = result if isinstance(result, tuple) else (result,)
    answer = [_plain(row) for row in rows]
    db_session.commit()
    return answer


def _issue(module, order, **changes):
    values = {"order_id": order, "filename": "현장 사진.jpg", "file_size": 1000, "user": STAFF,
              "category": "measurement", "now": NOW}
    return module.issue_ticket(db_session(), **{**values, **changes})


ISSUE_CASES = {
    "사진": {},
    "종류 없음": {"category": None},
    "모르는 종류": {"category": "이상한 값"},
    "동영상": {"filename": "a.MP4", "file_size": 400 * MB, "category": "construction"},
    "그 밖의 파일": {"filename": "plan.pdf", "category": "drawing"},
    "아이폰 사진": {"filename": "IMG_1.HEIC"},
    "이름이 모두 못 쓰는 글자": {"filename": "사진.png"},
    "빈 파일": {"file_size": 0},
    "꼭 한도만큼": {"file_size": 20 * MB},
    "한도 넘음": {"file_size": 20 * MB + 1},
    "크기가 음수": {"file_size": -1},
    "크기를 모름": {"file_size": None},
    "소수로 온 크기": {"file_size": 10.5},
    "못 올리는 꼴": {"filename": "run.exe"},
    "확장자 없음": {"filename": "photo"},
    "로그인 안 함": {"user": None},
    "보기 전용": {"user": VIEWER},
    "생산팀이 아님": {"category": "production"},
    "없는 주문": {"order_id": 987654321},
    "품목": {"item_index": 0},
    "없는 품목": {"item_index": 7},
    "권한도 주문도 없음": {"user": VIEWER, "order_id": 987654321},
    "주문도 없고 꼴도 틀림": {"order_id": 987654321, "filename": "run.exe"},
    "품목도 없고 꼴도 틀림": {"item_index": 7, "filename": "run.exe"},
}


@pytest.mark.parametrize("name", ISSUE_CASES)
def test_issue_gives_the_same_ticket_or_error(name) -> None:
    seen = []
    for module in (old, new):
        order_id = _order()
        get_or_create_identity(db_session(), order_id, 0)
        db_session.commit()
        answer = _answer(module, lambda m, o=order_id: _issue(m, o, **ISSUE_CASES[name]), order_id)
        seen.append((answer, _left(order_id)))
    assert seen[0] == seen[1]


def test_issued_ticket_values() -> None:
    order_id = _order()
    ticket = _issue(new, order_id, filename="사진.jpg")
    assert re.fullmatch(rf"orders/{order_id}/measurement/[0-9a-f]{{32}}_\.jpg", ticket.object_key)
    assert (ticket.state, ticket.row_version, ticket.file_type, ticket.issued_by) == ("ISSUED", 1, "image", 7)
    assert ticket.expires_at - ticket.created_at == datetime.timedelta(seconds=900)


def test_file_kinds_and_keys_for_every_name() -> None:
    names = [f"a.b.{ext}" for ext in ("jpg", "jpeg", "png", "gif", "webp", "heic", "mp4", "mov", "avi", "mkv", "webm",
                                      "pdf")] + ["A.JPG", "jpg", "", ".", "a.", "사진", "__a b__.png"]
    for name in names:
        assert old._file_type(name) == new._file_type(name)
        for category in (*new.ALLOWED_UPLOAD_SUBFOLDERS, "other"):
            before, after = (module._derive_object_key(3, category, name) for module in (old, new))
            assert _hide(before) == _hide(after)
    assert new._derive_object_key(3, "other", "사진").startswith("orders/3/attachments/")


def test_time_is_read_from_the_clock_when_not_given(monkeypatch) -> None:
    for module in (old, new):
        order_id = _order()
        monkeypatch.setattr(module, "now_utc_naive", lambda: NOW)
        ticket = _issue(module, order_id, now=None)
        assert ticket.created_at == NOW
        _ticket, attachment = module.complete_ticket(
            db_session(), ticket_id=ticket.id, object_key=ticket.object_key, user=STAFF)
        assert ticket.completed_at == NOW
        assert attachment.id  # 부르는 쪽이 저장하기 전에도 첨부 번호를 쓴다


def test_issue_refuses_a_key_the_final_check_would_reject(monkeypatch) -> None:
    seen = []
    for module in (old, new):
        order_id = _order()
        monkeypatch.setattr(module, "validate_upload_key", lambda key, oid: (False, None, "틀린 길"))
        seen.append((_answer(module, lambda m, o=order_id: _issue(m, o), order_id), _left(order_id)))
    assert seen[0] == seen[1]
    assert seen[1][0] == ("UploadTicketError", "server-derived key 검증 실패: 틀린 길")


# 표를 끊은 뒤 끝내기 전에 벌어진 일. 표와 주문 번호를 받아 DB 를 바꾼다.
def _state(value):
    def change(ticket):
        ticket.state = value
    return change


def _retire(ticket):
    db_session.get(OrderItemIdentity, ticket.item_id).is_active = False


def _lose_item(ticket):
    ticket.item_id = "00000000-0000-4000-8000-000000000000"


def _other_category(ticket):
    ticket.category = "production"


def _no_versions(ticket):
    ticket.row_version = 0
    db_session.get(Order, ticket.order_id).mutation_version = 0


COMPLETE_CASES = {
    "그대로": {},
    "시공 사진": {"category": "construction"},
    "크기가 다름": {"file_size": 2500},
    "크기 0": {"file_size": 0},
    "크기가 글자": {"file_size": "2500"},
    "크기가 한도를 넘음": {"file_size": 20 * MB + 1},
    "다른 직원이 끝냄": {"user": SALES},
    "보기 전용": {"user": VIEWER},
    "로그인 안 함": {"user": None},
    "남의 종류": {"before": _other_category},
    "다른 열쇠": {"object_key": "orders/1/measurement/other.jpg"},
    "기한 바로 앞": {"now": NOW + datetime.timedelta(seconds=899)},
    "꼭 기한": {"now": NOW + datetime.timedelta(seconds=900)},
    "기한 지남": {"now": NOW + datetime.timedelta(days=1)},
    "기한 지남으로 정리됨": {"before": _state("EXPIRED")},
    "취소됨": {"before": _state("CANCELLED")},
    "취소되고 권한도 없음": {"before": _state("CANCELLED"), "user": VIEWER},
    "기한 지나고 권한도 없음": {"now": NOW + datetime.timedelta(days=1), "user": VIEWER},
    "권한 없고 열쇠도 다름": {"user": VIEWER, "object_key": "x"},
    "열쇠도 크기도 다름": {"object_key": "x", "file_size": -1},
    "없는 표": {"ticket_id": 987654321},
    "끝났다는데 첨부가 없음": {"before": _state("COMPLETED")},
    "품목": {"item_index": 0},
    "사라진 품목": {"item_index": 0, "before": _retire},
    "품목 줄이 없음": {"item_index": 0, "before": _lose_item},
    "처음 판": {"before": _no_versions},
}


def _statements(run) -> tuple:
    """도는 동안 나간 읽기를 Postgres 글로 적는다. 무엇을 어떤 차례로 잠그는지 보려는 것이다."""
    sent = []

    def note(state):
        if state.is_select:
            sent.append(str(state.statement.compile(dialect=postgresql.dialect())))

    session = db_session()
    event.listen(session, "do_orm_execute", note)
    try:
        return run(), sent
    finally:
        event.remove(session, "do_orm_execute", note)


def _complete(module, case, times=1):
    """표를 새로 끊고 끝낸다. 답 · 남은 줄 · 나간 읽기를 돌려준다."""
    values = dict(case)
    order_id = _order()
    get_or_create_identity(db_session(), order_id, 0)
    ticket = _issue(module, order_id, item_index=values.pop("item_index", None),
                    category=values.pop("category", "measurement"))
    db_session.commit()
    values.pop("before", lambda ticket: None)(ticket)
    db_session.commit()
    args = {"ticket_id": ticket.id, "object_key": ticket.object_key, "user": STAFF, "now": NOW, **values}
    ticket_id = args["ticket_id"]
    answers, sent = _statements(lambda: [
        _answer(module, lambda m: m.complete_ticket(db_session(), **args), order_id, ticket_id) for _ in range(times)
    ])
    return answers, _left(order_id), sent


@pytest.mark.parametrize("name", COMPLETE_CASES)
def test_complete_gives_the_same_answer_rows_and_locks(name) -> None:
    before = _complete(old, COMPLETE_CASES[name])
    after = _complete(new, COMPLETE_CASES[name])
    assert before[0] == after[0]
    assert before[1] == after[1]
    assert before[2] == after[2]


def test_completed_ticket_values() -> None:
    [[ticket, attachment]], left, sent = _complete(new, {"item_index": 0, "file_size": 2500})
    assert (ticket["state"], ticket["completed_at"], ticket["row_version"]) == ("COMPLETED", NOW, 2)
    assert (attachment["file_size"], attachment["묶인 품목"], attachment["thumbnail_key"]) == (2500, True, None)
    assert len(left["첨부"]) == 1
    locked = [text for text in sent if "FOR UPDATE" in text]
    assert [re.search(r"FROM (\w+)", text).group(1) for text in locked] == [
        "upload_tickets", "orders", "order_item_identities"]


def test_completing_twice_keeps_the_first_attachment() -> None:
    before = _complete(old, {}, times=2)
    after = _complete(new, {}, times=2)
    assert before == after
    first, second = after[0]
    assert first == second
    assert len(after[1]["첨부"]) == 1


def test_finished_ticket_answers_even_to_a_late_or_blocked_person() -> None:
    """이미 끝난 표는 기한 · 권한 · 열쇠를 다시 보지 않는다."""
    seen = []
    for module in (old, new):
        order_id = _order()
        ticket = _issue(module, order_id)
        module.complete_ticket(db_session(), ticket_id=ticket.id, object_key=ticket.object_key, user=STAFF, now=NOW)
        db_session.commit()
        seen.append((_answer(module, lambda m, t=ticket: m.complete_ticket(
            db_session(), ticket_id=t.id, object_key="x", user=None, now=NOW + datetime.timedelta(days=2)),
            order_id), _left(order_id)))
    assert seen[0] == seen[1]
    assert seen[1][1]["표"][0]["row_version"] == 2


def test_finished_ticket_returns_the_oldest_attachment_of_that_key() -> None:
    for module in (old, new):
        order_id = _order()
        ticket = _issue(module, order_id)
        args = {"ticket_id": ticket.id, "object_key": ticket.object_key, "user": STAFF, "now": NOW}
        _done, first = module.complete_ticket(db_session(), **args)
        db_session.add(OrderAttachment(order_id=order_id, filename="b.jpg", file_type="image", category="measurement",
                                       file_size=1, storage_key=ticket.object_key))
        db_session.commit()
        assert module.complete_ticket(db_session(), **args)[1].id == first.id


def test_order_gone_before_the_ticket_is_finished() -> None:
    """표는 있는데 주문이 사라진 때. 주문을 지우면 표도 함께 지워지므로 번호만 없는 주문으로 바꿔 흉내 낸다."""
    def lose_order(ticket):
        ticket.order_id = 987654321

    db_session.connection().exec_driver_sql("PRAGMA foreign_keys=OFF")
    before, after = _complete(old, {"before": lose_order}), _complete(new, {"before": lose_order})
    assert before == after
    assert after[0] == [("UploadTicketError", "주문 987654321 을(를) 찾을 수 없습니다.")]
