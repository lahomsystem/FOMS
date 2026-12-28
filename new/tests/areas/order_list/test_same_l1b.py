"""한꺼번에 바꾸기와 복사를 나눈 새 코드가 옛 코드와 같은 글 · 같은 줄 · 같은 SQL 차례를 내는지 나란히 돌려 본다."""

from __future__ import annotations

import datetime
from collections.abc import Callable
from typing import Any

import pytest
from flask import Flask
from sqlalchemy.orm import Session

from db import db_session
from foms.areas.order_list.service import copy as new
from foms.services import order_copy as old
from foms.services.datetime_kst import now_utc_naive
from foms.services.orders.item_construction_done import DONE_KEY, ITEM_UID_KEY
from models import Order, OrderEvent, User
from tests.areas.order_list.bulk_desk import ADMIN, GONE_SALES, SALES, STAFF, Desk, Story, run_both

Both = Callable[[Story], tuple[Any, dict[str, list[str]]]]
NOBODY = 1_159_999


@pytest.fixture
def both(app: Flask, caplog: pytest.LogCaptureFixture) -> Both:
    return lambda story: run_both(app, caplog, story)


def document(stage: str = "RECEIVED", **changed: Any) -> dict[str, Any]:
    """옮기는 칸과 옮기지 않는 칸이 모두 든 주문서."""
    return {"workflow": {"stage": stage}, "meta": {"draft": False, "naver": 1},
            "parties": {"customer": {"name": " 이영희 ", "phone": " 010-0000-1111 ", "phone2": "02", "vip": 1},
                        "orderer": "가나 가구", "buyer": {"name": "김철수", "memo": "x"}, "manager": {"name": "홍길동", "partner_user_id": 3}},
            "site": {"address_full": "부산 바다로 1", "address_main": "부산", "address_note": "뒷문", "gps": 1},
            "items": [{"spec": "1200"}, "글", {"product_name": " 붙박이장 ", "quantity": 2, "price": 5000, "construction_date": "2026-03-01"},
                      {"name": "신발장"}],
            "notes": {"phone_note": "저녁에", "address_note": "3층", "measurement": "실측 메모"},
            "flags": {"factory2": True, "urgent": True}, "payment": {"discount": 100, "deposit": 5},
            "schedule": {"construction": {"date": "2026-03-01"}}, **changed}


def half_built(stage: str = "CONSTRUCTION") -> dict[str, Any]:
    """제품 둘 가운데 하나만 시공이 끝난 주문서."""
    return document(stage, items=[{ITEM_UID_KEY: "a" * 36, "name": "장"}, {ITEM_UID_KEY: "b" * 36, "name": "문"}],
                    **{DONE_KEY: {"a" * 36: {"at": "2026-03-01", "source": "visit"}}})


def trashed(desk: Desk) -> int:
    return desk.order(status="DELETED", original_status="RECEIVED", deleted_at="2026-01-02 00:00:00")


def test_nothing_chosen(both: Both) -> None:
    def story(desk: Desk) -> Any:
        one, keep = desk.order(), "?search=a&page=2&filter_id=3&other=9"
        return [desk.bulk("delete", query=keep), desk.bulk(None, one, query=keep), desk.bulk("", one), desk.bulk("nap", one, query=keep),
                desk.bulk("delete", one, user_id=STAFF)]

    (no_order, no_action, blank, unknown, not_allowed), _ = both(story)
    assert no_order == [("warning", "작업할 주문을 선택해주세요.")]
    assert no_action == blank == [("warning", "수행할 작업을 선택해주세요.")]
    assert unknown == [("info", "변경된 사항이 없습니다.")]
    assert not_allowed and not_allowed[0][0] != "success"


