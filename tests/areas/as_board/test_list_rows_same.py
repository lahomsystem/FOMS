"""AS 목록 한 줄을 만드는 일을 나눈 새 함수가 옛 함수와 같은 값을 붙이는지 본다."""

from __future__ import annotations

import datetime
from itertools import count, product
from types import SimpleNamespace

import pytest
from flask import g

from db import db_session, engine
from foms.areas.as_board.service import dates, link_drift, rows as new, sales_delivery_view
from foms.services import as_dashboard_display as old
from foms.services.common import ept_b7_profile
from foms.services.erp_display import _ensure_dict
from models import Order
from tests.areas.as_board.list_samples import TODAY, seed_orders, sql_of

THUMB_SWITCH = "FOMS_V3_AS_THUMB_ENABLED"
PHASES = ["rd_normalize", "rd_attach_q", "rd_thumbs", "rd_loop", "rd_sanitize", "rd_timeline", "rd_drift", "rd_sales_delivery"]
DAYS = [None, "", " ", "다음 주", "2026-12-14", "2026-12-15", "2026-12-16", "2025-12-15", "2027-01-03", "2026-02-30", 7]


@pytest.fixture
def ids(app, monkeypatch):
    """시험 주문을 넣고 오늘을 고정한다."""
    monkeypatch.setattr(old, "get_today_kst", lambda: TODAY)
    monkeypatch.setattr(new, "get_today_kst", lambda: TODAY)
    made = seed_orders(db_session)
    db_session.commit()
    return made


def _load(numbers):
    """저장된 주문을 새로 읽는다. 앞에 부른 함수가 붙인 값이 남지 않게 한다."""
    db_session.rollback()
    db_session.expunge_all()
    found = db_session.query(Order).filter(Order.id.in_(numbers)).order_by(Order.id).all()
    for order in found:
        order.as_visit_date = None
    return found


def _values(found):
    return {order.id: {k: v for k, v in vars(order).items() if k != "_sa_instance_state"} for order in found}


def _run(app, module, numbers, **options):
    """줄을 채우고 (띠 값, 줄마다 값, 나간 SQL, 잰 구간 이름)을 돌려준다."""
    found = _load(numbers)
    with app.test_request_context():
        answer, sent = sql_of(
            engine, lambda: module.apply_as_dashboard_row_display_fields(found, db_session, **options))
        steps = [name for name, _elapsed in getattr(g, ept_b7_profile._PHASE_KEY, [])]
    return answer, _values(found), sent, steps


@pytest.mark.parametrize("switch", ["true", "false", None])
@pytest.mark.parametrize("phone", [True, False])
def test_every_row_value(app, ids, monkeypatch, switch, phone):
    """줄마다 붙은 값 · 띠 값 · SQL 의 글과 차례 · 잰 구간의 차례가 모두 같다."""
    if switch is None:
        monkeypatch.delenv(THUMB_SWITCH, raising=False)
    else:
        monkeypatch.setenv(THUMB_SWITCH, switch)
    before = _run(app, old, ids.values(), mobile_v2_active=phone)
    after = _run(app, new, ids.values(), mobile_v2_active=phone)
    assert after[0] == before[0]
    assert list(after[0]) == list(before[0])
    for name, number in ids.items():
        assert after[1][number] == before[1][number], name
    assert after[2] == before[2]
    assert after[3] == before[3] == PHASES


