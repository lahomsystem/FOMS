"""AS 를 접수하고 방문일을 잡고 끝내는 새 함수가 옛 함수와 똑같이 저장하고 똑같이 거절하는지 본다."""

from __future__ import annotations

from functools import partial
from typing import Any

import pytest

from db import db_session
from tests.areas.as_visits.register_pair import add_order, add_people, compare
from tests.areas.as_visits.service_pair import FINISH, PLACES, START, VISIT, act, opened, order_log


@pytest.fixture
def both(app, monkeypatch, caplog):
    """두 코드를 견주는 함수. 1번 사람이 누른다."""
    return partial(compare, app, monkeypatch, caplog, add_people()["office"])


def codes(left: Any) -> list[int]:
    """부른 것마다 받아들였는지(200) 거절했는지(409)."""
    return [status for status, _ in left.answers]


REOPEN = act("reopen_as_cycle", reason="다시 봐야 함")
CLEAR = act("clear_as_completed_date")
UNSCHEDULE = act("unschedule_as_cycle", reason="손님이 미룸")
CLOSE = act("close_as_without_visit", reason=" 전화로 끝남 ")
PRESSED = {"방문일": VISIT, "방문일 지움": UNSCHEDULE, "시작": START, "완료": FINISH, "다시 열기": REOPEN,
           "완료일 지움": CLEAR, "방문 없이 종료": CLOSE}
READY = {"접수": (), "진행": (START,), "완료": (START, FINISH)}
ALLOWED = {
    ("방문일", "접수"), ("방문일", "진행"), ("방문일 지움", "접수"), ("방문일 지움", "진행"), ("시작", "접수"),
    ("완료", "진행"), ("다시 열기", "완료"), ("완료일 지움", "접수"), ("완료일 지움", "진행"),
    ("방문 없이 종료", "접수"), ("방문 없이 종료", "진행"),
}


@pytest.mark.parametrize("ready", READY)
@pytest.mark.parametrize("name", PRESSED)
def test_each_step_from_each_state(both, name, ready):
    add_order(shipment={"construction_workers": ["김철수"], "as_billing": {"amount": 5000, "confirmed": True}})
    left = both(opened(), *READY[ready], PRESSED[name])
    assert codes(left)[-1] == (200 if (name, ready) in ALLOWED else 409)


@pytest.mark.parametrize("name", PRESSED)
def test_order_without_any_case(both, name):
    add_order()
    assert codes(both(PRESSED[name])) == [409]


GIVEN = {
    "schedule_as_cycle": {"visit_date": "2026-04-10"},
    "unschedule_as_cycle": {"reason": "미룸"},
    "start_as_cycle": {"reason": "방문", "description": "조정"},
    "complete_as_cycle": {"note": "고침"},
    "reopen_as_cycle": {"reason": "다시"},
    "clear_as_completed_date": {},
    "close_as_without_visit": {"reason": "전화로 끝남"},
}
READY_FOR = {"complete_as_cycle": (START,), "reopen_as_cycle": (START, FINISH)}


@pytest.mark.parametrize("name", GIVEN)
def test_same_request_twice_is_done_once(both, name):
    add_order()
    twice = act(name, idempotency_key="k1", **GIVEN[name])
    left = both(opened(), *READY_FOR.get(name, ()), twice, twice)
    assert codes(left)[-2:] == [200, 200]
    assert [answer[0] for _, answer in left.answers[-2:]] == [False, True]


@pytest.mark.parametrize("name", GIVEN)
def test_wrong_case_number(both, name):
    add_order()
    left = both(opened(), *READY_FOR.get(name, ()), act(name, cycle_id="다른 건", **GIVEN[name]))
    assert codes(left)[-1] == 409


@pytest.mark.parametrize("version", [1, 99])
@pytest.mark.parametrize("name", ["start_as_cycle", "complete_as_cycle", "reopen_as_cycle", "close_as_without_visit"])
def test_version_number(both, name, version):
    add_order()
    ready = (opened(), *READY_FOR.get(name, ()))
    fits = version == 1
    left = both(*ready, act(name, expected_version=len(ready) + 1 if fits else version, **GIVEN[name]))
    assert codes(left)[-1] == (200 if fits else 409)


@pytest.mark.parametrize("name", ["schedule_as_cycle", "unschedule_as_cycle", "complete_as_cycle", "reopen_as_cycle",
                                  "clear_as_completed_date"])
