"""PostgreSQL 두 연결 — 새 코드도 네이버 연결 줄을 잡은 채 네이버를 기다리지 않고, 주문 만들기도 같은 차례로 잡는다.

장면은 옛 코드의 시험과 같고, 부르는 함수만 새 코드의 것으로 바꾼다.
"""

from __future__ import annotations

from tests.postgres.test_naver_link_marks_lock_new_pg import _code  # noqa: F401
from tests.postgres.test_naver_link_marks_wait_pg import (  # noqa: F401
    _house_of,
    test_a_house_with_nothing_to_send_says_why,
    test_a_line_that_cannot_be_sent_is_marked_after_the_answers,
    test_a_return_refused_for_a_missing_addon_says_why_on_every_line,
    test_an_old_failure_is_cleared_after_the_answer,
    test_an_old_failure_is_cleared_when_nothing_is_left_to_send,
    test_making_an_order_and_canceling_both_finish,
    test_making_an_order_locks_the_lines_of_a_house_in_number_order,
    test_pressing_make_order_twice_makes_one,
)
