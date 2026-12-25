"""AS 가 주문에 저장하는 값의 꼴 — 이름과 값이 바뀌면 이미 저장된 기록과 어긋난다."""
from __future__ import annotations

import datetime
import re
import uuid
from typing import Any

import pytest

from db import db_session
from models import Order, User
from tests.support import as_visits_paths as visits
from tests.support.as_visits_paths import patch_target

NOW = datetime.datetime(2026, 3, 2, 1, 30, 15)
AT = "2026-03-02T01:30:15"

POLICIES = {
    "POLICY_AS_BILLING": "STATE_AS_BILLING",
    "POLICY_AS_LOG_APPEND": "STATE_AS_LOG_APPEND",
    "POLICY_AS_VERDICT": "STATE_AS_VERDICT",
    "POLICY_AS_LOG_PATCH": "STATE_AS_LOG_PATCH",
    "POLICY_AS_LOG_DELETE": "STATE_AS_LOG_DELETE",
    "POLICY_AS_REREGISTER": "STATE_AS_REREGISTER",
    "POLICY_AS_SCHEDULE_LINK": "STATE_AS_SCHEDULE_LINK",
    "POLICY_AS_SALES_DELIVERY": "STATE_AS_SALES_DELIVERY",
    "POLICY_AS_REGISTER": "STATE_AS_REGISTER",
    "POLICY_AS_SCHEDULE": "STATE_AS_SCHEDULE",
    "POLICY_AS_UNSCHEDULE": "STATE_AS_UNSCHEDULE",
    "POLICY_AS_START": "STATE_AS_START",
    "POLICY_AS_COMPLETE": "STATE_AS_COMPLETE",
    "POLICY_AS_REOPEN": "STATE_AS_REOPEN",
    "POLICY_AS_CLEAR_COMPLETED_DATE": "STATE_AS_CLEAR_COMPLETED_DATE",
    "POLICY_AS_CANCEL": "STATE_AS_CANCEL",
}


@pytest.fixture()
def fixed_log(monkeypatch: pytest.MonkeyPatch) -> None:
    """기록 줄의 시각과 번호를 고정한다."""
    monkeypatch.setattr(*patch_target("now_utc_naive"), lambda: NOW)
    monkeypatch.setattr(*patch_target("new_as_log_id"), lambda: "al_1_abcd")


def _line(**changes: Any) -> dict[str, Any]:
    """기록 한 줄에 늘 들어가는 값에 ``changes`` 를 얹어 준다."""
    base = {"id": "al_1_abcd", "ts": AT, "by": "홍길동", "by_id": 7, "round": 1, "edited_at": None, "edited_by": None}
    return {**base, **changes}


def _order_with_open_cycle() -> dict[str, Any]:
    """AS 한 건이 열려 있는 주문의 저장 값."""
    cycle = {"cycle_id": "c-1", "transitions": [{"to": "RECEIVED"}]}
    return {"shipment": {}, "as_lifecycle": {"current_cycle_id": "c-1", "cycles": [cycle]}}


# ── 기록 한 줄 ─────────────────────────────────────────────────────────────

def test_log_line(fixed_log: None) -> None:
    """AS 건이 있으면 건 번호를 적고, 없으면 그 칸을 아예 만들지 않는다."""
    line = {"log_type": "memo", "text": "가" * 10001, "by": "홍길동", "by_id": 7}
    assert visits.build_as_log_entry(**line) == _line(type="memo", text="가" * 10000)
    assert visits.build_as_log_entry(**line, round_no=2, cycle_id="c-1") == _line(
        type="memo", text="가" * 10000, round=2, cycle_id="c-1"
    )


def test_log_id_is_time_and_four_letters() -> None:
    """기록 번호는 al_ 뒤에 시각과 네 글자를 붙인 꼴이다."""
    entry = visits.build_as_log_entry(log_type="memo", text="", by="", by_id=None)
    assert re.fullmatch(r"al_\d{13}_[0-9a-f]{4}", entry["id"])