def test_delete_mixed(both: Both) -> None:
    def story(desk: Desk) -> Any:
        first, second, gone = desk.order(status="MEASURE"), desk.order(document()), trashed(desk)
        draft = desk.order({"meta": {"draft": True}})
        notes = [desk.bulk("delete", second, NOBODY, gone, first, draft), desk.bulk("delete", NOBODY, gone)]
        kept = desk.saved(first)
        late = now_utc_naive() - datetime.datetime.strptime(str(kept.deleted_at)[:19], "%Y-%m-%d %H:%M:%S")
        assert abs(late) < datetime.timedelta(minutes=5)
        return notes, kept.status, kept.original_status

    ((mixed, none), status, original), rows = both(story)
    assert mixed == [("warning", "3개의 주문은 처리할 수 없었습니다 (이미 삭제되었거나 존재하지 않음)."),
                     ("success", "2개의 주문에 대해 '삭제' 작업을 완료했습니다.")]
    assert none[1] == ("error", "선택한 주문을 처리할 수 없습니다.")
    assert (status, original) == ("DELETED", "MEASURE")
    assert sum("삭제 (일괄 작업)" in row for row in rows["security_logs"]) == 2


def test_same_number_twice(both: Both) -> None:
    def story(desk: Desk) -> Any:
        one = desk.order(status="MEASURE")
        return [desk.bulk("status_DRAWING", one, one), desk.bulk("delete", one, one)], desk.saved(one).original_status

    (_, original), _ = both(story)
    assert original == "DELETED"


def test_status_mixed(both: Both) -> None:
    """바뀌는 것 · 이미 그 상태 · AS 접수 중 · 시공이 남은 것 · 없는 번호 · 휴지통이 한데 섞인 묶음."""
    def story(desk: Desk) -> Any:
        plain_one, same = desk.order(status="CONSTRUCTION", is_regional=True), desk.order(status="CS")
        after_sales = desk.order(document("CS"), status="AS_RECEIVED", erp_stage_code="CS")
        half, moved = desk.order(half_built(), status="CONSTRUCTION", erp_stage_code="CONSTRUCTION"), desk.order(document("CONSTRUCTION"))
        chosen = (moved, NOBODY, same, after_sales, half, trashed(desk), plain_one)
        notes = desk.bulk("status_CS", *chosen)
        return notes, [desk.saved(one).status for one in (plain_one, same, after_sales, half, moved)]

    (notes, statuses), rows = both(story)
    assert notes == [("warning", "AS 접수 중인 주문 1건은 상태를 바꾸지 않았습니다. AS 표시는 그대로 남습니다."),
                     ("warning", "남은 제품 시공이 있는 주문 1건은 상태를 바꾸지 않았습니다."),
                     ("warning", "2개의 주문은 처리할 수 없었습니다 (이미 삭제되었거나 존재하지 않음)."),
                     ("success", "2개의 주문에 대해 상태를 'CS'(으)로 변경 작업을 완료했습니다.")]
    assert statuses == ["CS", "CS", "AS_RECEIVED", "CONSTRUCTION", "CS"]
    logged = [row for row in rows["security_logs"] if "ORDER_STATUS_CHANGED" in row]
    assert len(logged) == 2 and all("(일괄 작업)" in row and "'bulk': True" in row for row in logged)


@pytest.mark.parametrize("action", ["status_NOPE", "status_", "status_AS_RECEIVED", "status_ON_HOLD", "status_COMPLETED", "status_RECEIVED"])
def test_each_status(both: Both, action: str) -> None:
    def story(desk: Desk) -> Any:
        orders = [desk.order(), desk.order(document("CS"), status="CS"), desk.order(half_built(), status="CONSTRUCTION"),
                  desk.order(document("CS"), status="AS_RECEIVED")]
        return desk.bulk(action, *orders)

    notes, _ = both(story)
    if action in ("status_NOPE", "status_"):
        assert notes == [("error", f"'{action[7:]}'는 유효하지 않은 상태입니다.")]