def test_samples_reach_both_sides(app, ids, monkeypatch):
    """시험 주문이 갈래마다 서로 다른 값을 만든다. 다 같은 값이면 위 견주기가 틀림을 못 잡는다."""
    monkeypatch.setenv(THUMB_SWITCH, "true")
    banner, values, _sent, _steps = _run(app, new, ids.values(), mobile_v2_active=True)
    row = {name: values[number] for name, number in ids.items()}
    for key in ("as_pending", "has_as_blueprint", "is_sales_delivery", "has_as_photos", "as_drawing_can_request"):
        assert {value[key] for value in values.values()} == {True, False}, key
    assert banner["count"] == 1
    assert banner["sales_delivery_summary"].keys() == {"unassigned", "assigned", "delivered", "parcel", "drift"}
    assert banner["sales_delivery_summary"]["drift"] == 6
    assert row["미결 뒤 옛 방문일"]["as_visit_date"] is None
    assert row["미결 뒤 옛 방문일"]["as_date_view"]["visit_text"] == ""
    assert row["방문일 지남"]["as_date_view"]["visit_overdue_days"] == 5
    assert (row["방문일 지남"]["as_visit_time"], row["방문일 지남"]["as_visit_dday"]) == ("10:00", -5)
    assert row["방문일 지남"]["as_availability_label"]
    assert row["기사님이 끝낸 건"]["as_done_by"] == "김철수"
    assert row["기사님이 끝낸 건"]["stage_badge_modifier"] == "--completed"
    assert row["시공자 글자"]["construction_workers_text"] == "홍길동, 김철수, 이영희"
    assert row["시공자 글자"]["as_main_names"] == ["이영희"]
    assert row["재접수"]["as_cycle_no"] == 2
    assert row["비용 유상 확정"]["thumbnail_url"]
    assert len(row["기사님이 끝낸 건"]["as_after_photos"]) == 2


@pytest.mark.parametrize("schedule", [["2026-12-20"], "글자", {"as_visit": {"time": None}}, {"as_visit": {"time": 10}}, {"as_visit": {}}])
def test_odd_schedule_nodes(app, ids, monkeypatch, schedule):
    """일정 칸이 사전이 아니어도 멈추지 않고 옛것과 같은 값을 붙인다."""
    def put_schedule(found):
        for order in found:
            order.structured_data = {**order.structured_data, "schedule": schedule}
            order.as_visit_date = ""

    for module in (old, new):
        monkeypatch.setattr(module, "apply_erp_display_fields_to_orders", put_schedule)
    number = [ids["비용 유상 확정"]]
    results = []
    for module in (old, new):
        found = _load(number)
        with db_session.no_autoflush:
            answer = module.apply_as_dashboard_row_display_fields(found, db_session, mobile_v2_active=False)
        results.append((answer, _values(found)))
    assert results[1] == results[0]


@pytest.mark.parametrize("workers", [
    None, "", 7, [7, " 7 "], "홍길동\n김철수, 홍길동",
    [{"value": "이영희"}, {"text": "김철수", "value": "x"}, {"name": "", "text": "홍길동"}, {"name": 7}, {}, None],
])
def test_worker_names(workers):
    """시공자 칸이 옛 글자 꼴이든 목록 꼴이든 같은 이름을 같은 차례로 모은다."""
    assert new._normalize_construction_worker_names(workers) == old._normalize_construction_worker_names(workers)


def test_cleaned_text_is_handed_over(app, ids, monkeypatch):
    """다듬은 AS 내용 둘을 기록 요약에 넘긴다. 안 넘기면 같은 글을 두 번 다듬는다."""
    handed = []
    for module in (old, new):
        seen = []
        real = module.build_as_timeline_view
        monkeypatch.setattr(module, "build_as_timeline_view",
                            lambda sd, seen=seen, real=real, **more: (seen.append(more), real(sd, **more))[1])
        _run(app, module, [ids["AS 내용 둘만"]], mobile_v2_active=False)
        handed.append(seen)
    assert handed[1] == handed[0]
    first, second = handed[1][0]["sanitized"]
    assert "처짐" in first and "비고" in second and "script" not in second