def test_extra_note_in_the_same_save(both, name):
    add_order()
    left = both(opened(), *READY_FOR.get(name, ()), act(name, sd_hook=order_log("부수 기록"), **GIVEN[name]))
    assert codes(left)[-1] == 200 and left.document["shipment"]["seen"][0][0] == "부수 기록"


OLD_STATUS = {"schedule_as_cycle": "AS_RECEIVED", "unschedule_as_cycle": "AS_RECEIVED", "start_as_cycle": "AS_RECEIVED",
              "complete_as_cycle": "AS", "reopen_as_cycle": "AS_COMPLETED", "clear_as_completed_date": "AS",
              "close_as_without_visit": "AS_RECEIVED"}


@pytest.mark.parametrize("bridge", [{}, {"legacy_bridge": True}, {"legacy_bridge": False}])
@pytest.mark.parametrize("name", OLD_STATUS)
def test_old_order_without_case_record(both, name, bridge):
    add_order(OLD_STATUS[name], shipment={"as_content": "옛 접수 글"})
    if name in ("start_as_cycle", "close_as_without_visit"):  # 건 기록을 세울지 고르는 칸이 없다
        bridge = {}
    left = both(act(name, **bridge, **GIVEN[name]))
    assert codes(left) == [200 if name == "close_as_without_visit" or bridge.get("legacy_bridge") else 409]


@pytest.mark.parametrize(("name", "given"), [
    ("schedule_as_cycle", {"visit_date": "4월 10일"}), ("schedule_as_cycle", {"visit_date": "2026-04-10", "visit_time": "25시"}),
    ("schedule_as_cycle", {"visit_date": "2026-04-10", "visit_time": ""}),
    ("unschedule_as_cycle", {"reason": " "}), ("unschedule_as_cycle", {"reason": "가" * 501}),
    ("start_as_cycle", {"reason": "", "description": "조정"}), ("start_as_cycle", {"reason": "방문", "description": ""}),
    ("start_as_cycle", {"reason": "가" * 501, "description": "조정"}),
    ("start_as_cycle", {"reason": "방문", "description": "가" * 5001}),
    ("reopen_as_cycle", {"reason": ""}), ("reopen_as_cycle", {"reason": "가" * 501}),
    ("complete_as_cycle", {"note": "가" * 5001}), ("complete_as_cycle", {"completed_date": "어제"}),
    ("close_as_without_visit", {"reason": "  "}), ("close_as_without_visit", {"reason": "가" * 501}),
    ("close_as_without_visit", {"reason": "가" * 500}), ("close_as_without_visit", {"reason": None}),
])
def test_words_that_do_not_fit(both, name, given):
    add_order()
    both(opened(), *READY_FOR.get(name, ()), act(name, **given))


def test_done_on_a_chosen_day_and_straight_from_received(both):
    add_order(shipment={"construction_workers": ["김철수"], "as_billing": {"amount": 5000, "confirmed": True}})
    left = both(opened(as_worker_names=["김철수"]), VISIT,
                act("complete_as_cycle", completed_date="2026-04-07", allow_from=("RECEIVED", "IN_PROGRESS")))
    case = left.document["as_lifecycle"]["cycles"][0]
    assert case["completed_date"] == "2026-04-07" and case["billing_snapshot"]["amount"] == 5000


@pytest.mark.parametrize("stage", ["CS", "CONSTRUCTION"])
@pytest.mark.parametrize("last", [FINISH, CLOSE])
def test_main_flow_left_in_cs(both, stage, last):
    add_order(stage)
    left = both(opened(), START, last)
    assert left.document["workflow"]["stage"] == ("COMPLETED" if stage == "CS" else "CONSTRUCTION")


def test_time_is_now_when_not_given(both):
    add_order()
    left = both(opened(now=None), act("start_as_cycle", reason="방문", description="조정", now=None),
                act("complete_as_cycle", now=None), act("reopen_as_cycle", reason="다시", now=None),
                act("close_as_without_visit", reason="끝", now=None))
    assert codes(left) == [200] * 5


def test_reopened_case_forgets_how_it_ended(both):
    add_order(shipment={"as_billing": {"amount": 5000, "confirmed": True}})
    left = both(opened(), CLOSE, REOPEN)
    case = left.document["as_lifecycle"]["cycles"][0]
    assert not {"completed_date", "no_visit", "billing_snapshot"} & set(case)