def test_nothing_changed(both: Both) -> None:
    """이미 그 상태인 주문만 있으면 바뀐 것이 없다고 하고, 모두 없는 번호면 처리할 수 없다고 한다."""
    def story(desk: Desk) -> Any:
        same = desk.order(status="MEASURE")
        return [desk.bulk("status_MEASURE", *chosen) for chosen in ((same,), (same, NOBODY), (NOBODY,))]

    notes, _ = both(story)
    assert [[kind for kind, _ in one] for one in notes] == [["info"], ["warning", "info"], ["warning", "error"]]


def test_shipping_mark_is_closed(both: Both) -> None:
    """출고 표시가 남은 주문을 본 단계로 바꾸면 표시를 먼저 닫는다."""
    def story(desk: Desk) -> Any:
        marked = document("CONSTRUCTION", shipment={"logistics_status": "SCHEDULED"})
        one, two = desk.order(marked, status="CONSTRUCTION"), desk.order(document("CONSTRUCTION"), status="SHIPPED_PENDING")
        notes = desk.bulk("status_PRODUCTION", one, two)
        return notes, [((desk.saved(n).structured_data.get("shipment") or {}).get("logistics_status"), desk.saved(n).status) for n in (one, two)]

    (_, after), _ = both(story)
    assert after[0] == ("NONE", "PRODUCTION")


def test_status_read_before_the_lock(both: Both) -> None:
    """잠그면서 새로 읽은 상태가 달라도 기록에는 처음 읽은 상태가 남는다."""
    def story(desk: Desk) -> Any:
        one = desk.order(document("CONSTRUCTION"), status="CONSTRUCTION")
        answers = []
        with pytest.MonkeyPatch.context() as patch:
            for place in ("foms.areas.order_rules.service.items_construction_gate", "foms.services.orders.items_construction_gate"):
                patch.setattr(f"{place}.lock_order_row", _someone_changed_it)
            answers.append(desk.bulk("status_CS", one))
        return answers

    _, rows = both(story)
    assert "'before': 'CONSTRUCTION'" in rows["security_logs"][-1]


def _someone_changed_it(db: Any, order_id: int) -> Any:
    order = db.get(Order, order_id)
    order.status = "PRODUCTION"
    return order


@pytest.mark.parametrize("action", ["delete", "status_MEASURE", "copy"])
def test_not_a_number(both: Both, action: str) -> None:
    notes, _ = both(lambda desk: desk.bulk(action, desk.order(), "가", sales_owner_id=str(SALES)))
    assert notes == [("error", "일괄 작업 중 오류 발생: invalid literal for int() with base 10: '가'")]


def test_commit_fails(both: Both) -> None:
    """저장이 틀어지면 되돌리고, 그 앞에 만든 글은 남는다. 운영 기록에 남는 이름도 옛것과 같다."""
    def story(desk: Desk) -> Any:
        chosen = [desk.order(document("CS"), status="AS_RECEIVED")]
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(Session, "commit", _broken)
            notes = desk.bulk("status_MEASURE", *chosen)
        return notes, [record.name for record in desk.caplog.records if "일괄 작업 실패" in record.getMessage()]

    (notes, names), _ = both(story)
    assert [kind for kind, _ in notes] == ["warning", "error"] and "저장이 안 된다" in notes[1][1]
    assert names == ["app"]


def _broken(_db: Any) -> None:
    raise RuntimeError("저장이 안 된다")