def test_measured_times(app, ids, monkeypatch):
    """줄을 채우고 글을 다듬는 데 걸린 시간을 밀리초로 남긴다. 부를 때마다 1초씩 가는 시계로 잰다."""
    measured = []
    for module in (old, new):
        ticks = count(100)
        monkeypatch.setattr(module, "time", SimpleNamespace(perf_counter=lambda ticks=ticks: float(next(ticks))))
        found = _load(ids.values())
        with app.test_request_context():
            module.apply_as_dashboard_row_display_fields(found, db_session, mobile_v2_active=False)
            steps = dict(getattr(g, ept_b7_profile._PHASE_KEY))
        measured.append({name: steps[name] for name in ("rd_loop", "rd_sanitize", "rd_timeline")})
    assert measured[1] == measured[0]
    assert measured[1]["rd_sanitize"] == measured[1]["rd_timeline"] == len(ids) * 1000


def test_empty_page(app, ids):
    """보일 줄이 없으면 DB 에 묻지 않고 같은 빈 답을 준다."""
    after = _run(app, new, [], mobile_v2_active=True)
    assert after[:2] == _run(app, old, [], mobile_v2_active=True)[:2]
    assert after[2] == []
    assert after[3] == PHASES


def test_more_rows_do_not_ask_more(app, ids, monkeypatch):
    """줄이 세 배로 늘어도 조회 횟수는 그대로다."""
    monkeypatch.setenv(THUMB_SWITCH, "true")
    few = _run(app, new, ids.values(), mobile_v2_active=True)[2]
    more_ids = seed_orders(db_session, copies=2)
    db_session.commit()
    many = _run(app, new, [*ids.values(), *more_ids.values()], mobile_v2_active=True)[2]

    # 글자로 저장된 문서는 읽을 때 사전으로 고쳐 다시 쓰므로 그 쓰기는 빼고 센다.
    def reads(sent):
        return [sql.split("IN (")[0] for sql, _values_sent in sent if sql.lstrip().startswith("SELECT")]

    assert reads(many) == reads(few)


@pytest.fixture
def freelancer(monkeypatch):
    """짝수 번호 기준 주문만 읽을 수 있는 프리랜서."""
    for module in (old, link_drift):
        monkeypatch.setattr(module, "is_list_freelancer", lambda viewer: viewer == "프리랜서")
        monkeypatch.setattr(module, "user_can_read_order", lambda _viewer, order: order.id % 2 == 0)
    return "프리랜서"


@pytest.mark.parametrize("who", ["프리랜서", "직원", None])
def test_sales_delivery_fields(ids, freelancer, who):
    """영업 전달 네 칸과 요약. 프리랜서에게는 못 읽는 기준 주문의 번호와 고객명을 가린다."""
    results = []
    for module in (old, sales_delivery_view):
        found = _load(ids.values())
        for order in found:
            order.structured_data = _ensure_dict(order.structured_data)
        answer, sent = sql_of(
            engine, lambda m=module, f=found: m.apply_sales_delivery_display_fields(f, db_session, viewer=who))
        results.append((list(answer.items()), _values(found), sent))
    assert results[1] == results[0]
    chips = [value["sales_delivery_link"] for value in results[1][1].values() if value["sales_delivery_state"] == "assigned"]
    assert (None in chips) is (who == "프리랜서")
    assert any(chips)


def test_rows_for_freelancer(app, ids, freelancer):
    """보는 사람이 줄 만드는 함수에서 일정 연결과 영업 전달 양쪽에 그대로 전해진다."""
    options = {"mobile_v2_active": False, "viewer": freelancer}
    after = _run(app, new, ids.values(), **options)
    assert after == _run(app, old, ids.values(), **options)
    assert after[1] != _run(app, new, ids.values(), mobile_v2_active=False)[1]


def test_mobile_date_view():
    """접수 · 방문 · 완료 날짜의 모든 짝에서 글과 키의 차례가 같다."""
    for received, visit, completed in product(DAYS, DAYS, [*DAYS, datetime.date(2026, 12, 14)]):
        values = {"received": received, "visit": visit, "completed": completed, "today": TODAY}
        assert list(dates.build_as_mobile_date_view(**values).items()) == list(
            old.build_as_mobile_date_view(**values).items()), values
