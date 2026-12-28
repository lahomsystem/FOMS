"""폰 시공 탭 첫 화면 읽기 모델(설계서 2026-12-09 시공팀 모바일 '시공' 화면 §1 · §3 S1 · S4 · §6).

주간 띠 수(끝남 · 남음) · 오늘 고리 · 시간순 카드 · 다음 일정 · 생산중 표시 · 나눠 시공 '그날 몫 끝남' ·
많은 날 작은 줄 · 상한 · 쿼리 수를 본다.
"""
from __future__ import annotations

import datetime
from types import SimpleNamespace

import pytest
from sqlalchemy import event

from db import db_session, engine
from tests.support import construction_home_paths as home_code
from tests.support.construction_home_paths import patch_target
from models import Order, OrderScheduleDate
from tests.domains.test_auth_finance import _make_user

TODAY = datetime.date(2026, 12, 9)  # 수요일 — 그 주는 12/7(월) ~ 12/13(일)
UID_A, UID_B = "11111111-aaaa-4aaa-8aaa-111111111111", "22222222-bbbb-4bbb-8bbb-222222222222"


def _d(n: int) -> str:
    return (TODAY + datetime.timedelta(days=n)).isoformat()


def _order(customer: str, *, days: list[str], stage: str = "CONSTRUCTION", time: str = "", history: list | None = None,
           extra: dict | None = None, items: list | None = None) -> int:
    sd = {
        "parties": {"customer": {"name": customer, "phone": "010-1234-5678"}, "manager": {"name": "가짜영업"}},
        "workflow": {"stage": stage, "history": history or []},
        "items": items or [{"product_name": "여닫이 붙박이장", "spec_width": "3000", "quantity": 1}],
        "site": {"address_full": "경기도 성남시 분당구 정자동 느티마을 301동"},
        "schedule": {"construction": {"date": ",".join(days), "time": time}},
        "shipment": {"construction_workers": ["최우진", "김태호", "최우진"]},
        **(extra or {}),
    }
    order = Order(received_date=_d(-20), customer_name=customer, phone="010-0000-0000", address="경기도 성남시",
                  product="장", status=stage, manager_name="가짜영업", is_erp_order=True,
                  structured_data=sd, erp_stage_code=stage)
    db_session.add(order)
    db_session.flush()
    for day in days:
        db_session.add(OrderScheduleDate(order_id=order.id, kind="construction", date=day, source="beta_schedule"))
    db_session.commit()
    return order.id


def _admin():
    u = _make_user("ADMIN", "CS")
    return SimpleNamespace(id=u.id, username=u.username, name=u.name, role="ADMIN", team="CS")


def _home(user=None, **kw):
    return home_code.build_phone_home(db_session, user=user or _admin(), mine_only=False, today=TODAY, **kw)


def _count_queries(fn):
    seen: list[str] = []

    def _on(conn, cursor, statement, *a):
        seen.append(statement)

    event.listen(engine, "before_cursor_execute", _on)
    try:
        result = fn()
    finally:
        event.remove(engine, "before_cursor_execute", _on)
    return result, seen


@pytest.fixture()
def db(app):
    yield db_session