def test_no_db_at_all(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    """DB 를 열지도 못하면 되돌릴 것이 없다."""
    monkeypatch.setattr("foms.areas.order_list.service.bulk.get_db", lambda: _broken(None))
    monkeypatch.setattr("foms.web.orders.listing.get_db", lambda: _broken(None))
    notes, _ = both(lambda desk: desk.bulk("delete", desk.order()))
    assert notes == [("error", "일괄 작업 중 오류 발생: 저장이 안 된다")]


def test_emptying_fails(both: Both) -> None:
    """담아 둔 자료를 비우지 못해도 끝났다고 답하고, 운영 기록에만 남긴다."""
    def story(desk: Desk) -> Any:
        desk.when_emptying(lambda: _broken(None))
        one = desk.order()
        notes = desk.bulk("delete", one)
        names = [record.name for record in desk.caplog.records]
        copied = desk.copy({"order_ids": [desk.order()]})
        return notes, copied[0], names + [record.name for record in desk.caplog.records]

    (notes, status, names), _ = both(story)
    assert (notes[0][0], status, names) == ("success", 200, ["app", "app"])


def test_bulk_copy(both: Both) -> None:
    def story(desk: Desk) -> Any:
        rich, simple = desk.order(document("CONSTRUCTION"), status="CONSTRUCTION"), desk.order(notes="문 앞", shipping_fee=3000)
        gone = trashed(desk)  # 복사된 주문이 다음 번호를 가져가므로 먼저 심는다
        good = desk.bulk("copy", simple, rich, simple, sales_owner_id=str(SALES))
        owners = [desk.bulk("copy", simple, **given) for given in (
            {}, {"sales_owner_id": "김"}, {"sales_owner_id": str(ADMIN)}, {"sales_owner_id": str(STAFF)}, {"sales_owner_id": str(GONE_SALES)})]
        mixed = [desk.bulk("copy", simple, other, sales_owner_id=str(SALES)) for other in (NOBODY, gone)]
        return good, owners, mixed

    (good, owners, mixed), rows = both(story)
    assert good == [("success", "2개의 주문에 대해 '복사' 작업을 완료했습니다.")]
    assert [notes[0][1] for notes in owners] == [
        "영업(SALES) 담당자를 지정해야 합니다.", "영업 담당자 지정이 올바르지 않습니다.", "관리자는 자신을 영업 담당자로 지정할 수 없습니다.",
        "활성 영업(SALES) 담당자만 지정할 수 있습니다.", "활성 영업(SALES) 담당자만 지정할 수 있습니다."]
    assert mixed[0] == [("error", f"복사할 수 없는 주문입니다: [{NOBODY}]")]
    assert len(rows["orders"]) == 5  # 심은 셋과 복사된 둘. 섞인 묶음은 하나도 복사하지 않는다


def test_copy_address(both: Both) -> None:
    def story(desk: Desk) -> Any:
        rich, simple, gone = desk.order(document()), desk.order(is_cabinet=True), trashed(desk)
        ids = [str(simple), rich, simple, None, "가"]
        return {"good": desk.copy({"order_ids": ids}), "admin": desk.copy({"order_ids": [rich], "owner_user_id": str(SALES)}, ADMIN),
                "blank owner": desk.copy({"order_ids": [rich], "owner_user_id": " "}),
                "no owner": desk.copy({"order_ids": [rich]}, ADMIN), "bad owner": desk.copy({"order_ids": [rich], "owner_user_id": "김"}),
                "other": desk.copy({"order_ids": [rich], "owner_user_id": ADMIN}), "none": desk.copy({"order_ids": []}),
                "no list": desk.copy({"order_ids": rich}), "empty": desk.copy({}), "null": desk.copy(data="null", content_type="application/json"), "missing": desk.copy({"order_ids": [rich, NOBODY]}),
                "trash": desk.copy({"order_ids": [gone, rich]}), "a list": desk.copy([rich]),
                "broken": desk.copy(data="{", content_type="application/json"), "not json": desk.copy(data="a=1"),
                "stranger": desk.copy({"order_ids": [rich]}, NOBODY)}

    got, rows = both(story)
    assert got["good"][0] == 200 and got["good"][1]["copied"] == 2
    codes = {name: status for name, (status, _) in got.items()}
    assert [name for name, status in codes.items() if status == 200] == ["good", "admin", "blank owner"]
    assert codes["none"] == codes["no list"] == codes["empty"] == codes["null"] == 400
    assert codes["a list"] == codes["broken"] == codes["not json"] == 500
    assert got["none"][1] == {"success": False, "message": "복사할 주문을 선택하세요."}
    assert sum("새 주문" in row for row in rows["security_logs"]) == 4


def test_actor_vanished(both: Both, monkeypatch: pytest.MonkeyPatch) -> None:
    """문을 지난 뒤에 사람을 못 찾으면 401 로 답한다."""
    monkeypatch.setattr("foms.areas.order_list.service.copy_request.get_user_by_id", lambda _number: None)
    monkeypatch.setattr("foms.api.orders.copy.get_user_by_id", lambda _number: None)
    answer, _ = both(lambda desk: desk.copy({"order_ids": [desk.order()]}))
    assert answer == (401, {"success": False, "message": "로그인이 필요합니다."})


def test_copy_crash_is_logged_as_before(both: Both) -> None:
    def story(desk: Desk) -> Any:
        one = desk.order()
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(Session, "commit", _broken)
            answer = desk.copy({"order_ids": [one]})
        return answer, [(record.name, record.getMessage()) for record in desk.caplog.records]

    (answer, logged), rows = both(story)
    assert answer[0] == 500
    assert logged == [("app", "copy_orders 실패: 저장이 안 된다")] and len(rows["orders"]) == 1


BLANKS = [{}, {"items": []}, {"items": "글"}, {"items": [{"name": " "}, {"product_name": "", "name": " 문 "}]},
          {"parties": {"customer": {"name": " ", "phone": " "}}}, {"parties": {"customer": "글"}}, {"parties": 3}, {"site": 3},
          {"site": {"address_main": " 부산 "}}, {"notes": "접수 메모"}, {"flags": 1, "payment": 1, "notes": 1}]


@pytest.mark.parametrize("columns", [{}, {"customer_name": " ", "phone": " ", "address": " ", "product": " "}], ids=["적힌 칸", "빈 칸"])
def test_copy_fills_blanks(both: Both, columns: dict[str, Any]) -> None:
    """이름 · 전화 · 주소 · 제품이 비었거나 자료 꼴이 어긋난 주문도 옛것과 같은 글로 채운다."""
    def story(desk: Desk) -> Any:
        whole = [document(**changed) for changed in BLANKS] + [{"meta": {}, **changed} for changed in BLANKS]
        answer = desk.copy({"order_ids": [desk.order(one, **columns) for one in whole]})
        made = [desk.saved(one["new_order_id"]) for one in answer[1]["orders"]]
        return [(one.customer_name, one.phone, one.address, one.product) for one in made]

    made, _ = both(story)
    if columns:
        assert made[len(BLANKS)] == ("ERP Order", "000-0000-0000", "-", "ERP Order")


@pytest.mark.parametrize("form", [document(), None], ids=["새 양식", "옛 양식"])
def test_copy_with_given_time(both: Both, form: dict[str, Any] | None) -> None:
    """때를 넘기면 그 날과 때로 접수한다. 고른 것이 없으면 거절한다."""
    given = datetime.datetime(2026, 2, 3, 4, 5)

    def story(desk: Desk) -> Any:
        batch, error = (new.copy_orders_batch, new.OrderCopyError) if desk.is_new else (old.copy_orders_batch, old.OrderCopyError)
        one, actor = desk.order(form, options="옵션"), db_session.get(User, SALES)
        [(number, made)] = batch(db_session(), actor=actor, order_ids=[one], now=given)
        assert (made.received_date, made.received_time) == ("2026-02-03", "04:05")
        [event] = db_session.query(OrderEvent).filter_by(order_id=made.id, event_type="ORDER_CREATED")
        assert abs(event.created_at - now_utc_naive()) < datetime.timedelta(minutes=1)  # 만든 때는 넘긴 때가 아니라 지금이다
        with pytest.raises(error) as refused:
            batch(db_session(), actor=actor, order_ids=[])
        db_session.commit()
        return number, str(refused.value), refused.value.status_code

    both(story)


def test_one_error_class() -> None:
    """복사 오류의 본체는 하나다. 둘이면 옛 코드의 except 가 새 코드의 오류를 놓친다."""
    assert new.OrderCopyError is old.OrderCopyError
