"""남은 주문 버리기 · 다시 결제 표시 · 붙이고 떼기 주소가 옛 코드와 똑같이 일하는지 견준다."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

import pytest
from sqlalchemy.exc import OperationalError

from db import db_session
from foms.services.integrations.naver_commerce.promotion import attach_link_to_order
from models import ExternalOrderLink, Order, OrderEvent, SecurityLog, User
from tests.areas.naver.samples import data, link, order

EXPECTED = {"at": "2026-09-14T01:00:00", "by": 1, "by_name": "홍길동", "note": "내일"}
SAVE_TROUBLE = "저장하는 중에 문제가 생겼습니다"


@pytest.fixture
def people(twin) -> dict[str, int]:
    """관리자 · 이름 없는 직원 · 역할 글자의 모양이 다른 관리자. 작업대는 모두에게 열어 둔다."""
    twin.swap("foms.services.feature_flags:is_naver_workbench_enabled", lambda _user_id: True)
    made = {"boss": User(username="boss", password="x", role="ADMIN", name="홍길동"),
            "staff": User(username="staff", password="x", role="STAFF", name=""),
            "manager": User(username="manager", password="x", role="MANAGER", name="김철수")}
    db_session.add_all(made.values())
    db_session.commit()
    return {name: user.id for name, user in made.items()}


def _press(twin, view: str, user_id: int, body: Any = None, **path: int):
    """주소 함수를 누른 것처럼 옛것과 새것에서 부르고, 새것의 (한 일, 상태 번호, 답)을 준다."""
    db_session.commit()
    ask = {"path": "/admin/naver-ingest/", "method": "POST"} | ({} if body is None else {"json": body})
    seen = twin.same(f"naver_ingest:{view}", request=ask, user_id=user_id, **path)
    answer = seen.result[0] if isinstance(seen.result, tuple) else seen.result
    return seen, answer.status_code if not isinstance(seen.result, tuple) else seen.result[1], answer.get_json()


def _ghost(state: str | None = "CANCEL_DONE", status: str = "RECEIVED", **marks: Any) -> int:
    """네이버 결제가 모두 ``state`` 가 된 주문. 목록의 첫 줄을 그냥 집지 않는지 보려고 금액이 더 큰 남은 주문도 하나 심는다."""
    link(order(phone="01077776666"), "N-OTHER", 1, "CANCEL_DONE", amount=9000000, phone="01077776666")
    made = order(status, data=data(**marks))
    link(made, "N-OLD", 1, state)
    link(made, "N-OLD", 2, state)
    return made.id


def _broken(error: Exception, touch: bool = True) -> Callable[..., Any]:
    """주문을 하나 더 만들다가 실패하는 가짜. 되돌리지 않으면 그 주문이 남는다."""
    def fail(session: Any, *_args: Any, **_kwargs: Any) -> None:
        if touch:
            session.add(Order(received_date="2026-09-01", customer_name="이영희", phone="01000000000",
                              address="서울", product="붙박이장", status="RECEIVED"))
            session.flush()
        raise error
    return fail


FAILURES = {"db": (OperationalError("SELECT 비밀", {}, Exception("끊김")), SAVE_TROUBLE), "other": (RuntimeError("알 수 없는 일"), "알 수 없는 일")}


# --- 휴지통에 보내기

@pytest.mark.parametrize(("who", "status", "marks", "body", "code", "says"), [
    ("staff", "RECEIVED", {}, None, 200, None),
    ("staff", "RECEIVED", {}, {"reason": "  손님이 취소함  "}, 200, None),
    ("boss", "RECEIVED", {}, {"reason": "가" * 600}, 200, None),
    ("staff", "MEASURE", {}, {"reason": "손님이 취소함"}, 403, "관리자만 사유를"),
    ("manager", "MEASURE", {}, {}, 403, "관리자만 사유를"),
    ("boss", "MEASURE", {}, {"reason": "   "}, 400, "왜 접는지"),
    ("boss", "MEASURE", {}, {"reason": "손님이 취소함"}, 200, None),
    ("boss", "RECEIVED", {"expected": EXPECTED}, {"reason": "그래도"}, 400, "표시를 풀고"),
])
def test_휴지통에_보내기가_같다(twin, people, who, status, marks, body, code, says) -> None:
    order_id = _ghost(status=status, **marks)
    seen, got, answer = _press(twin, "naver_ingest_ghost_discard", people[who], body, order_id=order_id)
    assert got == code and (answer["error"] is None if says is None else says in answer["error"])
    assert (db_session.get(Order, order_id).deleted_at is not None) is (code == 200)
    assert bool(seen.db.get(SecurityLog.__tablename__)) is (code == 200)


@pytest.mark.parametrize(("state", "says"), [("CANCEL_REQUEST", "아직 취소를 확정하지"), (None, "목록에 없습니다")])
def test_취소가_확정되지_않은_주문은_똑같이_막는다(twin, people, state, says) -> None:
    _seen, got, answer = _press(twin, "naver_ingest_ghost_discard", people["boss"], order_id=_ghost(state))
    assert got == 400 and says in answer["error"]


def test_목록이_잠갔다고_한_주문은_그_까닭으로_똑같이_막는다(twin, people) -> None:
    order_id = _ghost()
    row = {"order_id": order_id, "claim_phase": "done", "can_discard": False, "discard_block": "살아 있는 결제가 있습니다"}
    twin.swap("ghost_orders:find_ghost_orders", lambda *_args, **_kwargs: {"rows": [row]})
    _seen, got, answer = _press(twin, "naver_ingest_ghost_discard", people["boss"], order_id=order_id)
    assert (got, answer["error"]) == (400, "살아 있는 결제가 있습니다 — 재결제로 정리하세요.")


@pytest.mark.parametrize("failure", FAILURES)
def test_휴지통에_보내다_실패하면_똑같이_되돌린다(twin, people, caplog, failure) -> None:
    error, says = FAILURES[failure]
    twin.swap("foms.services.orders.soft_delete:soft_delete_order", _broken(error))
    order_id = _ghost()
    _seen, got, answer = _press(twin, "naver_ingest_ghost_discard", people["boss"], order_id=order_id)
    assert got == 400 and answer["error"].startswith(says) and "비밀" not in answer["error"]
    _same_log(caplog, "유령 주문 취소 처리 실패")


def _same_log(caplog, words: str) -> None:
    """옛 코드와 새 코드가 같은 로그를 한 줄씩 남겼는지 본다."""
    lines = [(one.name, one.levelname, one.msg, one.getMessage(), bool(one.exc_info))
             for one in caplog.records if words in one.getMessage()]
    assert len(lines) == 2 and lines[0] == lines[1]


# --- 다시 결제 표시

@pytest.mark.parametrize("who", ["boss", "staff"])
@pytest.mark.parametrize(("state", "marks", "body", "code"), [
    ("CANCEL_DONE", {}, {"expected": True, "note": "  내일 결제 " + "가" * 300}, 200),
    ("CANCEL_REQUEST", {}, {"expected": 1}, 200),
    (None, {}, {"expected": True}, 400),
    ("CANCEL_DONE", {"expected": EXPECTED}, {"expected": False, "note": "안 한다고 함"}, 200),
    (None, {"expected": EXPECTED}, None, 200),
    ("CANCEL_DONE", {}, {}, 200),
])
def test_다시_결제_예정_표시가_같다(twin, people, who, state, marks, body, code) -> None:
    order_id = _ghost(state, **marks)
    _seen, got, answer = _press(twin, "naver_ingest_ghost_repay_expected", people[who], body, order_id=order_id)
    assert got == code
    if code == 200:
        mark = answer["data"]["repay_expected"]
        assert bool(mark) is bool(body and body.get("expected"))


@pytest.mark.parametrize("who", ["boss", "staff"])
@pytest.mark.parametrize(("marks", "body", "code", "says"), [
    ({"expected": EXPECTED}, {"settled": True, "note": " 계좌로 받음 " + "가" * 300}, 200, None),
    ({"expected": EXPECTED}, {"settled": True, "note": "  "}, 400, "어떻게 받았는지"),
    ({}, {"settled": True, "note": "계좌로 받음"}, 400, "재결제 예정으로 표시된"),
    ({"settled": EXPECTED}, {"settled": False}, 200, None),
    ({}, None, 200, None),
])
def test_다시_결제_받음_표시가_같다(twin, people, who, marks, body, code, says) -> None:
    order_id = _ghost(**marks)
    _seen, got, answer = _press(twin, "naver_ingest_ghost_repay_settled", people[who], body, order_id=order_id)
    assert got == code and (says is None or says in answer["error"])


@pytest.mark.parametrize(("view", "body"), [
    ("naver_ingest_ghost_repay_expected", {"expected": False}), ("naver_ingest_ghost_repay_settled", {"settled": True})])
def test_없는_주문에는_표시를_똑같이_막는다(twin, people, view, body) -> None:
    _seen, got, answer = _press(twin, view, people["boss"], body, order_id=99999)
    assert (got, answer["error"]) == (400, "주문을 찾을 수 없습니다.")


@pytest.mark.parametrize(("view", "path"), [
    ("naver_ingest_ghost_discard", "order_id"), ("naver_ingest_ghost_repay_expected", "order_id"),
    ("naver_ingest_ghost_repay_settled", "order_id"), ("naver_ingest_repay_reconcile", "link_id")])
def test_작업대가_닫힌_사람은_똑같이_막는다(twin, people, view, path) -> None:
    twin.swap("foms.services.feature_flags:is_naver_workbench_enabled", lambda _user_id: False)
    order_id = _ghost(expected=EXPECTED)
    seen, got, answer = _press(twin, view, people["boss"], {"expected": True, "settled": True, "note": "a"}, **{path: order_id})
    assert got == 403 and answer["error"].startswith("이 화면에서는") and not seen.db


# --- 붙이기와 되돌리기

def _house(relation: str | None = None, *, status: str = "RECEIVED", state: str | None = None, **marks: Any) -> tuple[int, int]:
    """(옛 결제가 ``state`` 인 주문, 새로 들어온 집의 연결 줄). ``relation`` 을 주면 이미 붙어 있다."""
    order_id = _ghost(state, status, **marks)
    owner = db_session.get(Order, order_id) if relation else None
    made = link(owner, "N-NEW", 1, relation=relation or "NEW")
    link(owner, "N-NEW", 2, relation=relation or "NEW")
    return order_id, made.id


@pytest.mark.parametrize(("already", "relation", "code"), [
    (None, " addon ", 200), (None, "REPAY", 200), ("ADDON", "ADDON", 200), ("ADDON", "REPAY", 200), (None, "NOPE", 400)])
def test_붙이기가_같다(twin, people, already, relation, code) -> None:
    order_id, link_id = _house(already, expected=EXPECTED)
    seen, got, answer = _press(twin, "naver_ingest_attach_order", people["staff"],
                               {"order_id": str(order_id), "relation": relation}, link_id=link_id)
    assert got == code and bool(seen.db.get(SecurityLog.__tablename__)) is (code == 200)
    if code == 200:
        assert answer["data"]["edit_url"].endswith(f"{order_id}?open=erp-order")
        assert seen.db.get(OrderEvent.__tablename__)


def test_이미_붙은_것을_또_붙여도_주문_변경_이력은_늘지_않는다(twin, people) -> None:
    order_id, link_id = _house()
    attach_link_to_order(db_session, link_id=link_id, order_id=order_id, relation="ADDON")
    seen, got, _answer = _press(twin, "naver_ingest_attach_order", people["staff"],
                                {"order_id": order_id, "relation": "ADDON"}, link_id=link_id)
    assert got == 200 and seen.db.get(SecurityLog.__tablename__) and not seen.db.get(OrderEvent.__tablename__)


@pytest.mark.parametrize("view", ["naver_ingest_attach_order", "naver_ingest_repay_reconcile"])
@pytest.mark.parametrize("body", [None, {}, {"order_id": 0}, {"order_id": -3}, {"order_id": "글자"}, {"order_id": [1]}])
def test_주문_번호가_없거나_틀리면_똑같이_막는다(twin, people, view, body) -> None:
    seen, got, answer = _press(twin, view, people["boss"], body, link_id=1)
    assert got == 400 and "주문을 지정하세요" in answer["error"] and not seen.db


@pytest.mark.parametrize("failure", FAILURES)
@pytest.mark.parametrize(("view", "broken", "relation", "words"), [
    ("naver_ingest_attach_order", "promotion:attach_link_to_order", None, "기존 주문 연결 실패"),
    ("naver_ingest_detach_order", "promotion:detach_link_from_order", "ADDON", "연결 되돌리기 실패"),
    ("naver_ingest_detach_order", "promotion:undo_created_order", "NEW", "주문 만들기 되돌리기 실패"),
    ("naver_ingest_repay_reconcile", "repay_reconcile:run_reconcile", None, "재결제 정리 실패"),
])
def test_저장하다_실패하면_똑같이_되돌리고_로그를_남긴다(twin, people, caplog, view, broken, relation, words, failure) -> None:
    error, says = FAILURES[failure]
    order_id, link_id = _house(relation, state="CANCEL_DONE")
    twin.swap(broken, _broken(error))
    seen, got, answer = _press(twin, view, people["boss"],
                               {"order_id": order_id, "relation": "REPAY", "fork": "SUCCEED"}, link_id=link_id)
    assert got == 400 and answer["error"].startswith(says) and not seen.db
    _same_log(caplog, words)


@pytest.mark.parametrize(("who", "relation", "status", "body", "code"), [
    ("staff", "ADDON", "MEASURE", {"reason": "잘못 붙임"}, 200),
    ("staff", "REPAY", "RECEIVED", None, 200),
    ("staff", "NEW", "RECEIVED", None, 200),
    ("boss", "NEW", "MEASURE", {"reason": " 잘못 만듦 "}, 200),
    ("boss", "NEW", "MEASURE", {}, 400),
    ("manager", "NEW", "MEASURE", {"reason": "잘못 만듦"}, 400),
    ("staff", None, "RECEIVED", None, 400),
])
def test_되돌리기가_같다(twin, people, who, relation, status, body, code) -> None:
    made = order(status, data=data())
    owner = made if relation else None
    link_id = link(owner, "N-ONE", 1, relation=relation or "NEW").id
    order_id = made.id
    seen, got, _answer = _press(twin, "naver_ingest_detach_order", people[who], body, link_id=link_id)
    assert got == code
    assert (db_session.get(Order, order_id).deleted_at is not None) is (code == 200 and relation == "NEW")
    assert (db_session.get(ExternalOrderLink, link_id).order_id is None) is (code == 200 or relation is None)


def test_없는_줄은_되돌리지_않고_똑같이_막는다(twin, people) -> None:
    _seen, got, answer = _press(twin, "naver_ingest_detach_order", people["boss"], link_id=99999)
    assert got == 400 and answer["error"]


def test_되돌린_주문이_없으면_이력도_똑같이_없다(twin, people) -> None:
    _order_id, link_id = _house("ADDON")
    twin.swap("promotion:detach_link_from_order", lambda *_args, **_kwargs: (0, None))
    seen, got, _answer = _press(twin, "naver_ingest_detach_order", people["boss"], link_id=link_id)
    assert got == 200 and not seen.db.get(OrderEvent.__tablename__)


# --- 다시 결제 정리

@pytest.mark.parametrize(("who", "state", "status", "asked", "code", "says"), [
    ("staff", "CANCEL_DONE", "MEASURE", {"fork": "succeed", "relation": "repay"}, 200, None),
    ("staff", None, "RECEIVED", {"fork": "SUCCEED", "relation": "ADDON"}, 200, None),
    ("staff", "CANCEL_DONE", "RECEIVED", {"fork": "DISCARD", "relation": "REPAY"}, 200, None),
    ("boss", "CANCEL_DONE", "MEASURE", {"fork": "DISCARD", "relation": "REPAY", "reason": " 다시 삼 "}, 200, None),
    ("boss", "CANCEL_DONE", "MEASURE", {"fork": "DISCARD", "relation": "REPAY", "reason": " "}, 400, "왜 접는지"),
    ("manager", "CANCEL_DONE", "MEASURE", {"fork": "DISCARD", "relation": "REPAY", "reason": "다시 삼"}, 400, "관리자만"),
    ("boss", None, "RECEIVED", {"fork": "DISCARD", "relation": "REPAY"}, 400, "살아 있습니다"),
    ("boss", "CANCEL_REQUEST", "RECEIVED", {"fork": "SUCCEED", "relation": "REPAY"}, 400, "확정하지 않았습니다."),
    ("boss", "CANCEL_DONE", "RECEIVED", {"relation": "REPAY"}, 400, "알 수 없는 갈래"),
    ("boss", "CANCEL_DONE", "RECEIVED", {"fork": "SUCCEED"}, 400, "붙일 수 없는 관계"),
])
def test_다시_결제_정리가_같다(twin, people, who, state, status, asked, code, says) -> None:
    order_id, link_id = _house(status=status, state=state, expected=EXPECTED)
    seen, got, answer = _press(twin, "naver_ingest_repay_reconcile", people[who], {"order_id": order_id, **asked}, link_id=link_id)
    assert got == code, answer
    assert bool(seen.db.get(SecurityLog.__tablename__)) is (code == 200)
    if says:
        assert says in answer["error"]
        return
    discarded = asked["fork"] == "DISCARD"
    assert answer["data"]["discarded"] is discarded and (answer["data"]["deposit"] is None) is discarded
    assert seen.db.get(OrderEvent.__tablename__)
    assert bool(answer["data"]["origin_alive"]) is (state is None)


@pytest.mark.parametrize("known", [True, False])
def test_후보가_아니거나_없는_줄이면_정리를_똑같이_막는다(twin, people, known) -> None:
    order_id, link_id = _house(state="CANCEL_DONE")
    stranger = order(phone="01099998888").id
    db_session.get(Order, stranger).customer_name = "이영희"
    db_session.get(Order, stranger).address = "제주도 제주시"
    _seen, got, answer = _press(twin, "naver_ingest_repay_reconcile", people["boss"],
                                {"order_id": stranger if known else order_id, "relation": "REPAY", "fork": "SUCCEED"},
                                link_id=link_id if known else 99999)
    assert got == 400 and ("후보가 아닙니다" if known else "수집 기록을 찾을 수 없습니다") in answer["error"]


@pytest.mark.parametrize("changed", [True, False])
@pytest.mark.parametrize("fork", ["SUCCEED", "DISCARD"])
def test_정리하는_사이_주문이_사라져도_답이_같다(twin, people, fork, changed) -> None:
    """후보와 결과의 빈칸을 채우는 값, 바뀐 것이 없을 때 이력을 남기지 않는 것까지 본다."""
    order_id, link_id = _house(state="CANCEL_DONE")
    twin.swap("order_candidates:find_order_candidates", lambda *_args, **_kwargs: [
        {"order_id": 88888, "naver_alive_rows": [{"id": 1}] if changed else None}])
    twin.swap("repay_reconcile:run_reconcile", lambda *_args, **_kwargs: {
        "fork": fork, "order_id": order_id, "attached": 0, "changed": changed, "discarded": False})
    seen, got, answer = _press(twin, "naver_ingest_repay_reconcile", people["boss"],
                               {"order_id": 88888, "relation": "REPAY", "fork": fork}, link_id=link_id)
    assert got == 200 and answer["data"]["deposit"] is None
    assert answer["data"]["origin_alive"] == ([{"id": 1}] if fork == "SUCCEED" and changed else [])
    assert bool(seen.db.get(OrderEvent.__tablename__)) is (fork == "SUCCEED" and changed)