def test_each_kind_of_log_line(fixed_log: None) -> None:
    """종류마다 더 적는 칸과 고정 문구가 같고, 미결 판정 뒤에는 회차가 하나 오른다."""
    sd = _order_with_open_cycle()
    who = {"by": "홍길동", "by_id": 7}
    visits.append_client_log(sd, log_type="call", text="통화함", **who)
    visits.append_production_log(sd, done=True, **who)
    visits.append_production_log(sd, done=False, **who)
    visits.append_verdict_log(sd, verdict="unresolved", text="부품 없음", **who)
    visits.append_completion_log(sd, text="교체함", **who)
    visits.append_verdict_log(sd, verdict="resolved", text="", **who)
    visits.append_system_log(sd, text="방문일 <변경>")
    cycle = {"cycle_id": "c-1"}
    assert sd["shipment"]["as_log"] == [
        _line(type="call", text="통화함", **cycle),
        _line(type="production", text="생산 완료", done=True, **cycle),
        _line(type="production", text="생산 완료 취소", done=False, **cycle),
        _line(type="verdict", text="부품 없음", verdict="unresolved", **cycle),
        _line(type="completion", text="교체함", round=2, **cycle),
        _line(type="verdict", text="", round=2, verdict="resolved", **cycle),
        _line(type="system", text="방문일 &lt;변경&gt;", by="시스템", by_id=None, round=2, **cycle),
    ]


# ── AS 한 건 ───────────────────────────────────────────────────────────────

def _finished_order() -> tuple[Order, int]:
    """시공이 끝난 주문 하나와 접수하는 사람을 저장하고, 주문과 사람 번호를 준다."""
    user = User(username="as-saved-shape", password="x", role="ADMIN", team="CS", name="홍길동", is_active=True)
    order = Order(
        received_date="2026-02-01", customer_name="김철수", phone="010-0000-0000", address="서울", product="붙박이장",
        status="COMPLETED", is_erp_order=True, erp_stage_code="COMPLETED",
        structured_data={
            "workflow": {"stage": "COMPLETED"},
            "shipment": {"construction_workers": ["이영희"], "as_billing": {"type": "free"}},
        },
    )
    db_session.add_all([user, order])
    db_session.commit()
    return order, user.id


def _step(seq: int, command: str, before: str, after: str, user_id: int, payload: dict[str, Any]) -> dict[str, Any]:
    """AS 건에 쌓이는 단계 기록 한 줄."""
    return {"seq": seq, "command": command, "from": before, "to": after, "payload": payload, "actor_id": user_id, "at": AT}


def test_whole_cycle(client: Any) -> None:
    """접수 · 방문일 · 시작 · 완료를 거친 AS 한 건이 저장하는 값 전부."""
    order, user_id = _finished_order()
    order_id = order.id
    common = {"order_id": order_id, "actor_user_id": user_id, "now": NOW, "scope_hash": "s"}
    visits.register_as_cycle(
        db_session, as_content="문 처짐", received_date="2026-03-02", as_worker_names=["김철수"],
        shipping_scheduled_date="2026-03-05", recurrence=True, request_hash="1", **common,
    )
    visits.schedule_as_cycle(db_session, visit_date="2026-03-06", visit_time="14:30", request_hash="2", **common)
    visits.start_as_cycle(db_session, reason="방문", description="경첩 교체", request_hash="3", **common)
    visits.complete_as_cycle(db_session, note="교체함", completed_date="2026-03-06", request_hash="4", **common)
    db_session.commit()
    db_session.expire_all()
    sd = db_session.get(Order, order_id).structured_data
    cycle_id = sd["as_lifecycle"]["current_cycle_id"]
    assert uuid.UUID(cycle_id).version == 4 and str(uuid.UUID(cycle_id)) == cycle_id
    assert sd["as_lifecycle"] == {"current_cycle_id": cycle_id, "cycles": [_saved_cycle(cycle_id, user_id)]}
    assert sd["workflow"] == {"stage": "COMPLETED"}
    assert sd["schedule"] == {"as_visit": {"date": "2026-03-06", "time": "14:30", "type": "AS"}}
    assert sd["shipment"] == {
        "construction_workers": ["김철수"], "as_billing": {"type": "free"}, "as_content": "문 처짐",
        "main_installers": ["이영희"], "main_installers_until": "2026-03-02",
        "as_pending": False, "as_blueprint": False, "sales_delivery": False,
    }


