"""도면 작업실 PC 첫 화면 새 판(B4) 줄 값 · 머리 값 · 스위치 — ``foms/web/drawing/workbench_board.py``(2026-12-15).

단계 여섯 · 도면 마감(쉬는 날 낀 경우 · 여러 시공일) · 늦음 · 내 일(도면팀 · 영업 · 관리자) · 스위치 꺼짐 = None ·
고객명은 JSON 에 글 그대로(이스케이프는 화면 몫) · 놓는 날은 생산 탭 출고일(지방 상차 · 협력사 희망일 · 두 날 시공의 남은 날).
"""
from __future__ import annotations

import datetime
import json
from types import SimpleNamespace

import pytest

from db import db_session
from models import Order
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache_runtime  # noqa: F401 — autouse fixture(같은 사용자 id 캐시가 시험끼리 새지 않게)
from tests.support.rendered_contexts import captured as _captured
from tests.support.session_login import login_new_user
from tests.support.drawing_workbench_paths import board_state, build_board_b4, off_days, week_days

_URLS = {"detail": "/erp/drawing-workbench/{id}", "production": "/erp/drawing-workbench?status=PRODUCTION",
         "list": "/erp/drawing-workbench?list=1"}
_TODAY = datetime.date(2026, 12, 15)  # 화


def _row(**kw):
    base = {"id": 1, "customer_name": "고객", "manager_name": "-", "assignee_text": "미지정", "bucket": "WAITING",
            "handover_badge": "", "construction_date": "", "round_text": "", "file_count": 0, "unread_count": 0,
            "order_change_pending": False, "pending_count": 0, "in_queue": True}
    base.update(kw)
    return base


def _order(oid=1, *, manager="", drawing_ids=(), sd=None, build="", **cols):
    data = {"parties": {"manager": {"name": manager}}, "assignments": {"drawing_assignee_user_ids": list(drawing_ids)}}
    if build:
        data["schedule"] = {"construction": {"date": build}}
    data.update(sd or {})
    base = {"partner_org_id": None, "is_regional": False, "shipping_scheduled_date": None, "erp_stage_code": "DRAWING"}
    base.update(cols)
    return SimpleNamespace(id=oid, manager_name=manager, structured_data=data, **base)


def _board(rows, orders, user=None, today=_TODAY):
    out = build_board_b4(rows, orders, user=user, today=today, production_count=3, urls=_URLS)
    return json.loads(out["rows_json"]), json.loads(out["meta_json"])


# ---- 단계 여섯 ----
@pytest.mark.parametrize("row,expected", [
    (_row(bucket="WAITING"), "WAITING"),
    (_row(bucket="IN_PROGRESS"), "IN_PROGRESS"),
    (_row(bucket="RETURNED"), "RETURNED"),
    (_row(bucket="TRANSFERRED"), "TRANSFERRED"),
    (_row(bucket="CONFIRMED", handover_badge="waiting"), "FINAL_WAIT"),
    (_row(bucket="CONFIRMED", handover_badge="ready"), "READY"),
])
def test_board_state_six(row, expected):
    assert board_state(row) == expected


def test_board_state_drops_confirmed_and_search_hits():
    assert board_state(_row(bucket="CONFIRMED")) is None
    assert board_state(_row(bucket="AS_START")) is None
    assert board_state(_row(bucket="RETURNED", as_round_no=2)) == "RETURNED"   # AS 도면 줄은 AS 차수 상태


def test_rows_outside_queue_or_without_state_are_left_out():
    rows, _ = _board([_row(id=1), _row(id=2, in_queue=False), _row(id=3, bucket="CONFIRMED")],
                     [_order(1), _order(2), _order(3)])
    assert [r["id"] for r in rows] == [1]


# ---- 도면 마감 · 늦음 ----
def test_deadline_uses_earliest_of_several_days():
    rows, _ = _board([_row()], [_order(build="2026-12-28, 2026-12-21")])
    assert rows[0]["day"] == "2026-12-21" and rows[0]["dl"] == "2026-12-17" and rows[0]["late"] is False


@pytest.mark.parametrize("today,late", [(datetime.date(2026, 12, 23), False), (datetime.date(2026, 12, 24), True)])
def test_deadline_skips_holiday_and_late_is_after_deadline(today, late):
    # 12/28(월) 시공 → 12/25(금, 성탄절) · 주말을 건너 앞 영업일 둘째 날 = 12/23(수). 마감 당일은 아직 안 늦음.
    rows, _ = _board([_row()], [_order(build="2026-12-28")], today=today)
    assert rows[0]["dl"] == "2026-12-23" and rows[0]["late"] is late


