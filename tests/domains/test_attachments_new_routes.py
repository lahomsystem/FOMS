"""첨부의 목록 · 찾기 · 고치기 · 차례가 옛 코드와 똑같이 움직인다.

같은 자료에서 시작해 같은 요청을 옛 코드와 새 코드에 한 번씩 보낸다. 답, DB 에 남은 줄,
쓰고 저장하고 캐시를 비운 차례, 오류 기록이 모두 같아야 한다.
"""
from __future__ import annotations

import datetime as dt
import logging
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from types import SimpleNamespace
from typing import Any, NamedTuple

import pytest
from sqlalchemy import event
from sqlalchemy.orm import Session

import foms.api.files.order_routes as old_routes
import foms.services.storage as storage_mod
from db import db_session, engine
from foms.services.common import dashboard_cache
from models import Order, OrderAttachment, OrderConstructionAttempt, PartnerOrg, ProductionDrawingNote, User
from tests.support.company_admin_compare import read_rows, restore_rows
from tests.support.freelancer_designate import designate
from tests.support.session_login import login_user
from tests.support.users import create_user

_SEEDED = dt.datetime(2026, 1, 5, 3, 0)
_CHANGED_TABLES = ("order_attachments", "order_events", "security_logs", "domain_side_effect_outbox")


class Answer(NamedTuple):
    """요청 하나가 남긴 것."""

    status: int
    body: Any
    rows: dict[str, list]
    steps: list[str]
    errors: list[str]


class World(NamedTuple):
    """시험에 쓰는 사람 · 주문 · 첨부의 번호."""

    people: dict[str, int | None]
    orders: dict[str, int]
    files: dict[str, int]


def _steady(value: Any) -> Any:
    """요청 번호는 빼고, 요청할 때 적힌 시각은 '지금부터 몇 시간 뒤'로 바꾼다. 미리 넣어 둔 시각은 그대로 둔다."""
    if isinstance(value, dict):
        return {key: _steady(one) for key, one in value.items() if key != "request_id"}
    if isinstance(value, list):
        return [_steady(one) for one in value]
    if isinstance(value, str) and value[4:5] == "-" and "T" in value:
        try:
            return _steady(dt.datetime.fromisoformat(value))
        except ValueError:
            return value
    if isinstance(value, dt.datetime):
        ahead = value.replace(tzinfo=None) - dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        return f"지금+{round(ahead / dt.timedelta(hours=1))}시간" if ahead > -dt.timedelta(minutes=10) else value
    return value


