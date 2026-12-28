"""첨부 지우기와 되살리기, 첨부 권한이 옛 코드와 똑같이 움직인다. 견주는 법은 test_attachments_new_routes.py 와 같다."""
from __future__ import annotations

import datetime as dt
from itertools import product
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy.orm import Session

from db import db_session
from foms.areas.attachments.service import permissions as new_rules
from foms.services import order_attachment_permissions as old_rules
from foms.services.attachment_visibility import include_deleted
from models import DomainSideEffectOutbox, Order, OrderAttachment, OrderEvent, User
from tests.domains.test_attachments_new_routes import (  # noqa: F401 — world 는 pytest 가 이름으로 찾는다
    Answer,
    World,
    _broken_rollback,
    add_file,
    ask_both,
    changed,
    file_row,
    world,
)
from tests.support.users import create_user

_AT = dt.datetime(2026, 1, 6, 3, 0)


def _url(world: World, name: str, order: str = "주문") -> str:  # noqa: F811
    return f"/api/orders/{world.orders[order]}/attachments/{world.files[name]}"


def _delete(app: Any, monkeypatch: Any, world: World, who: str, name: str, order: str = "주문", **more: Any) -> Answer:  # noqa: F811
    return ask_both(app, monkeypatch, world.people[who], "DELETE", _url(world, name, order), **more)


def _restore(app: Any, monkeypatch: Any, world: World, who: str, name: str, order: str = "주문", **more: Any) -> Answer:  # noqa: F811
    return ask_both(app, monkeypatch, world.people[who], "POST", _url(world, name, order) + "/restore", **more)


def _key(world: World, name: str) -> str:  # noqa: F811
    row = include_deleted(db_session.query(OrderAttachment).filter_by(id=world.files[name])).one()
    return row.storage_key


def _trash(world: World, name: str, *, kept: bool | None = None, purges: tuple = ()) -> str:  # noqa: F811
    """첨부를 휴지통에 넣은 모습을 만든다. ``purges`` 는 줄 세운 파일 지우기의 ``(상태, 건너뜀)``."""
    row = include_deleted(db_session.query(OrderAttachment).filter_by(id=world.files[name])).one()
    row.deleted_at, row.deleted_by_user_id = _AT, world.people["관리자"]
    payload = {"attachment_id": row.id} if kept is None else {"attachment_id": row.id, "file_retained": kept}
    record = OrderEvent(order_id=row.order_id, event_type="ATTACHMENT_DELETED", payload=payload, created_at=_AT)
    db_session.add(record)
    db_session.flush()
    for key, (status, skipped) in zip((row.storage_key, row.thumbnail_key), purges):
        db_session.add(DomainSideEffectOutbox(
            source_domain="ORDER_EVENT", order_event_id=record.id, effect_type="STORAGE_DELETE", status=status,
            payload={"object_key": key, **({"skipped_still_referenced": True} if skipped else {})},
            dedupe_key=f"attachment:{row.id}:{key}", available_at=_AT, created_at=_AT))
    db_session.commit()
    return _key(world, name)


def test_every_kind_of_person_deletes_the_same(app, monkeypatch, world):  # noqa: F811
    names = ("실측", "그냥 도면", "협력사 원본", "공통 실측")
    seen = {(who, name): _delete(app, monkeypatch, world, who, name).status for who in world.people for name in names}
    for who in world.people:
        seen[who, "내 것"] = _delete(app, monkeypatch, world, who, "프리랜서 주문", "프리랜서").status
    assert (seen["다른 영업", "실측"], seen["다른 영업", "공통 실측"], seen["시공 기사", "실측"]) == (200, 403, 403)
    assert (seen["도면팀", "그냥 도면"], seen["도면팀", "실측"], seen["보기만", "그냥 도면"]) == (200, 403, 403)
    assert (seen["관리자", "협력사 원본"], seen["담당 영업", "협력사 원본"], seen["담당 영업", "실측"]) == (200, 403, 200)
    assert (seen["프리랜서", "내 것"], seen["프리랜서", "실측"], seen["손님", "실측"]) == (200, 404, 302)


