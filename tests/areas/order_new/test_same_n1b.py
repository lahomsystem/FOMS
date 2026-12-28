"""초안 저장과 빈 초안 판정을 옛 코드와 나란히 돌려 같은지 본다."""

from __future__ import annotations

import datetime
import itertools
import re
from collections.abc import Iterator
from types import SimpleNamespace
from typing import Any

import pytest
from sqlalchemy import event, text

from foms.areas.order_new.service import draft_blank as new_blank
from foms.areas.order_new.service import drafts as new_drafts
from foms.services import order_draft_blank as old_blank
from foms.services import order_draft_service as old_drafts
from models import Order, OrderDraft, User
from tests.postgres._helpers import pg_session

NOW = datetime.datetime(2026, 1, 2, 3, 4, 5)
TODAY = "2026-01-02"
CLOCK = [NOW]


class FrozenDatetime(datetime.datetime):
    @classmethod
    def now(cls, tz: Any = None) -> datetime.datetime:
        return CLOCK[0]


def stamp(mapper: Any, connection: Any, draft: OrderDraft) -> None:
    """저장 시각을 비워 둔 새 줄에 고정한 시계의 시각을 적는다.

    모델의 기본값 함수를 바꿔치기하면 안 된다. SQLAlchemy 는 그 표에 처음 쓸 때 기본값을 외워 두므로,
    앞서 다른 시험이 같은 표에 쓴 적이 있으면 바꾼 값이 쓰이지 않는다.
    """
    if draft.updated_at is None:
        draft.updated_at = CLOCK[0]


