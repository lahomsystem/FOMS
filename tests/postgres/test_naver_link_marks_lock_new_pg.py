"""PostgreSQL 두 연결 — 새 코드도 네이버 연결 줄의 표시를 적을 때 다른 사람이 적은 표시를 지우지 않는다.

장면은 옛 코드의 시험과 같고, 부르는 함수만 새 코드의 것으로 바꾼다.
"""

from __future__ import annotations

import pytest

from foms.areas.naver.service import (
    cancel, claim_approve, claim_refresh, dispatch, ingest, place_order, promotion, return_reject, return_request)
from tests.postgres.test_naver_link_marks_lock_pg import (  # noqa: F401
    JOBS,
    Code,
    _house_of,
    pg_app,
    test_a_job_holds_no_line_while_naver_is_answering,
    test_a_job_keeps_what_others_wrote_while_naver_was_answering,
    test_a_job_locks_the_lines_of_a_house_in_number_order,
    test_collecting_does_not_hold_the_order_while_asking_naver,
    test_collecting_keeps_what_a_job_wrote,
    test_collecting_takes_the_order_before_its_line,
    test_collecting_waits_for_a_mark_that_is_being_written,
    test_locks_on_several_lines_are_asked_in_number_order,
    test_the_check_on_screen_waits_for_a_job,
    test_two_overlapping_reads_tell_people_once,
)


@pytest.fixture(name="code")
def _code(monkeypatch) -> Code:
    monkeypatch.setenv("FOMS_NEW_AREAS", "naver,naver_act,naver_desk,naver_dock")
    return Code(
        confirm=place_order.confirm_place_order, dispatch=dispatch.dispatch_order, cancel=cancel.cancel_order,
        request_return=return_request.request_return, approve_return=claim_approve.approve_return,
        reject_return=return_reject.reject_return, approve_cancel=claim_approve.approve_cancel,
        refresh=claim_refresh.refresh_claims, sweep=ingest.sync_naver_orders, promote=promotion.promote_link_to_order,
    )