def test_deleted_file_waits_before_it_leaves_the_storage(app, monkeypatch, world):  # noqa: F811
    answer = _delete(app, monkeypatch, world, "관리자", "실측")
    row = file_row(answer, world.files["실측"])
    assert (row["deleted_at"], row["deleted_by_user_id"]) == ("지금+0시간", world.people["관리자"])
    after = changed(answer)
    assert {one["payload"]["object_key"] for one in after["domain_side_effect_outbox"]} == {
        row["storage_key"], row["thumbnail_key"]}
    assert all(one["available_at"] not in ("지금+0시간", None) for one in after["domain_side_effect_outbox"])
    assert "file_retained" not in after["order_events"][0]["payload"]
    assert after["security_logs"][-1]["user_id"] == world.people["관리자"]
    assert answer.steps.index("커밋") < next(i for i, step in enumerate(answer.steps) if step.startswith("캐시"))


def test_current_drawing_cannot_be_deleted(app, monkeypatch, world):  # noqa: F811
    for who in world.people:
        _delete(app, monkeypatch, world, who, "지금 도면")
    answer = _delete(app, monkeypatch, world, "관리자", "지금 도면")
    assert (answer.status, answer.body["code"]) == (409, "DRAWING_IN_USE")
    assert file_row(answer, world.files["지금 도면"])["deleted_at"] is None


def test_file_used_elsewhere_stays_in_the_storage(app, monkeypatch, world):  # noqa: F811
    """도면 이력이 쓰는 파일, 다른 첨부가 쓰는 파일, 이 주문 폴더 밖의 파일은 지우도록 줄 세우지 않는다."""
    main = world.orders["주문"]
    world.files["같은 파일"] = add_file(main, "same.jpg", "measurement", storage_key=_key(world, "실측"))
    world.files["폴더 밖"] = add_file(main, "out.jpg", "measurement", storage_key="elsewhere/out.jpg", thumbnail_key=None)
    world.files["키 없음"] = add_file(main, "none.jpg", "measurement", storage_key="", thumbnail_key=None)
    reasons = {}
    for name in ("옛 도면", "같은 파일", "폴더 밖", "키 없음"):
        payload = changed(_delete(app, monkeypatch, world, "관리자", name))["order_events"][0]["payload"]
        reasons[name] = (payload.get("file_retained"), payload.get("retained_reason"))
    assert reasons["옛 도면"] == (True, "DRAWING_HISTORY")
    assert reasons["같은 파일"][0] is True and reasons["같은 파일"][1] != "DRAWING_HISTORY"
    assert reasons["폴더 밖"][0] is True
    assert reasons["키 없음"] == (None, None)


def test_shared_thumbnail_and_history_reason(app, monkeypatch, world):  # noqa: F811
    """작은 그림만 다른 첨부가 쓰면 본 파일만 줄 세운다. 도면 이력과 다른 첨부가 함께 쓰면 도면 이력을 까닭으로 적는다."""
    main = world.orders["주문"]
    thumb = file_row(_delete(app, monkeypatch, world, "손님", "실측"), world.files["실측"])["thumbnail_key"]
    add_file(main, "same-thumb.jpg", "measurement", thumbnail_key=thumb)
    add_file(main, "same-old.png", "drawing", storage_key=_key(world, "옛 도면"))
    waiting = changed(_delete(app, monkeypatch, world, "관리자", "실측"))["domain_side_effect_outbox"]
    assert [row["payload"]["object_key"] for row in waiting] == [_key(world, "실측")]
    record = changed(_delete(app, monkeypatch, world, "관리자", "옛 도면"))["order_events"][0]
    assert record["payload"]["retained_reason"] == "DRAWING_HISTORY"


@pytest.mark.parametrize("name", ["지금 도면", "옛 도면", "실측"])
def test_spaces_around_a_key_do_not_hide_a_drawing(app, monkeypatch, world, name):  # noqa: F811
    db_session.get(OrderAttachment, world.files[name]).storage_key = f" {_key(world, name)} "
    order = db_session.get(Order, world.orders["주문"])
    order.structured_data = {**order.structured_data, "drawing_current_files": [
        {"key": f" orders/{order.id}/drawing/now.png "}]}
    db_session.commit()
    assert _delete(app, monkeypatch, world, "관리자", name).status == (409 if name == "지금 도면" else 200)


@pytest.mark.parametrize("sd", [None, {}, {"drawing_current_files": None}, {"drawing_current_files": ["글자", {"key": None}]}])
def test_orders_without_drawing_records_delete_the_same(app, monkeypatch, world, sd):  # noqa: F811
    db_session.get(Order, world.orders["주문"]).structured_data = sd
    db_session.commit()
    assert _delete(app, monkeypatch, world, "관리자", "지금 도면").status == 200


@pytest.mark.parametrize("name", ["지운 것", "다른 주문"])
def test_files_not_in_the_order_are_not_deleted(app, monkeypatch, world, name):  # noqa: F811
    assert _delete(app, monkeypatch, world, "관리자", name).status == 404


