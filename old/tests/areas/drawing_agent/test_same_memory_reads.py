"""그림 기억을 읽는 새 조회가 옛 코드와 같은 SQL 을 보내고, 기간의 처음과 끝을 똑같이 가르는지 본다."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager
from datetime import timedelta
from typing import Any

import pytest
from sqlalchemy import event

from db import db_session
from foms.areas.drawing_agent.service import account as new_account
from foms.areas.drawing_agent.service import digest as new_digest
from foms.areas.drawing_agent.service import notes as new_notes
from foms.services import drawing_agent_account as old_account
from foms.services import drawing_agent_digest as old_digest
from foms.services import drawing_agent_notes as old_notes
from tests.areas.drawing_agent import world
from tests.areas.drawing_agent.world import NOW

TICK = timedelta(seconds=1)
START = old_notes.week_start(NOW) - timedelta(days=7)
END = old_notes.week_start(NOW)
REVIEW = {"seen": ["dup"], "off": []}


@contextmanager
def _sent() -> Iterator[list[tuple[str, str]]]:
    """그 사이에 데이터베이스로 보낸 조회와 값. 설정을 읽는 줄은 뺀다(공통 문이 읽어서 글자가 다르다)."""
    found: list[tuple[str, str]] = []

    def note(_conn: Any, _cursor: Any, statement: str, values: Any, *_rest: Any) -> None:
        if statement.startswith("SELECT") and "system_settings" not in statement:
            found.append((" ".join(statement.split()), str(values)))

    engine = db_session.get_bind()
    event.listen(engine, "before_cursor_execute", note)
    try:
        yield found
    finally:
        event.remove(engine, "before_cursor_execute", note)


def _same_reads(old: Callable[[], Any], new: Callable[[], Any]) -> Any:
    """답도, 보낸 SQL 도 같아야 한다. 차례나 개수 제한이 빠진 것은 답만 봐서는 드러나지 않는다."""
    seen = []
    for run in (old, new):
        db_session.expunge_all()
        with _sent() as statements:
            answer = run()
        seen.append((answer, statements))
        db_session.rollback()
    assert seen[1] == seen[0]
    assert seen[0][1], "보낸 SQL 이 하나도 없으면 견준 것이 아니다"
    return seen[0][0]


def _around_the_week() -> dict[str, int]:
    """한 주의 처음과 끝 바로 앞 · 그 순간에 바뀐 그림을 주문 하나에 하나씩 둔다."""
    times = {"처음 앞": START - TICK, "처음": START, "끝 앞": END - TICK, "끝": END}
    orders = {}
    for number, (name, at) in enumerate(times.items()):
        orders[name] = world.order(world.wizard({"id": "1", "review": REVIEW}))
        world.memory(orders[name], f"그림{number}", world.vector(number), name, at=at)
    return orders


def test_a_week_starts_on_its_first_moment_and_ends_before_the_next(app: Any) -> None:
    _around_the_week()
    found = _same_reads(lambda: old_notes.label_stats(db_session, START, END), lambda: new_notes.label_stats(db_session, START, END))
    assert (found["labels"], found["new_rows"]) == (2, 2)
    assert {ai_label[1] for ai_label in found["top_changes"]} == {"처음", "끝 앞"}
    reviewed = _same_reads(lambda: old_notes.review_stats(db_session, START, END), lambda: new_notes.review_stats(db_session, START, END))
    assert reviewed == {"dup": {"seen": 2, "off": 0}}


def test_new_rows_are_counted_by_when_they_were_made(app: Any) -> None:
    order_id = world.order()
    world.memory(order_id, "지난 달에 생김", world.vector(1), "사진", created_at=START - timedelta(days=30))
    world.memory(order_id, "이번 주에 생김", world.vector(2), "사진", updated_at=END + TICK)
    found = _same_reads(lambda: old_notes.label_stats(db_session, START, END), lambda: new_notes.label_stats(db_session, START, END))
    assert (found["labels"], found["new_rows"]) == (1, 1)


def test_pictures_without_features_are_not_compared(app: Any) -> None:
    for number in range(3):
        world.memory(world.order(), f"그림{number}", world.vector(number) if number else None, "사진", at=NOW - TICK)
    _same_reads(lambda: old_notes.find_questions(db_session, NOW, []), lambda: new_notes.find_questions(db_session, NOW, []))


@pytest.mark.parametrize("since", [None, START])
def test_pages_read_the_same_way(app: Any, since: Any) -> None:
    _around_the_week()
    pages = _same_reads(
        lambda: old_digest.memory_page(db_session, since=since, after=0, limit=2, secret="지어낸 값"),
        lambda: new_digest.memory_page(db_session, since=since, after=0, limit=2, secret="지어낸 값"))
    assert len(pages["items"]) == 2 and pages["next"]
    sheets = _same_reads(lambda: old_digest.sheets_page(db_session, since=since, after=0, limit=2),
                         lambda: new_digest.sheets_page(db_session, since=since, after=0, limit=2))
    assert len(sheets["items"]) == 2 and sheets["next"]
    _same_reads(lambda: old_digest.summary(db_session), lambda: new_digest.summary(db_session))


def test_an_answer_reads_only_the_two_pictures(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for code in (old_notes, new_notes):
        monkeypatch.setattr(code, "now_utc_naive", lambda: NOW)
    base, worker = world.vector(1), world.person()
    pair = [world.memory(world.order(), f"그림{n}", world.vector(n + 2, base, 0.005), label) for n, label in enumerate(("사진", "서랍 단면"))]
    side = {n: {"mem": mem, "order": 1, "key": "k", "label": label} for n, mem, label in zip("ab", pair, ("사진", "서랍 단면"), strict=True)}
    world.store_book({"v": 1, "notes": [{"id": "2026-W11", "questions": [{"id": "q1", **side}]}]})
    found = _same_reads(lambda: old_notes.answer(db_session, "2026-W11", "q1", "a", worker),
                        lambda: new_notes.answer(db_session, "2026-W11", "q1", "a", worker))
    assert found["questions"][0]["answer"]["choice"] == "a"


def test_the_account_is_made_once_with_a_long_random_password(app: Any, monkeypatch: pytest.MonkeyPatch) -> None:
    for code in (old_account, new_account):
        sizes: list[int] = []
        monkeypatch.setattr(code.secrets, "token_urlsafe", lambda size, kept=sizes: kept.append(size) or "지어낸-Pass-1234!")
        first = code.ensure_agent_user(db_session).id
        assert code.ensure_agent_user(db_session).id == first
        assert sizes == [48]
        db_session.rollback()
