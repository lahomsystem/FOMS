"""견주는 도구가 그 요청이 한 일만 적는지."""

from __future__ import annotations

import logging
import threading
from typing import Any

import pytest
from sqlalchemy import text

from db import db_session, engine
from tests.areas.drawing_fix.both_sides import NOT_OURS


def _ask() -> None:
    """DB 에 한 번 묻는다."""
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def _in_a_thread(work: Any) -> str:
    """다른 스레드에서 하고 끝날 때까지 기다린다."""
    other = threading.Thread(target=work)
    other.start()
    other.join()
    return "답"


def test_a_question_from_another_thread_is_left_out(both: Any) -> None:
    assert both.compare(lambda: _in_a_thread(_ask), lambda: "답")["trace"] == []


def test_a_log_from_another_thread_is_left_out(both: Any) -> None:
    said = lambda: logging.getLogger("foms.test").warning("다른 스레드의 말")  # noqa: E731 — 한 줄짜리 할 일
    assert both.compare(lambda: _in_a_thread(said), lambda: "답")["trace"] == []


def test_a_reclaimed_connection_notice_is_left_out(both: Any) -> None:
    def old() -> str:
        logging.getLogger(NOT_OURS).warning("[DB-LEAK] gc_reclaimed")
        return "답"

    assert both.compare(old, lambda: "답")["trace"] == []


@pytest.mark.parametrize("work", [_ask, lambda: logging.getLogger("foms.test").warning("제 말")], ids=["물음", "로그"])
def test_own_work_still_counts(both: Any, work: Any) -> None:
    def old() -> str:
        work()
        return "답"

    with pytest.raises(AssertionError, match="1번째 걸음부터 다르다"):
        both.compare(old, lambda: "답")
    db_session.remove()
