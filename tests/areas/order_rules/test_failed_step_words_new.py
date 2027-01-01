"""업무 규칙의 거절을 받는 자리에 컴퓨터 오류가 섞여 들어와도 그 글은 화면으로 나가지 않는다(새 코드)."""

from __future__ import annotations

import pytest

from tests.domains.test_failed_step_words import (  # noqa: F401 — 같은 시험을 새 코드로 한 번 더 돌린다
    _switches,
    fuse,
    test_a_step_that_is_not_a_number,
    test_whichever_step_fails_the_screen_gets_our_words,
)


@pytest.fixture(autouse=True)
def code(monkeypatch) -> None:
    monkeypatch.setenv("FOMS_NEW_AREAS", "order_new,order_stage,order_save,order_changes,settlement")