def test_no_construction_day_means_no_deadline():
    rows, _ = _board([_row()], [_order()])
    assert rows[0]["day"] == "" and rows[0]["dl"] == "" and rows[0]["late"] is False
    assert rows[0]["sk"] == "" and rows[0]["bd"] == ""


def test_as_row_uses_as_visit_day():
    sd = {"schedule": {"as_visit": {"date": "2026-12-21"}}}
    rows, _ = _board([_row(bucket="IN_PROGRESS", as_round_no=2, construction_date="AS 방문 12-21")], [_order(sd=sd)])
    assert rows[0]["as"] == 2 and rows[0]["day"] == "2026-12-21" and rows[0]["dl"] == "2026-12-17"
    assert rows[0]["sk"] == "" and rows[0]["bd"] == ""


# ---- 생산 탭과 같은 출고일(사장님 2026-12-16 "생산 탭 날짜에 맞추기") ----
def test_regional_order_sits_on_loading_day_with_its_deadline():
    # 지방 상차 12/17(목) · 시공 12/23(수) → 상차일에 놓고 마감도 상차일 앞 영업일 둘째 날(12/15).
    rows, _ = _board([_row()], [_order(build="2026-12-23", is_regional=True, shipping_scheduled_date="2026-12-17")])
    assert rows[0]["day"] == "2026-12-17" and rows[0]["dl"] == "2026-12-15" and rows[0]["late"] is False
    assert rows[0]["sk"] == "상차" and rows[0]["bd"] == "2026-12-23"


def test_regional_order_past_loading_day_stays_on_past_day():
    # 상차 12/10 이 지났어도 상차일(지난 날 칸)에 놓는다 — 시공 12/17 로 옮기지 않는다.
    rows, _ = _board([_row()], [_order(build="2026-12-17", is_regional=True, shipping_scheduled_date="2026-12-10")])
    assert rows[0]["day"] == "2026-12-10" and rows[0]["dl"] == "2026-12-08" and rows[0]["late"] is True
    assert rows[0]["sk"] == "상차" and rows[0]["bd"] == "2026-12-17"


def test_partner_order_without_build_day_sits_on_wish_day():
    sd = {"partner_intake": {"requested_construction": {"date": "2026-12-18", "time": "오전"}}}
    rows, _ = _board([_row()], [_order(sd=sd, partner_org_id=3)])
    assert rows[0]["day"] == "2026-12-18" and rows[0]["dl"] == "2026-12-16"
    assert rows[0]["sk"] == "희망일" and rows[0]["bd"] == ""


def test_two_build_days_use_next_remaining_day():
    # 시공 12/15(오늘) · 12/17 → 남은 날 12/17(오늘 나가는 날은 이미 시공 중).
    rows, _ = _board([_row()], [_order(build="2026-12-15, 2026-12-17")])
    assert rows[0]["day"] == "2026-12-17" and rows[0]["dl"] == "2026-12-15"
    assert rows[0]["sk"] == "" and rows[0]["bd"] == "2026-12-17"


def test_plain_order_keeps_build_day_and_no_kind():
    # 음성 대조군: 보통 주문 · 지방이어도 상차 예정일 없음 · 상차일이 시공일보다 뒤(잘못 적힘)면 시공일 그대로.
    orders = [_order(1, build="2026-12-28"), _order(2, build="2026-12-28", is_regional=True),
              _order(3, build="2026-12-22", is_regional=True, shipping_scheduled_date="2026-12-24"),
              _order(4, build="2026-12-22", partner_org_id=3,
                     sd={"partner_intake": {"requested_construction": {"date": "2026-12-18"}}})]
    rows, _ = _board([_row(id=i) for i in (1, 2, 3, 4)], orders)
    got = {r["id"]: (r["day"], r["sk"], r["bd"]) for r in rows}
    assert got == {1: ("2026-12-28", "", "2026-12-28"), 2: ("2026-12-28", "", "2026-12-28"),
                   3: ("2026-12-22", "", "2026-12-22"), 4: ("2026-12-22", "", "2026-12-22")}