def test_every_kind_of_person_restores_the_same(app, monkeypatch, world):  # noqa: F811
    names = ("실측", "그냥 도면", "협력사 원본")
    for name in names:
        _trash(world, name, purges=(("PENDING", False), ("PENDING", False)))
    seen = {(who, name): _restore(app, monkeypatch, world, who, name).status for who in world.people for name in names}
    assert (seen["관리자", "협력사 원본"], seen["담당 영업", "협력사 원본"]) == (200, 403)
    assert (seen["다른 영업", "실측"], seen["시공 기사", "실측"], seen["도면팀", "그냥 도면"]) == (200, 403, 200)


@pytest.mark.parametrize("kept, purges, in_storage, status", [
    (None, (("PENDING", False), ("PENDING", False)), False, 200),
    (None, (("PENDING", False), ("DONE", False)), True, 409),
    (None, (("DONE", True), ("DONE", True)), True, 200),
    (None, (("DONE", True), ("DONE", True)), False, 409),
    (None, (("DONE", True), ("DONE", False)), True, 409),
    (None, (("PENDING", True), ("PENDING", True)), False, 200),
    (None, (("DEAD", False),), True, 409),
    (None, (), True, 409),
    (False, (), True, 409),
    (True, (), True, 200),
    (True, (), False, 409),
])
def test_restore_depends_on_whether_the_file_is_left(app, monkeypatch, world, kept, purges, in_storage, status):  # noqa: F811
    key = _trash(world, "실측", kept=kept, purges=purges)
    answer = _restore(app, monkeypatch, world, "관리자", "실측", stored={key} if in_storage else set())
    assert answer.status == status
    row = file_row(answer, world.files["실측"])
    if status == 200:
        assert (row["deleted_at"], row["deleted_by_user_id"]) == (None, None)
        assert answer.rows["domain_side_effect_outbox"] == []
        assert answer.rows["order_events"][-1]["event_type"] == "ATTACHMENT_RESTORED"
        assert answer.rows["order_events"][-1]["created_by_user_id"] == world.people["관리자"]
        assert answer.steps.index("커밋") < next(i for i, step in enumerate(answer.steps) if step.startswith("캐시"))
    else:
        assert row["deleted_at"] == _AT and len(answer.rows["domain_side_effect_outbox"]) == len(purges)


def test_kept_file_without_a_key_is_not_restored(app, monkeypatch, world):  # noqa: F811
    world.files["키 없음"] = add_file(world.orders["주문"], "none.jpg", "measurement", storage_key="", thumbnail_key=None)
    _trash(world, "키 없음", kept=True)
    answer = _restore(app, monkeypatch, world, "관리자", "키 없음", stored={""})
    assert answer.status == 409 and not any(step.startswith("파일 있나") for step in answer.steps)


@pytest.mark.parametrize("name", ["실측", "다른 주문"])
def test_files_not_in_the_trash_are_not_restored(app, monkeypatch, world, name):  # noqa: F811
    _trash(world, "다른 주문", purges=(("PENDING", False), ("PENDING", False)))
    assert _restore(app, monkeypatch, world, "관리자", name).status == 404


@pytest.mark.parametrize("rollback_fails", [False, True])
@pytest.mark.parametrize("action", ["지우기", "되살리기"])
def test_failed_saves_are_undone_and_logged_the_same(app, monkeypatch, world, action, rollback_fails):  # noqa: F811
    if action == "되살리기":
        _trash(world, "실측", purges=(("PENDING", False), ("PENDING", False)))
    if rollback_fails:
        monkeypatch.setattr(Session, "rollback", _broken_rollback)
    ask = _delete if action == "지우기" else _restore
    answer = ask(app, monkeypatch, world, "관리자", "실측", broken="INSERT INTO order_events")
    assert answer.status == 500 and len(answer.errors) == 1 + rollback_fails
    assert (file_row(answer, world.files["실측"])["deleted_at"] is None) == (action == "지우기")
    assert not any(step.startswith("캐시") for step in answer.steps)


def _person(user_id: Any, role: str | None, team: str | None) -> SimpleNamespace:
    return SimpleNamespace(id=user_id, role=role, team=team, name="김철수", username="files-4")


def _file(category: str | None, key: str | None, owner: int | None = None) -> SimpleNamespace:
    return SimpleNamespace(category=category, storage_key=key, user_id=owner)