def _saved_cycle(cycle_id: str, user_id: int) -> dict[str, Any]:
    """``test_whole_cycle`` 이 끝난 뒤 저장되어 있어야 하는 AS 한 건."""
    return {
        "cycle_id": cycle_id, "opened_at": AT, "opened_by": user_id, "opened_by_name": "홍길동",
        "initial_content": "문 처짐", "initial_shipping_date": "2026-03-05", "received_date": "2026-03-02",
        "recurrence": True,
        "classification": {"as_pending": False, "as_blueprint": False, "sales_delivery": False},
        "transitions": [
            _step(1, "AS_REGISTER", "NONE", "RECEIVED", user_id, {"as_content_len": 4, "recurrence": True}),
            _step(2, "AS_SCHEDULE", "RECEIVED", "RECEIVED", user_id,
                  {"visit_date": "2026-03-06", "visit_time": "14:30"}),
            _step(3, "AS_START", "RECEIVED", "IN_PROGRESS", user_id, {"reason": "방문", "description": "경첩 교체"}),
            _step(4, "AS_COMPLETE", "IN_PROGRESS", "COMPLETED", user_id,
                  {"note": "교체함", "completed_date": "2026-03-06"}),
        ],
        "pre_register": {
            "as_billing": {"type": "free"}, "sales_delivery": {}, "status": "COMPLETED", "as_axis_status": None,
            "as_received_date": None, "as_completed_date": None,
            "construction_workers": {"before": ["이영희"], "after": ["김철수"]},
            "wrote_main_installers": True, "shipping_scheduled_date": {"before": None, "after": "2026-03-05"},
        },
        "assignees": [{"names": ["김철수"], "at": AT, "by_id": user_id, "by": "홍길동", "via": "register"}],
        "completed_date": "2026-03-06",
        "billing_snapshot": {"type": "free"},
    }


# ── 나간 사람 ──────────────────────────────────────────────────────────────

def test_assignees() -> None:
    """나간 사람이 바뀔 때만 한 줄이 늘고, 건을 닫을 때 지금 시공자를 한 번 더 굳힌다."""
    sd = _order_with_open_cycle()
    cycle = sd["as_lifecycle"]["cycles"][0]
    assert visits.append_assignee(cycle, [" 홍길동 "], at=AT, by_id=7, by="이영희", via="register") is True
    assert visits.append_assignee(cycle, ["홍길동"], at=AT, by_id=7, by="이영희", via="register") is False
    sd["shipment"]["construction_workers"] = ["김철수"]
    visits.seal_assignees(sd, cycle, at=AT, by_id=8, by="이영희")
    assert cycle["assignees"] == [
        {"names": ["홍길동"], "at": AT, "by_id": 7, "by": "이영희", "via": "register"},
        {"names": ["김철수"], "at": AT, "by_id": 8, "by": "이영희", "via": "seal"},
    ]


# ── 일정 연결 ──────────────────────────────────────────────────────────────

def test_schedule_link() -> None:
    """연결 · 바뀐 날짜 확인 · 다시 맞추기가 저장하는 값."""
    assert (visits.SOURCE_NEARBY, visits.SOURCE_SHIPMENT) == ("as_nearby_modal", "shipment_asrec")
    sd: dict[str, Any] = {"schedule": {"as_visit": {"date": "2026-03-06"}}}
    visits.write_link(
        sd, ref_order_id=41, ref_date="2026.3.6", source=visits.SOURCE_NEARBY, user_id=7, user_name="홍길동", now=NOW
    )
    link = {
        "ref_order_id": 41, "ref_kind": "construction", "ref_date": "2026-03-06", "linked_at": AT,
        "linked_by_user_id": 7, "linked_by": "홍길동", "source": "as_nearby_modal", "ack_ref_date": None,
    }
    assert sd == {"schedule": {"as_visit": {"date": "2026-03-06", "schedule_link": link}}}
    assert visits.ack_link(sd, "2026-03-09") is True
    assert sd["schedule"]["as_visit"]["schedule_link"] == {**link, "ack_ref_date": "2026-03-09"}
    assert visits.relink(sd, "2026-03-09") is True
    assert sd["schedule"]["as_visit"]["schedule_link"] == {**link, "ref_date": "2026-03-09"}


# ── 정책 이름 · 요청 지문 ──────────────────────────────────────────────────

@pytest.mark.parametrize("name", POLICIES)
def test_policy_names(name: str) -> None:
    """저장 기록에 남는 정책 이름 16개."""
    assert getattr(visits, name) == POLICIES[name]


def test_request_fingerprints() -> None:
    """같은 요청인지 가리는 지문 — 칸의 차례는 상관없고, 한글은 글자 그대로 센다."""
    assert visits._scope_hash("AS_REGISTER", 41) == (
        "cdc486649c8cfd88710e11d5ba3ba34162469315432a66966dc3e4402949e776"
    )
    body = {"visit_date": datetime.date(2026, 3, 6), "as_content": "문 처짐"}
    assert visits._request_hash(body) == (
        "21e66f8e337514e0c0365b0dd0e33789e188edd14ecb1f97fb985a330cd5143c"
    )