# ---- 머리 값 ----
def test_meta_weekdays_and_off_days():
    _, meta = _board([], [], user=SimpleNamespace(id=1, name="김한비", role="STAFF", team="DRAWING"))
    assert meta["weekdays"][0] == "2026-12-14" and meta["weekdays"][-1] == "2026-12-25" and len(meta["weekdays"]) == 10
    assert {"2026-12-19", "2026-12-20", "2026-12-25", "2027-01-01"} <= set(meta["off_days"])
    assert "2026-12-24" not in meta["off_days"] and max(meta["off_days"]) <= "2027-01-05"
    assert meta["today"] == "2026-12-15" and meta["production_count"] == 3 and meta["list_url"] == _URLS["list"]
    assert meta["me"] == "김한비" and meta["role"] == "DRAWING" and meta["can_assign"] is True


def test_week_days_on_sunday_start_this_monday():
    assert week_days(datetime.date(2026, 12, 20))[0] == datetime.date(2026, 12, 14)
    assert datetime.date(2026, 12, 20) in off_days(datetime.date(2026, 12, 20))


# ---- 내 일 ----
def test_mine_drawing_team_is_drawing_assignee():
    me = SimpleNamespace(id=7, name="김한비", username="hanbi", role="STAFF", team="DRAWING")
    rows, meta = _board([_row(id=1), _row(id=2)], [_order(1, drawing_ids=[7]), _order(2, manager="김한비")], user=me)
    assert [r["mine"] for r in rows] == [True, False]


def test_mine_sales_is_order_manager(app):  # 영업 판정은 설정 표를 읽는다
    me = SimpleNamespace(id=8, name="강민경", username="minkyung", role="STAFF", team="SALES")
    rows, meta = _board([_row(id=1), _row(id=2)], [_order(1, manager="강민경"), _order(2, drawing_ids=[8])], user=me)
    assert [r["mine"] for r in rows] == [True, False]
    assert meta["role"] == "SALES" and meta["can_assign"] is False


def test_mine_admin_is_drawing_assignee():
    me = SimpleNamespace(id=9, name="사장", username="boss", role="ADMIN", team="SALES")
    rows, meta = _board([_row(id=1), _row(id=2)], [_order(1, drawing_ids=[9]), _order(2, manager="사장")], user=me)
    assert [r["mine"] for r in rows] == [True, False]
    assert meta["role"] == "ADMIN" and meta["can_assign"] is True


# ---- JSON 은 글 그대로 ----
def test_json_carries_customer_name_as_is():
    name = '<b>"김&이\'</b>'
    out = build_board_b4([_row(customer_name=name, manager_name="강민경", assignee_text="김한비, 고윤형")], [_order()],
                         user=None, today=_TODAY, production_count=0, urls=_URLS)
    assert "<b>" in out["rows_json"] and "&lt;" not in out["rows_json"]
    row = json.loads(out["rows_json"])[0]
    assert row["c"] == name and row["sales"] == "강민경" and row["dr"] == "김한비, 고윤형"
    assert row["url"] == "/erp/drawing-workbench/1"
    assert set(row) == {"id", "c", "sales", "dr", "st", "as", "day", "sk", "bd", "dl", "late", "r", "f", "u", "chg",
                        "pend", "mine", "act", "url"}


# ---- 라우트 · 스위치 ----
def _seed(idx, *, stage="DRAWING", status="PENDING", drawing_ids=(), finals=None, day="2026-12-28"):
    files = [{"key": f"orders/x/{idx}/{k}.png", "filename": f"{k}.png"} for k in ("a", "b")]
    history = ([{"action": "TRANSFER", "final_upload": True, "files": [{"key": f["key"]} for f in files[:finals]]}]
               if finals is not None else [])
    order = Order(
        received_date="2026-12-01", customer_name=f"새판{idx}", phone=f"010-7000-{idx:04d}", address="서울",
        product="붙박이장", status=stage, manager_name="강민경", is_erp_order=True, erp_stage_code=stage,
        erp_construction_date=day,
        structured_data={
            "workflow": {"stage": stage}, "parties": {"customer": {"name": f"새판{idx}"}, "manager": {"name": "강민경"}},
            "schedule": {"construction": {"date": day}},
            "drawing_status": status, "drawing_current_files": files if finals is not None else [],
            "drawing_transfer_history": history,
            "assignments": {"drawing_assignee_user_ids": list(drawing_ids)},
            "drawing_assignees": [{"user_id": i, "name": "김한비"} for i in drawing_ids],
        },
    )
    db_session.add(order)
    db_session.commit()
    return order.id