def test_week_strip_counts_done_and_remaining_inside_monday_to_sunday(db) -> None:
    _order("월요일끝", days=[_d(-2)], stage="COMPLETED")
    _order("월요일남음", days=[_d(-2)])
    _order("금요일", days=[_d(2)])
    _order("다음주", days=[_d(5)])  # 12/14 월 — 이번 주 띠 밖
    result = _home()
    days = result["week"]["days"]
    assert [d["date"] for d in days] == [_d(i) for i in range(-2, 5)]
    assert [d["weekday_label"] for d in days] == list("월화수목금토일")
    mon, fri = days[0], days[4]
    assert (mon["total"], mon["done"], mon["remaining"]) == (2, 1, 1)
    assert (fri["total"], fri["done"], fri["remaining"]) == (1, 0, 1)
    assert sum(d["total"] for d in days) == 3
    assert days[2]["is_today"] and days[2]["is_selected"]
    assert result["week"]["range_text"] == "12월 7일 ~ 13일" and result["week"]["label"] == "이번 주"
    # 주를 넘기면 같은 요일(고른 날 ± 7일) — 시안 weekcal 가
    assert result["week"]["prev"] == "2026-12-02" and result["week"]["next"] == "2026-12-16"
    pages = result["week"]["pages"]  # 띠를 밀 때 따라 들어오는 지난 주 · 이번 주 · 다음 주
    assert [p[0]["date"] for p in pages] == ["2026-11-30", "2026-12-07", "2026-12-14"] and pages[1] == days
    assert pages[2][0]["total"] == 1 and not any(d["is_selected"] for d in pages[0] + pages[2])


def test_today_ring_counts_done_over_total(db) -> None:
    _order("시공중", days=[_d(0)], history=[{"note": "시공 시작", "stage": "CONSTRUCTION"}], time="09:00")
    _order("대기", days=[_d(0)], time="14:00")
    _order("끝", days=[_d(0)], stage="COMPLETED", time="08:00")
    result = _home()
    ring = result["ring"]
    assert (ring["done"], ring["total"], ring["doing"], ring["wait"], ring["production"]) == (1, 3, 1, 1, 0)
    assert ring["percent"] == 33 and [s["phase"] for s in ring["segments"]] == ["done", "doing", "wait"]
    assert result["selected_label"] == "12월 9일(수)" and result["is_today"] is True
    # 다른 날을 고르면 고리 없이 날짜 한 줄
    other = _home(selected=_d(2))
    assert other["ring"] is None and other["is_today"] is False and other["count"] == 0


def test_cards_are_in_time_order_with_card_fields(db) -> None:
    undecided = _order("미정", days=[_d(0)])
    afternoon = _order("오후", days=[_d(0)], time="오후")
    late = _order("두시", days=[_d(0)], time="14:00")
    morning = _order("오전", days=[_d(0)], time="오전")
    early = _order("아홉시반", days=[_d(0)], time="09:30", extra={"construction": {"evidence": {
        "before": [1], "after": [11, 12], "signature_att_id": 99}}})
    result = _home()
    assert [c["id"] for c in result["cards"]] == [early, late, morning, afternoon, undecided]
    first = result["cards"][0]
    assert first["time_text"] == "09:30" and first["phone"] == "010-1234-5678"
    assert first["workers"] == ["최우진", "김태호"] and first["worker_count"] == 2
    assert (first["photos_after"], first["photos_before"], first["signed"]) == (2, 1, True)
    assert first["evidence_ready"] is True and first["photos_after_left"] == 0
    assert first["map_query"] == "경기도 성남시 분당구 정자동 느티마을 301동"
    assert (first["phase"], first["phase_label"], first["start_blocked"]) == ("wait", "시공대기", False)
    last = result["cards"][-1]
    assert last["time_text"] == "시간 미정" and last["evidence_missing"] == ["after", "signature"]
    assert "structured_data" not in last and "_day_items_done" not in last


def test_next_day_is_nearest_after_selected_within_week_then_beyond(db) -> None:
    _order("오늘", days=[_d(0)])
    _order("토요일", days=[_d(3)])
    _order("먼날", days=[_d(10)])
    _order("먼날2", days=[_d(10)])
    user = _admin()  # 사용자 만들기는 세지 않는다
    result, seen = _count_queries(lambda: _home(user))
    assert result["next"] == {"date": _d(3), "label": "12월 12일(토)", "count": 1}
    assert len(seen) == 3, seen  # 주간 수 + 고른 날 줄 + 검수 사진(다음 날은 띠 안에서 찾음)
    # 고른 날 뒤 그 주에 집이 없으면 주 밖에서 한 번 더 찾는다
    beyond, seen = _count_queries(lambda: _home(user, selected=_d(3)))
    assert beyond["next"] == {"date": _d(10), "label": "12월 19일(토)", "count": 2}
    assert len(seen) == 4, seen
    empty, seen = _count_queries(lambda: _home(user, selected=_d(11)))
    assert empty["next"] is None and empty["cards"] == [] and len(seen) == 2  # 줄 읽기 없음 + 다음 날 찾기