@pytest.fixture(autouse=True)
def frozen(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    CLOCK[0] = NOW
    clock = SimpleNamespace(datetime=FrozenDatetime, timedelta=datetime.timedelta)
    for module in (old_drafts, new_drafts):
        monkeypatch.setattr(module, "datetime", clock)
        monkeypatch.setattr(module, "get_today_kst", lambda: datetime.date(2026, 1, 2))
    for module in (old_blank, new_blank):
        monkeypatch.setattr(module, "orderer_select_options", lambda: ["첫발주사", "둘째"])
    event.listen(OrderDraft, "before_insert", stamp)
    yield
    event.remove(OrderDraft, "before_insert", stamp)


USER_IDS = itertools.count(790_001)
ORDER_IDS = itertools.count(860_001)


def make_user(db: Any) -> int:
    user_id = next(USER_IDS)
    db.add(User(id=user_id, username=f"same_n1b_{user_id}", password="x", name="작업자", role="STAFF", is_active=True))
    db.commit()
    return user_id


def make_order(db: Any) -> int:
    order_id = next(ORDER_IDS)
    db.add(Order(id=order_id, received_date="2026-01-01", customer_name="손님", phone="010-0000-0000", address="어딘가", product="장"))
    db.commit()
    return order_id


def rows(db: Any, user_id: int) -> list[str]:
    """저장된 줄을 칸 차례까지 글자로 읽는다. 줄 번호·사람·만든 시각은 뺀다."""
    found = db.execute(
        text("SELECT * FROM order_drafts WHERE user_id = :u ORDER BY draft_key"), {"u": user_id}
    ).mappings().all()
    raw = db.execute(
        text("SELECT payload::text FROM order_drafts WHERE user_id = :u ORDER BY draft_key"), {"u": user_id}
    ).scalars().all()
    skip = {"id", "user_id", "created_at", "payload"}
    return [repr([(k, v) for k, v in row.items() if k not in skip]) + payload for row, payload in zip(found, raw)]


def payload(data: dict[str, Any] | None = None, **extra: Any) -> dict[str, Any]:
    return {"schema_version": 1, "step": 1, "data": {"customer_name": "가상손님"} if data is None else data, **extra}


def save(module: Any, db: Any, user_id: int, **kwargs: Any) -> tuple:
    """한 번 저장하고 답(또는 오류)과 SQL 목록을 돌려준다."""
    statements: list[str] = []

    def note(conn: Any, cursor: Any, statement: str, *args: Any) -> None:
        statements.append(re.sub(r"sa_savepoint_\d+", "sp", statement))

    args = {"draft_key": "new.a", "step": 2, "payload": payload(), **kwargs}
    args["payload"] = dict(args["payload"]) if isinstance(args["payload"], dict) else args["payload"]
    engine = db.get_bind()
    event.listen(engine, "before_cursor_execute", note)
    try:
        row = module.upsert_draft(db, user_id=user_id, **args)
        answer: tuple = ("none",) if row is None else ("row", row.draft_key, row.step, repr(row.payload), row.updated_at, row.expires_at, row.order_id)
        db.commit()
    except Exception as error:  # noqa: BLE001 — 어떤 오류가 나는지 그대로 견준다
        db.rollback()
        answer = ("error", type(error), str(error), repr(getattr(error, "current", None)))
    finally:
        event.remove(engine, "before_cursor_execute", note)
    return answer, statements


LATER = NOW + datetime.timedelta(minutes=5)
FIRST = "2026-01-02 03:04:05"
OTHER = payload({"customer_name": "다른손님", "items": [{"product_name": "장"}]})
SCENARIOS = {
    "새로 만들기": [{}],
    "편집 열쇠 만료": [{"draft_key": " edit.7 "}],
    "빈 것은 안 만듦": [{"payload": payload({"orderer": "첫발주사", "received_date": TODAY, "deposit": "0원"})}],
    "늦게 온 빈 것": [{"payload": payload({}), "late": True}],
    "늦게 왔는데 지워짐": [{"late": True, "if_match": FIRST}],
    "늦게 왔고 표식 없음": [{"late": True}],
    "표식만 들고 새로": [{"if_match": FIRST}],
    "열쇠 없음": [{"draft_key": "  "}],
    "모양 틀림": [{"payload": {"data": {}}}],
    "이어 쓰기": [{}, {"payload": OTHER}],
    "표식 맞음": [{}, {"payload": OTHER, "if_match": FIRST}],
    "표식 틀림": [{}, {"payload": OTHER, "if_match": "2020-01-01 00:00:00"}],
    "표식 틀려도 같은 내용": [{}, {"if_match": "2020-01-01 00:00:00"}],
    "늦게 온 다른 내용": [{}, {"payload": OTHER, "late": True}],
    "늦게 온 같은 내용": [{}, {"late": True}],
    "늦게 왔지만 표식 맞음": [{}, {"payload": OTHER, "late": True, "if_match": FIRST}],
    "있는 것은 비워도 고침": [{}, {"payload": payload({})}],
}


def play(module: Any, db: Any, steps: list[dict[str, Any]], order_id: int | None = None) -> tuple:
    user_id = make_user(db)
    seen = []
    for index, kwargs in enumerate(steps):
        CLOCK[0] = NOW if index == 0 else LATER
        extra = {"order_id": order_id} if order_id else {}
        seen.append(save(module, db, user_id, **kwargs, **extra))
    return seen, rows(db, user_id)


@pytest.mark.parametrize("name", list(SCENARIOS))
def test_upsert_draft(pg_engine: Any, name: str) -> None:
    db = pg_session(pg_engine)
    try:
        assert play(new_drafts, db, SCENARIOS[name]) == play(old_drafts, db, SCENARIOS[name])
    finally:
        db.close()


def test_upsert_draft_keeps_order_id(pg_engine: Any) -> None:
    db = pg_session(pg_engine)
    try:
        order_id = make_order(db)
        steps = [{"draft_key": "edit.1"}, {"draft_key": "edit.1", "payload": OTHER}]
        old = play(old_drafts, db, steps, order_id)
        assert f"('order_id', {order_id})" in old[1][0]
        assert play(new_drafts, db, steps, order_id) == old
    finally:
        db.close()


def test_upsert_draft_adds_order_id_later(pg_engine: Any) -> None:
    """처음에는 주문 없이 만들고 이어 쓸 때 주문 번호가 붙는다."""
    db = pg_session(pg_engine)
    try:
        order_id = make_order(db)
        stored = []
        for module in (old_drafts, new_drafts):
            user_id = make_user(db)
            CLOCK[0] = NOW
            save(module, db, user_id)
            CLOCK[0] = LATER
            assert save(module, db, user_id, order_id=order_id)[0][0] == "row"
            stored.append(rows(db, user_id))
        assert f"('order_id', {order_id})" in stored[0][0]
        assert stored[1] == stored[0]
    finally:
        db.close()


def test_upsert_draft_deleted_while_saving(pg_engine: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    """고치려고 읽은 바로 뒤에 초안이 지워지면 없어진 초안으로 답한다."""
    db, other = pg_session(pg_engine), pg_session(pg_engine)
    try:
        answers = []
        for module in (old_drafts, new_drafts):
            user_id = make_user(db)
            CLOCK[0] = NOW
            save(module, db, user_id)
            real = module.get_draft

            def read_then_delete(session: Any, owner: int, key: str, real: Any = real) -> Any:
                row = real(session, owner, key)
                other.execute(text("DELETE FROM order_drafts WHERE user_id = :u"), {"u": owner})
                other.commit()
                return row

            monkeypatch.setattr(module, "get_draft", read_then_delete)
            answers.append(save(module, db, user_id, payload=OTHER))
            monkeypatch.setattr(module, "get_draft", real)
        assert answers[0][0][1] is old_drafts.OrderDraftNotFoundError
        assert answers[1] == answers[0]
    finally:
        db.close()
        other.close()


@pytest.mark.parametrize("late", [False, True], ids=["마지막 저장이 이김", "늦게 온 저장은 충돌"])
def test_upsert_draft_two_first_saves(pg_engine: Any, monkeypatch: pytest.MonkeyPatch, late: bool) -> None:
    """두 첫 저장이 겹쳐 읽을 때는 없었는데 넣을 때는 있는 경우."""
    db = pg_session(pg_engine)
    try:
        results = []
        for module in (old_drafts, new_drafts):
            user_id = make_user(db)
            CLOCK[0] = NOW
            save(module, db, user_id)
            real, calls = module.get_draft, []

            def miss_once(session: Any, owner: int, key: str, real: Any = real, calls: list = calls) -> Any:
                calls.append(key)
                return None if len(calls) == 1 else real(session, owner, key)

            monkeypatch.setattr(module, "get_draft", miss_once)
            CLOCK[0] = LATER
            results.append((save(module, db, user_id, payload=OTHER, late=late), rows(db, user_id)))
            monkeypatch.setattr(module, "get_draft", real)
        assert results[0][0][0][0] == ("error" if late else "row")
        assert results[1] == results[0]
    finally:
        db.close()


@pytest.mark.parametrize("first, second", [(old_drafts, new_drafts), (new_drafts, old_drafts)],
                         ids=["옛것이 만들고 새것이 이어 씀", "새것이 만들고 옛것이 이어 씀"])
def test_upsert_draft_continues_other_code(pg_engine: Any, first: Any, second: Any) -> None:
    db = pg_session(pg_engine)
    try:
        mixed_user, plain_user = make_user(db), make_user(db)
        for user_id, modules in ((mixed_user, (first, second)), (plain_user, (old_drafts, old_drafts))):
            CLOCK[0] = NOW
            assert save(modules[0], db, user_id)[0][0] == "row"
            CLOCK[0] = LATER
            assert save(modules[1], db, user_id, payload=OTHER, if_match=FIRST)[0][0] == "row"
        assert rows(db, mixed_user) == rows(db, plain_user)
    finally:
        db.close()


def test_draft_errors_are_the_old_classes() -> None:
    for name in ("OrderDraftConflictError", "OrderDraftUnchanged", "OrderDraftNotFoundError"):
        assert getattr(new_drafts, name) is getattr(old_drafts, name)


BLANK_CASES = [
    {}, None, "글", {"orderer": "첫발주사"}, {"orderer": " 라홈 "}, {"orderer": "둘째"},
    {"received_date": TODAY}, {"deposit": "0"}, {"items": [{"color": "상담"}]}, {"items": [{"color": "흰색"}]},
    {"memo": "x"},
]


@pytest.mark.parametrize("names", [["첫발주사", "둘째"], []], ids=["목록 있음", "목록 빔"])
def test_blank_draft_default_orderer(monkeypatch: pytest.MonkeyPatch, names: list[str]) -> None:
    for module in (old_blank, new_blank):
        monkeypatch.setattr(module, "orderer_select_options", lambda: names)
    assert new_blank._default_orderer() == old_blank._default_orderer()
    for data in BLANK_CASES:
        assert new_blank.is_blank_draft_data(data, today_kst=TODAY) == old_blank.is_blank_draft_data(data, today_kst=TODAY), data


def test_blank_default_is_read_every_time(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(new_blank, "orderer_select_options", list)
    monkeypatch.setattr(new_blank, "current_company", lambda: SimpleNamespace(default_orderer="딴회사"))
    assert new_blank._default_orderer() == "딴회사"