def _seed_six(me_id):
    return {
        _seed(1): "WAITING",
        _seed(2, drawing_ids=[me_id]): "IN_PROGRESS",
        _seed(3, status="RETURNED", drawing_ids=[me_id]): "RETURNED",
        _seed(4, status="TRANSFERRED", drawing_ids=[me_id]): "TRANSFERRED",
        _seed(5, stage="CONFIRM", status="CONFIRMED", drawing_ids=[me_id], finals=1): "FINAL_WAIT",
        _seed(6, stage="CONFIRM", status="CONFIRMED", drawing_ids=[me_id], finals=2): "READY",
    }


def _get(client, app, query=""):
    with _captured(app) as recorded:
        resp = client.get(f"/erp/drawing-workbench{query}")
    assert resp.status_code == 200
    return [ctx for ctx in recorded if "board_b4" in ctx][-1]["board_b4"]


def _switch_on(monkeypatch, uid):
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_ENABLED", "true")
    monkeypatch.setenv("FOMS_DRAWING_BOARD_B4_COHORT", str(uid))


def test_route_switch_off_gives_none(client, app):
    login_new_user(client, "b4_off", role="STAFF", team="DRAWING")
    _seed(1)
    assert _get(client, app) is None


def test_route_switch_for_other_person_gives_none(client, app, monkeypatch):
    uid = login_new_user(client, "b4_other", role="STAFF", team="DRAWING")
    _switch_on(monkeypatch, uid + 1000)
    _seed(1)
    assert _get(client, app) is None


def test_route_switch_on_builds_six_states(client, app, monkeypatch):
    uid = login_new_user(client, "b4_on", role="STAFF", team="DRAWING")
    _switch_on(monkeypatch, uid)
    expected = _seed_six(uid)
    board = _get(client, app)
    rows = {r["id"]: r for r in json.loads(board["rows_json"])}
    assert {oid: rows[oid]["st"] for oid in expected} == expected
    assert rows[min(expected)]["mine"] is False and all(rows[oid]["mine"] for oid in list(expected)[1:])
    assert rows[min(expected)]["dl"] == "2026-12-23"
    meta = json.loads(board["meta_json"])
    assert meta["role"] == "DRAWING" and meta["list_url"].endswith("list=1") and "status=PRODUCTION" in meta["production_url"]


@pytest.mark.parametrize("query", ["?status=RETURNED", "?q=%EC%83%88%ED%8C%90", "?page=2"])
def test_route_list_requests_keep_old_list(client, app, monkeypatch, query):
    uid = login_new_user(client, "b4_list_" + "".join(ch for ch in query if ch.isalnum())[:8], role="STAFF", team="DRAWING")
    _switch_on(monkeypatch, uid)
    _seed(1)
    assert _get(client, app, query) is None


def test_route_list_flag_alone_shows_board(client, app, monkeypatch):
    """12-20 사장님 "legacy 리스트는 없애" — ?list=1 만으로는 옛 목록을 열지 않고 새 판을 그린다."""
    uid = login_new_user(client, "b4_listflag", role="STAFF", team="DRAWING")
    _switch_on(monkeypatch, uid)
    _seed(1)
    assert _get(client, app, "?list=1") is not None


@pytest.mark.parametrize("who", ["drawing", "admin"])
def test_route_tablet_landscape_gets_board_for_pc_same_viewers(client, app, monkeypatch, who):
    """12-20 사장님 "테블릿도 이 화면을 띄우라고" — 도면팀 · 관리자(태블릿 PC 화면 스위치 켬)는 태블릿 가로에서도 새 판."""
    uid = login_new_user(client, "b4_tabpc_" + who, role="ADMIN" if who == "admin" else "STAFF",
                         team=None if who == "admin" else "DRAWING")
    _switch_on(monkeypatch, uid)
    monkeypatch.setenv("FOMS_DRAWING_TABLET_PC", "on")
    _seed(1)
    client.set_cookie("foms_ptr", "coarse")
    client.set_cookie("foms_vw", "wide")
    assert _get(client, app) is not None
    client.set_cookie("foms_vw", "narrow")  # 폰 폭은 그대로 뺀다
    assert _get(client, app) is None


def test_route_tablet_landscape_gets_no_board(client, app, monkeypatch):
    uid = login_new_user(client, "b4_tab", role="STAFF", team="DRAWING")
    _switch_on(monkeypatch, uid)
    _seed(1)
    client.set_cookie("foms_ptr", "coarse")
    client.set_cookie("foms_vw", "wide")
    assert _get(client, app) is None