def test_production_house_with_construction_day_shows_production_phase(db) -> None:
    prod = _order("생산중", days=[_d(0)], stage="PRODUCTION")
    result = _home()
    card = next(c for c in result["cards"] if c["id"] == prod)
    assert (card["phase"], card["phase_label"], card["start_blocked"]) == ("production", "생산중", True)
    assert result["ring"]["production"] == 1 and result["ring"]["done"] == 0
    assert result["week"]["days"][2]["remaining"] == 1


def test_split_house_counts_day_share_done_today(db, monkeypatch) -> None:
    """나눠 시공: 오늘 몫(부엌가구)이 '시공 끝'이고 화장대는 금요일 — 오늘은 끝남, 금요일은 남음."""
    # 완료 창 날짜는 실제 오늘에서 14일까지만 받는다 — 오늘을 고정하지 않으면 12-23 부터 깨진다.
    monkeypatch.setattr("foms.services.orders.item_construction_view.get_today_kst", lambda: TODAY)
    items = [{"uid": UID_A, "product_name": "부엌가구", "construction_date": _d(0)},
             {"uid": UID_B, "product_name": "화장대", "construction_date": _d(2)}]
    done = {UID_A: {"date": _d(0), "at": _d(0) + "T17:40:00+09:00", "by_user_id": 1, "by_name": "가짜기사",
                    "source": "visit", "attempt_id": None}}
    split = _order("나눠", days=[_d(0), _d(2)], items=items, extra={"item_construction_done": done},
                   history=[{"note": "시공 시작", "stage": "CONSTRUCTION"},
                            {"note": "부분 시공 끝 (부엌가구) — 남은 시공 12/11", "stage": "CONSTRUCTION"}])
    plain = _order("보통", days=[_d(0)])
    result = _home()
    cards = {c["id"]: c for c in result["cards"]}
    assert cards[split]["day_done"] is True and cards[split]["phase"] == "done"
    assert cards[split]["item_done_visit_date"] == _d(0)  # annotate_split_rows 가 단 값
    assert cards[plain]["phase"] == "wait" and cards[plain]["day_done"] is False
    ring = result["ring"]
    assert (ring["done"], ring["total"], ring["split_done"]) == (1, 2, 1)
    days = result["week"]["days"]
    assert (days[2]["done"], days[2]["remaining"]) == (1, 1)  # 고른 날 띠 칸 = 카드와 같은 수
    friday = _home(selected=_d(2))
    card = friday["cards"][0]
    assert card["id"] == split and card["day_done"] is False and card["phase"] == "wait"
    assert friday["ring"] is None


def test_busy_day_compact_and_row_cap(db, monkeypatch) -> None:
    for i in range(8):
        _order(f"집{i}", days=[_d(0)], time=f"{9 + i}:00")
    result = _home()
    assert result["count"] == 8 and result["compact"] is True and result["more"] is False
    monkeypatch.setattr(*patch_target("DAY_ROWS_LIMIT"), 5)
    capped = _home()
    assert len(capped["cards"]) == 5 and capped["more"] is True and capped["hidden"] == 3
    assert capped["ring"]["total"] == 8  # 줄을 다 못 읽었으면 고리는 SQL 수로


def test_bad_date_falls_back_to_today(db) -> None:
    result = _home(selected="2026-13-40")
    assert result["selected"] == TODAY.isoformat() and result["today"] == TODAY.isoformat()