def changed_on_the_way(sd: dict[str, Any]) -> None:
    """방문일을 잡는 사이 기사가 바뀌고, 기사가 끝났다고 적은 건으로 만든다."""
    sd["shipment"]["construction_workers"] = ["이영희"]
    sd["as_lifecycle"]["cycles"][0]["installer_done_log_id"] = "기사 완료 줄"


def test_who_went_is_kept_when_the_case_ends(both):
    add_order(shipment={"construction_workers": ["김철수"], "main_installers": ["김철수"]})
    left = both(opened(), act("schedule_as_cycle", visit_date="2026-04-10", sd_hook=changed_on_the_way), START, FINISH)
    case = left.document["as_lifecycle"]["cycles"][0]
    last = case["assignees"][-1]
    assert (last["names"], last["at"], last["by_id"]) == (["이영희"], "2026-04-08T03:00:00", 1) and last["by"]
    assert case["installer_done_log_id"] == "기사 완료 줄"


def test_reopened_case_forgets_the_installer_was_done(both):
    add_order()
    left = both(opened(), act("schedule_as_cycle", visit_date="2026-04-10", sd_hook=changed_on_the_way),
                START, FINISH, REOPEN)
    assert "installer_done_log_id" not in left.document["as_lifecycle"]["cycles"][0]


@pytest.mark.parametrize(("stage", "order_id", "closed"), [("CS", 1, True), ("CONSTRUCTION", 1, False), ("CS", 99, False)])
def test_answer_when_an_order_left_in_cs_is_closed(app, stage, order_id, closed):
    add_people()
    add_order(stage)
    for module in PLACES["complete_as_cycle"]:
        with app.app_context():
            assert module.close_cs_left_after_as(db_session, order_id=order_id, actor_user_id=1) is closed
            db_session.rollback()


# ---- 접수 ----


@pytest.mark.parametrize("given", [
    {}, {"as_content": ""}, {"as_content": "가" * 5001}, {"shipping_scheduled_date": "2026-04-20"},
    {"shipping_scheduled_date": "곧"}, {"received_date": "2026-04-01", "source_screen": "erp_as_dashboard"},
    {"recurrence": True}, {"as_worker_names": ["이영희"]}, {"as_worker_names": [" 김철수 "]}, {"keep_workers": True},
    {"keep_workers": True, "as_worker_names": ["이영희"]}, {"expected_version": 1}, {"expected_version": 9},
    {"sd_hook": order_log("비용 심기")}, {"actor_user_id": 2},
])
@pytest.mark.parametrize("stage", ["COMPLETED", "PRODUCTION", "RECEIVED"])
def test_new_case(both, stage, given):
    add_order(stage, shipment={"construction_workers": ["김철수"], "as_content": "앞 글", "as_billing": {"amount": 100}})
    both(opened(**given))


def test_new_case_forgets_the_last_visit(both):
    add_order(schedule={"as_visit": {"date": "2026-03-01", "time": "10:00", "availability": "평일"}})
    left = both(opened(), VISIT, START, FINISH, opened(sd_hook=order_log("두 번째")))
    first, second = left.document["as_lifecycle"]["cycles"]
    assert first["transitions"][0]["payload"]["visit_cleared"] is True
    assert second["transitions"][0]["payload"]["visit_cleared"] is True
    # 부수 기록은 새 건을 연 뒤, 접수 글을 덮기 전에 남긴다.
    assert left.document["shipment"]["seen"] == [["두 번째", second["cycle_id"], "<p>문이 안 닫힘</p>"]]
    assert second["pre_register"]["as_completed_date"] == "2026-04-08"
    assert left.rows["orders"][0]["as_completed_date"] is None


@pytest.mark.parametrize("ready", [(), (START,)])
def test_open_case_refuses_another(both, ready):
    add_order()
    assert codes(both(opened(), *ready, opened()))[-1] == 409


def test_items_with_their_own_workers(both):
    add_order(shipment={"construction_workers": ["김철수", "이영희"], "item_workers": {"0": ["김철수"], "1": ["이영희"]}},
              items=[{"product_name": "붙박이장", "quantity": 1}, {"product_name": "신발장", "quantity": 1}])
    both(opened(as_worker_names=["홍길동"]))


def test_same_register_request_twice(both):
    add_order()
    twice = opened(idempotency_key="k1", shipping_scheduled_date="2026-04-20")
    left = both(twice, twice, opened(idempotency_key="k1", request_hash="다른 내용"))
    assert codes(left) == [200, 200, 409] and len(left.document["as_lifecycle"]["cycles"]) == 1