def _written_managers(sales: User) -> list[Any]:
    """담당자가 주문에 적히는 모양들. 이름 · 아이디 · 번호로 적고, 번호로 정해 둔 담당자가 따로 있기도 하다."""
    names = [" 김철수 ", sales.username.upper(), str(sales.id), "999", "", None]
    return [
        None, {}, {"parties": "틀림"}, {"parties": {"manager": "틀림"}}, {"parties": {"manager": {"name": "가짜프리"}}},
        *({"parties": {"manager": {field: name}}} for field in ("name", "user_id", "id") for name in names),
        *({"parties": {"manager": {field: number}}} for field in ("user_id", "id") for number in (sales.id, 999)),
        *({"workflow": {"current_quest": {"owner_person": name}}} for name in names),
        *({"parties": {"manager": {"name": "김철수"}}, "assignments": {"sales_assignee_user_ids": ids}}
          for ids in ([999], [sales.id], [])),
    ]


def _order_like(sd: Any, manager: str | None) -> SimpleNamespace:
    return SimpleNamespace(id=1, structured_data=sd, manager_name=manager, status="DRAWING", partner_org_id=None)


def test_who_may_touch_a_file_is_decided_the_same(app, world):  # noqa: F811
    """사람 · 주문 담당자 · 첨부 종류를 모두 엮어 견준다."""
    db_session.remove()
    sales = db_session.get(User, world.people["다른 영업"])
    people = [None, *(db_session.get(User, one) for one in world.people.values() if one),
              _person(None, "STAFF", "SALES"), _person("글자", " admin ", None), _person(998, " viewer ", "DRAWING"),
              _person(998, " manager ", None), _person(998, None, " drawing "), _person(998, None, "cs")]
    files = [None, _file(" Drawing ", "orders/1/drawing/a.png"), _file("as", None, sales.id), _file(None, "", 998),
             _file("drawing", "orders/1/partner_measurement/a.png", sales.id), _file("as", "x/1/partner_draft/a.png"),
             _file("as", "orders/partner_draft"), _file("as", "orders/1/partner_draft"), _file("as", "orders/1")]
    allowed = 0
    with app.test_request_context():
        orders = [None, _order_like(None, None), _order_like({}, "김철수"), _order_like({}, "가짜프리"),
                  _order_like({"parties": {"manager": {"id": sales.id}}}, None),
                  _order_like({"assignments": {"sales_assignee_user_ids": [sales.id]}}, None)]
        for user, order, file in product(people, orders, files):
            answers = [
                (rules.can_manage_order_attachments(user, order), rules.can_delete_order_attachment(user, order, file),
                 rules.can_modify_order_attachment(user, order, file), rules.can_reorder_order_attachments(user, order),
                 rules.user_may_reorder_attachments(user, order, [file, files[2]] if file else None))
                for rules in (new_rules, old_rules)]
            assert answers[0] == answers[1], (vars(order) if order else None, user, file)
            allowed += sum(answers[0])
    assert allowed


def test_manager_is_recognized_by_name_or_number_the_same(app, world):  # noqa: F811
    """앞선 규칙이 먼저 통과시키면 가려지는 담당자 찾기를 따로 견준다. 아이디가 숫자인 사람도 넣는다."""
    numbered = create_user("999", "숫자", role="STAFF", team="SALES", returns="id", hash_password=False)
    db_session.remove()
    sales = db_session.get(User, world.people["다른 영업"])
    odd = [{"parties": {"manager": None}, "workflow": "틀림"}, {"workflow": {"current_quest": "틀림"}},
           {"parties": {"manager": {"name": "김철수"}}, "assignments": "틀림"}]
    found = []
    with app.test_request_context():
        for sd, manager in product([*_written_managers(sales), *odd], (None, " 김철수 ", "FILES-4", str(sales.id))):
            order, sd = _order_like(sd, manager), sd or {}
            tokens = new_rules._collect_sales_manager_tokens(order, sd)
            assert tokens == old_rules._collect_sales_manager_tokens(order, sd)
            for user in (sales, _person(numbered, None, None), _person(str(sales.id), None, None),
                         _person("글자", None, None), _person(None, None, None)):
                answer = (new_rules._manager_id_token_matches(user, order, sd), new_rules._manager_name_db_lookup_matches(user, order, sd))
                assert answer == (old_rules._manager_id_token_matches(user, order, sd),
                                  old_rules._manager_name_db_lookup_matches(user, order, sd)), (sd, manager, user.id)
                found.append(answer)
    assert {(True, False), (False, True), (False, False)} <= set(found)