@contextmanager
def watched(monkeypatch: Any, *, stored: set[str], broken: str) -> Iterator[tuple[list[str], list[str]]]:
    """DB 쓰기 · 커밋 · 캐시 비우기 · 저장소 물음을 일어난 차례대로 적는다. ``broken`` 이 든 SQL 은 실패시킨다."""
    steps: list[str] = []
    errors: list[str] = []

    def wrote(_conn, _cursor, statement, params, _context, _many) -> None:
        if broken and broken in statement:
            raise RuntimeError("DB 가 멈춤")
        if statement.startswith(("INSERT", "UPDATE", "DELETE")):
            steps.append(statement)

    def exists(key: str) -> bool:
        steps.append(f"파일 있나 {key}")
        return key in stored

    class Listener(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            errors.append(f"{record.levelname} {record.getMessage()}")

    listener = Listener()
    hooks = {"before_cursor_execute": wrote, "commit": lambda _conn: steps.append("커밋"),
             "rollback": lambda _conn: steps.append("되돌리기")}
    with monkeypatch.context() as patch:
        fake = SimpleNamespace(object_exists=exists)  # 지우기는 없다. 부르면 시험이 깨진다.
        patch.setattr(old_routes, "get_storage", lambda: fake)
        patch.setattr(storage_mod, "get_storage", lambda: fake)
        patch.setattr(dashboard_cache, "invalidate_dashboard_family", lambda name: steps.append(f"캐시 {name}") or 0)
        for name, hook in hooks.items():
            event.listen(engine, name, hook)
        logging.getLogger("foms.error").addHandler(listener)
        try:
            yield steps, errors
        finally:
            logging.getLogger("foms.error").removeHandler(listener)
            for name, hook in hooks.items():
                event.remove(engine, name, hook)


def _ask(app: Any, user_id: int | None, method: str, url: str, sent: dict[str, Any]) -> tuple[int, Any]:
    client = app.test_client()
    if user_id is not None:
        login_user(client, db_session.get(User, user_id))
    response = client.open(url, method=method, **sent)
    return response.status_code, response.get_json() if response.is_json else response.headers.get("Location")


def ask_both(app: Any, monkeypatch: Any, user_id: int | None, method: str, url: str, *,
             stored: set[str] = frozenset(), broken: str = "", **sent: Any) -> Answer:
    """옛 코드와 새 코드에 같은 요청을 하고, 남긴 것이 모두 같은지 본 뒤 그 답을 돌려준다.

    끝나면 표를 처음 모습으로 되돌린다.
    """
    before = read_rows()
    answers = []
    for code in ("old", "new"):
        restore_rows(before)
        with monkeypatch.context() as patch:
            patch.setenv("FOMS_NEW_AREAS", "attachments" if code == "new" else "")
            patch.setenv("FOMS_NEW_AREAS_PARTIAL", "1")
            with watched(monkeypatch, stored=stored, broken=broken) as (steps, errors):
                status, body = _ask(app, user_id, method, url, sent)
                kept = list(steps)
        answers.append(Answer(status, _steady(body), _steady(read_rows()), kept, errors))
    restore_rows(before)
    old, new = answers
    assert new == old
    return new


def changed(answer: Answer) -> dict[str, list]:
    """첨부와 기록, 바깥 일의 줄."""
    return {name: answer.rows[name] for name in _CHANGED_TABLES}


def file_row(answer: Answer, file_id: int) -> dict[str, Any]:
    """요청 뒤 첨부 한 줄."""
    return next(row for row in answer.rows["order_attachments"] if row["id"] == file_id)


def _order(customer: str = "홍길동", manager: str = "이영희", **more: Any) -> int:
    fields = {"received_date": "2026-01-02", "customer_name": customer, "phone": "010-0000-0000", "address": "가짜시",
              "product": "가짜장", "status": "DRAWING", "is_erp_order": True, "manager_name": manager,
              "structured_data": {"parties": {"manager": {"name": manager}}, "workflow": {"stage": "DRAWING"}}}
    order = Order(**{**fields, **more})
    db_session.add(order)
    db_session.commit()
    return order.id


def add_file(order_id: int, name: str, category: str, folder: str = "attachments", **more: Any) -> int:
    """첨부 하나를 넣는다. 나중에 넣은 것이 더 새것이다."""
    at = _SEEDED + dt.timedelta(minutes=db_session.query(OrderAttachment.id).count())
    key = f"orders/{order_id}/{folder}/{name}"
    row = OrderAttachment(**{
        "order_id": order_id, "filename": name, "file_type": "image", "category": category, "file_size": 7,
        "storage_key": key, "thumbnail_key": f"orders/{order_id}/{folder}/thumb_{name}", "created_at": at, **more})
    db_session.add(row)
    db_session.commit()
    return row.id


def _people() -> dict[str, int | None]:
    org = PartnerOrg(name="가짜협력사")
    db_session.add(org)
    db_session.commit()
    who = {"관리자": ("ADMIN", None, "관리자"), "매니저": ("MANAGER", "SALES", "매니저"), "고객지원": ("STAFF", "CS", "지원"),
           "담당 영업": ("STAFF", "SALES", "이영희"), "다른 영업": ("STAFF", "SALES", "김철수"),
           "도면팀": ("STAFF", "DRAWING", "도면"), "시공 기사": ("STAFF", "CONSTRUCTION", "기사"),
           "보기만": ("VIEWER", "DRAWING", "보기"), "프리랜서": ("STAFF", "SALES", "가짜프리")}
    people: dict[str, int | None] = {"손님": None}
    for index, (label, (role, team, name)) in enumerate(who.items()):
        people[label] = create_user(f"files-{index}", name, role=role, team=team, returns="id", hash_password=False)
    people["협력사"] = create_user("files-partner", "협력", role="PARTNER", partner_org_id=org.id, returns="id",
                                hash_password=False)
    designate(people["프리랜서"], "가짜프리")
    return people


def _fill_order(order_id: int) -> None:
    """도면 전달 이력, AS 기록과 보낸 AS 도면, 고객 서명을 주문에 적는다."""
    now, old = (f"orders/{order_id}/drawing/{name}.png" for name in ("now", "old"))
    sheet = {"key": f"orders/{order_id}/as_drawing/a.png", "name": "문짝", "filename": "a.png"}
    order = db_session.get(Order, order_id)
    order.structured_data = {
        **order.structured_data,
        "drawing_status": "TRANSFERRED",
        "drawing_current_files": [{"key": now}, {"key": now}, "틀린 줄", {"key": f"orders/{order_id}/drawing/gone.png"}],
        "drawing_transfer_history": [
            {"action": "TRANSFER", "files": [{"key": old}], "previous_current_files": []},
            {"action": "TRANSFER", "files": [{"key": now}], "previous_current_files": [{"key": old}], "mode": "REPLACE"}],
        "shipment": {"as_log": [{"id": "log1", "type": "reception", "cycle_id": "c1"}]},
        "as_lifecycle": {"current_cycle_id": "c1", "cycles": [{"cycle_id": "c1"}]},
        "as_drawing": {"rounds": [{"round_id": "r1", "status": "TRANSFERRED", "files": [sheet], "history": [
            {"action": "TRANSFER", "at": "2026-01-04T05:10:00", "by_name": "도면", "files": [sheet]}]}]},
    }
    db_session.commit()


@pytest.fixture
def world(app: Any) -> World:
    """사람 갈래마다 한 명, 주문 넷, 갈래마다 첨부 하나 이상."""
    people = _people()
    main, other = _order(), _order("김철수", "다른담당")
    mine = _order(manager="가짜프리")
    gone = _order(status="DELETED")
    _fill_order(main)
    stranger = people["다른 영업"]
    files = {
        "지금 도면": add_file(main, "now.png", "drawing", "drawing"),
        "옛 도면": add_file(main, "old.png", "drawing", "drawing"),
        "그냥 도면": add_file(main, "plain.png", "drawing", "drawing"),
        "실측": add_file(main, "room.jpg", "measurement", item_index=1, user_id=stranger),
        "공통 실측": add_file(main, "hall.JPG", "measurement", thumbnail_key=None, file_type="video"),
        "AS 하나": add_file(main, "as1.jpg", "as", as_log_id="log1", sort_order=0, user_id=stranger),
        "AS 둘": add_file(main, "as2.jpg", "as", as_log_id="log1", sort_order=1, user_id=stranger),
        "떠 있는 AS": add_file(main, "as3.jpg", "as", as_kind="drawing"),
        "서명": add_file(main, "sign.png", "construction"),
        "시공": add_file(main, "done.jpg", "construction"),
        "생산": add_file(main, "pen.png", "production"),
        "협력사 원본": add_file(main, "draft.png", "drawing", "partner_draft", user_id=stranger),
        "지운 것": add_file(main, "gone.jpg", "measurement", deleted_at=_SEEDED, deleted_by_user_id=people["관리자"]),
        "다른 주문": add_file(other, "room-other.jpg", "measurement"),
        "다른 주문의 AS": add_file(other, "as-other.jpg", "as"),
        "프리랜서 주문": add_file(mine, "room-mine.jpg", "as", as_log_id="log9"),
        "지운 주문": add_file(gone, "room-gone.jpg", "measurement"),
    }
    db_session.add_all([
        OrderConstructionAttempt(id=str(uuid.uuid4()), order_id=main, status="COMPLETED", is_current=True,
                                 evidence={"signature_att_id": files["서명"]}, created_at=_SEEDED),
        ProductionDrawingNote(order_id=main, drawing_key=f"orders/{main}/drawing/old.png", objects=[], base_w=1, base_h=1,
                              attachment_id=files["생산"], owner_user_id=people["관리자"],
                              created_at=_SEEDED, updated_at=_SEEDED)])
    db_session.commit()
    return World(people, {"주문": main, "다른": other, "프리랜서": mine, "지운": gone}, files)


def _names(answer: Answer) -> list[str]:
    return [item["filename"] for item in answer.body["attachments"]]


def test_every_kind_of_person_gets_the_same_list(app, monkeypatch, world):
    seen = {}
    for who, user_id in world.people.items():
        for order_id in (world.orders["주문"], world.orders["프리랜서"]):
            seen[who, order_id] = ask_both(app, monkeypatch, user_id, "GET", f"/api/orders/{order_id}/attachments").status
    main, mine = world.orders["주문"], world.orders["프리랜서"]
    assert (seen["관리자", main], seen["시공 기사", main], seen["손님", main]) == (200, 200, 302)
    assert (seen["프리랜서", main], seen["프리랜서", mine], seen["협력사", main]) == (404, 200, 403)


@pytest.mark.parametrize("query, status", [
    ("category=drawing", 200), ("category=construction", 200), ("category=as", 200), ("category=production", 200),
    ("category=measurement&item_index=1", 200), ("item_index=", 200), ("item_index=null", 200), ("item_index=9", 200),
    ("category=", 200), ("category=모름", 400), ("item_index=x", 400), ("item_index=-1", 400),
    ("include_deleted=1", 200), ("include_deleted=0", 200), ("include_superseded= YES ", 200),
    ("include_superseded=on&category=drawing", 200), ("include_deleted=true&include_superseded=true", 200),
])
def test_list_filters_match(app, monkeypatch, world, query, status):
    monkeypatch.setenv("FOMS_PRODUCTION_PEN_RECORD", "on")
    url = f"/api/orders/{world.orders['주문']}/attachments?{query}"
    assert ask_both(app, monkeypatch, world.people["관리자"], "GET", url).status == status


def test_list_marks_what_the_screen_needs(app, monkeypatch, world):
    monkeypatch.setenv("FOMS_PRODUCTION_PEN_RECORD", "on")
    url = f"/api/orders/{world.orders['주문']}/attachments"

    def rows(query: str = "") -> dict[str, dict]:
        answer = ask_both(app, monkeypatch, world.people["관리자"], "GET", url + query)
        assert len(answer.body["as_rounds"]) == 1
        return {item["filename"]: item for item in answer.body["attachments"]}

    plain = rows()
    assert list(plain)[:2] == ["draft.png", "pen.png"]  # 새것이 먼저
    assert "old.png" not in plain and "gone.jpg" not in plain
    assert (plain["now.png"]["drawing_final_rank"], plain["now.png"]["drawing_final_total"]) == (1, 2)
    assert "drawing_final_rank" not in plain["plain.png"] and "drawing_final_total" not in plain["room.jpg"]
    assert plain["pen.png"]["production_old"] is True
    old = rows("?include_superseded=1")
    assert (old["old.png"]["is_superseded"], old["old.png"]["can_delete"]) == (True, False)
    assert (old["plain.png"]["is_superseded"], old["plain.png"]["can_delete"]) == (False, True)
    assert {"old.png", "gone.jpg"} <= set(rows("?include_deleted=1"))
    assert {name: row["is_signature"] for name, row in rows("?category=construction").items()} == {
        "done.jpg": False, "sign.png": True}
    assert {name: row["is_as_reception"] for name, row in rows("?category=as").items()} == {
        "as1.jpg": True, "as2.jpg": True, "as3.jpg": False}


def test_deleted_files_are_listed_only_for_people_who_manage_the_order(app, monkeypatch, world):
    url = f"/api/orders/{world.orders['주문']}/attachments?include_deleted=1"
    seen = {who: ask_both(app, monkeypatch, user_id, "GET", url).status for who, user_id in world.people.items()}
    assert (seen["관리자"], seen["담당 영업"], seen["다른 영업"], seen["시공 기사"]) == (200, 200, 403, 403)


def test_list_of_missing_order_and_broken_db(app, monkeypatch, world):
    admin = world.people["관리자"]
    assert ask_both(app, monkeypatch, admin, "GET", "/api/orders/99999/attachments").status == 404
    broken = ask_both(app, monkeypatch, admin, "GET", f"/api/orders/{world.orders['주문']}/attachments",
                      broken="FROM order_attachments")
    assert broken.status == 500 and len(broken.errors) == 1


# 찾기


@pytest.mark.parametrize("query, names", [
    ("q=ROOM", ["room-mine.jpg", "room-other.jpg", "room.jpg"]), ("q=%20room.%20", ["room.jpg"]),
    ("category=construction", ["done.jpg", "sign.png"]), ("file_type=video", ["hall.JPG"]),
    ("q=room&order_id={주문}", ["room.jpg"]), ("q=room&order_id=x1", ["room-mine.jpg", "room-other.jpg", "room.jpg"]),
    ("q=room&per_page=2", ["room-mine.jpg", "room-other.jpg"]), ("q=room&per_page=2&page=2", ["room.jpg"]),
    ("q=room&page=0&per_page=1", ["room-mine.jpg"]), ("q=room&page=-3&per_page=1", ["room-mine.jpg"]),
    ("q=room&page=x&per_page=y", ["room-mine.jpg", "room-other.jpg", "room.jpg"]), ("q=없는이름", []),
])
def test_search_finds_the_same_files(app, monkeypatch, world, query, names):
    url = "/api/search?" + query.format(**world.orders)
    assert _names(ask_both(app, monkeypatch, world.people["관리자"], "GET", url)) == names


def test_search_pages_are_counted_the_same(app, monkeypatch, world):
    admin = world.people["관리자"]
    body = ask_both(app, monkeypatch, admin, "GET", "/api/search?q=room&per_page=2").body
    assert (body["total_count"], body["total_pages"], body["page"], body["per_page"]) == (3, 2, 1, 2)
    assert ask_both(app, monkeypatch, admin, "GET", "/api/search?per_page=500").body["per_page"] == 100
    assert ask_both(app, monkeypatch, admin, "GET", "/api/search").body["per_page"] == 50
    failed = ask_both(app, monkeypatch, admin, "GET", "/api/search?per_page=0")
    assert failed.status == 500 and len(failed.errors) == 1


def test_every_kind_of_person_gets_the_same_search(app, monkeypatch, world):
    seen = {who: ask_both(app, monkeypatch, user_id, "GET", "/api/search?q=room").status
            for who, user_id in world.people.items()}
    assert (seen["관리자"], seen["시공 기사"], seen["손님"], seen["프리랜서"], seen["협력사"]) == (200, 200, 302, 403, 403)


# 고치기


def _patch_url(world: World, name: str, order: str = "주문") -> str:
    return f"/api/orders/{world.orders[order]}/attachments/{world.files[name]}"


def test_every_kind_of_person_edits_the_same(app, monkeypatch, world):
    seen = {}
    for who, user_id in world.people.items():
        for name, body in (("실측", {"item_index": 3}), ("AS 하나", {"as_kind": "drawing"}), ("그냥 도면", {"item_index": 2}),
                           ("협력사 원본", {"item_index": 2}), ("떠 있는 AS", {"as_kind": None, "item_index": 1})):
            seen[who, name] = ask_both(app, monkeypatch, user_id, "PATCH", _patch_url(world, name), json=body).status
        seen[who, "내 것"] = ask_both(app, monkeypatch, user_id, "PATCH", _patch_url(world, "프리랜서 주문", "프리랜서"),
                                    json={"item_index": 0}).status
    assert (seen["관리자", "협력사 원본"], seen["담당 영업", "협력사 원본"], seen["다른 영업", "협력사 원본"]) == (200, 403, 403)
    assert (seen["다른 영업", "실측"], seen["시공 기사", "실측"], seen["도면팀", "그냥 도면"]) == (200, 403, 403)
    # 종류만 바꾸는 것은 사무실도 되고, 품목까지 바꾸면 안 된다.
    assert (seen["고객지원", "AS 하나"], seen["고객지원", "떠 있는 AS"]) == (200, 403)
    assert (seen["프리랜서", "내 것"], seen["프리랜서", "실측"]) == (200, 404)


@pytest.mark.parametrize("name, body, status, fields", [
    ("실측", {"item_index": None}, 200, ["item_index"]), ("실측", {"item_index": 1}, 200, []),
    ("AS 하나", {"item_index": 4, "as_kind": " Drawing "}, 200, ["item_index", "as_kind"]),
    ("떠 있는 AS", {"as_kind": "photo"}, 200, ["as_kind"]), ("떠 있는 AS", {"as_kind": ""}, 200, ["as_kind"]),
    ("떠 있는 AS", {"as_kind": "drawing"}, 200, []), ("실측", {"as_kind": "drawing"}, 400, []),
    ("AS 하나", {"as_kind": "그림"}, 400, []), ("AS 하나", {"as_kind": 3}, 400, []), ("실측", {}, 400, []),
    ("실측", {"item_index": "x"}, 400, []), ("실측", {"item_index": -1}, 400, []), ("지운 것", {"item_index": 1}, 404, []),
    ("다른 주문", {"item_index": 1}, 404, []),
])
def test_edits_leave_the_same_rows(app, monkeypatch, world, name, body, status, fields):
    answer = ask_both(app, monkeypatch, world.people["관리자"], "PATCH", _patch_url(world, name), json=body)
    assert answer.status == status
    assert [row["payload"]["field"] for row in answer.rows["order_events"]] == fields
    assert all(row["created_by_user_id"] == world.people["관리자"] for row in answer.rows["order_events"])
    if status == 200:
        cache = next(i for i, step in enumerate(answer.steps) if step.startswith("캐시"))
        assert "커밋" in answer.steps[:cache]


@pytest.mark.parametrize("body, left", [({"item_index": 4}, (4, "drawing")), ({"as_kind": "photo"}, (2, None))])
def test_an_edit_leaves_the_other_field_alone(app, monkeypatch, world, body, left):
    attachment = db_session.get(OrderAttachment, world.files["AS 하나"])
    attachment.item_index, attachment.as_kind = 2, "drawing"
    db_session.commit()
    answer = ask_both(app, monkeypatch, world.people["관리자"], "PATCH", _patch_url(world, "AS 하나"), json=body)
    row = file_row(answer, world.files["AS 하나"])
    assert (row["item_index"], row["as_kind"]) == left


@pytest.mark.parametrize("sent", [{"data": "깨진 글", "content_type": "application/json"}, {"data": ""}, {"json": [1]},
                                  {"json": ["as_log_id", "ids"]}, {"json": ["item_index"]}])
def test_unreadable_bodies_are_answered_the_same(app, monkeypatch, world, sent):
    admin = world.people["관리자"]
    ask_both(app, monkeypatch, admin, "PATCH", _patch_url(world, "실측"), **sent)
    ask_both(app, monkeypatch, admin, "POST", f"/api/orders/{world.orders['주문']}/attachments/reorder", **sent)


def _broken_rollback(_session: Session) -> None:
    raise RuntimeError("되돌리지 못함")


@pytest.mark.parametrize("rollback_fails", [False, True])
@pytest.mark.parametrize("action", ["고치기", "차례"])
def test_failed_saves_are_undone_and_logged_the_same(app, monkeypatch, world, action, rollback_fails):
    if rollback_fails:
        monkeypatch.setattr(Session, "rollback", _broken_rollback)
    method, url, body = {
        "고치기": ("PATCH", _patch_url(world, "실측"), {"item_index": 5}),
        "차례": ("POST", f"/api/orders/{world.orders['주문']}/attachments/reorder",
               {"as_log_id": "log1", "ids": [world.files["AS 둘"], world.files["AS 하나"]]}),
    }[action]
    answer = ask_both(app, monkeypatch, world.people["관리자"], method, url, json=body, broken="INSERT INTO order_events")
    assert answer.status == 500 and len(answer.errors) == 1 + rollback_fails
    assert answer.rows["order_events"] == [] and file_row(answer, world.files["실측"])["item_index"] == 1
    assert not any(step.startswith("캐시") for step in answer.steps)


# 차례


def _reorder(app, monkeypatch, world: World, who: str, group: Any, ids: Any, order: str = "주문") -> Answer:
    url = f"/api/orders/{world.orders[order]}/attachments/reorder"
    return ask_both(app, monkeypatch, world.people[who], "POST", url, json={"as_log_id": group, "ids": ids})


def test_every_kind_of_person_reorders_the_same(app, monkeypatch, world):
    ids = [world.files["AS 둘"], world.files["AS 하나"]]
    seen = {}
    for who in world.people:
        seen[who] = _reorder(app, monkeypatch, world, who, "log1", ids).status
        seen[who, "떠 있는"] = _reorder(app, monkeypatch, world, who, None, [world.files["떠 있는 AS"]]).status
        seen[who, "빈"] = _reorder(app, monkeypatch, world, who, "없는 기록", []).status
        seen[who, "내 것"] = _reorder(app, monkeypatch, world, who, "log9", [world.files["프리랜서 주문"]], "프리랜서").status
    assert (seen["매니저"], seen["고객지원"], seen["시공 기사"], seen["보기만"]) == (200, 200, 403, 403)
    assert (seen["다른 영업"], seen["다른 영업", "떠 있는"], seen["다른 영업", "빈"]) == (200, 403, 403)  # 모두 제가 올린 것일 때만
    assert (seen["프리랜서"], seen["프리랜서", "내 것"]) == (404, 200)


def test_reorder_saves_the_given_order_and_one_record(app, monkeypatch, world):
    first, second = world.files["AS 하나"], world.files["AS 둘"]
    answer = _reorder(app, monkeypatch, world, "관리자", " log1 ", [second, first])
    assert _names(answer) == ["as2.jpg", "as1.jpg"]
    assert (file_row(answer, second)["sort_order"], file_row(answer, first)["sort_order"]) == (0, 1)
    record, = answer.rows["order_events"]
    assert (record["payload"]["ids"], record["payload"]["as_log_id"]) == ([second, first], "log1")
    assert answer.steps.index("커밋") < next(i for i, step in enumerate(answer.steps) if step.startswith("캐시"))
    assert _reorder(app, monkeypatch, world, "관리자", "없는 기록", []).rows["order_events"] == []


def test_wrong_orders_are_refused_the_same(app, monkeypatch, world):
    first, second = world.files["AS 하나"], world.files["AS 둘"]
    wrong = [("log1", [first]), ("log1", [first, first]), ("log1", [first, second, world.files["떠 있는 AS"]]),
             ("log1", [first, True]), ("log1", ["1"]), ("log1", "1,2"), ("log1", None), (3, [first]), ("  ", [first]),
             ("a" * 65, [first]), ("a" * 64, [first]), (None, [first])]
    for group, ids in wrong:
        answer = _reorder(app, monkeypatch, world, "관리자", group, ids)
        assert (answer.status, answer.rows["order_events"]) == (400, []), (group, ids)
    url = f"/api/orders/{world.orders['주문']}/attachments/reorder"
    for body in ({"ids": [first]}, ["as_log_id"]):
        assert ask_both(app, monkeypatch, world.people["관리자"], "POST", url, json=body).status == 400
    missing = ask_both(app, monkeypatch, world.people["관리자"], "POST", "/api/orders/99999/attachments/reorder",
                       json={"as_log_id": "log1", "ids": []})
    assert missing.status == 404
