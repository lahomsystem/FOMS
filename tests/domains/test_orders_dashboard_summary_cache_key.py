"""주문 대시보드 숫자판(summary_counts) 캐시 키 축 계약.

숫자판(KPI·단계별 건수)은 ``build_orders_dashboard_queries`` 가 만든 ``_q_stats`` 에서 센다.
그 쿼리는 검색어·내 담당·오늘·날짜(+현장 구분)·위험·상태·팀 필터를 **복제 전에** 건다.
키가 그중 하나라도 빠뜨리면, 필터를 바꿔도 TTL(300초) 동안 먼저 계산된 숫자가 나온다 —
2026-10-05 스테이징 실화면에서 status=ON_HOLD 목록은 0건인데 단계 합계는 필터 없는 값(532)이었다
(키 v4 에 date·field·risk·status 가 없었다).

여기서는 두 가지를 고정한다.
1. 결과를 바꾸는 필터는 키를 바꾼다. 복제 **뒤에** 거는 단계(stage) 필터는 키를 바꾸지 않는다
   (숫자판은 단계 칩 전체를 보여 주므로 단계마다 따로 셀 이유가 없다 — 공유 유지).
2. 거르는 값을 하나씩 골라, 숫자판이 세는 쿼리를 바꾸는 값은 모두 키도 바꾸는지 본다.
   새 값을 더하고 키를 잊으면 빨개진다(키에서 한 칸을 지워 잡히는지도 본다).
"""

from __future__ import annotations

import dataclasses
import re
from functools import partial
from types import SimpleNamespace

from flask import request

from db import db_session
from foms.services.common import dashboard_cache as dc
from models import Order
from tests.support import board_paths
from tests.support.dashboard_cache_reset import reset_dashboard_cache as _reset_cache_runtime  # noqa: F401 — autouse fixture
from tests.support.session_login import login_admin_user

_login_admin = partial(login_admin_user, username="summary_key_admin", name="summary_key_admin", team="SALES", password="x")


def _summary_key(client, monkeypatch, query: str, drop: str = "") -> str:
    """라우트 1회 호출에서 summary_counts 캐시 키를 받는다(서비스 원본을 감싼다 — 중첩 방지).

    `drop` 을 주면 거르는 값 가운데 그 칸이 없는 지문으로 키를 만든다.
    """
    captured: dict[str, str] = {}
    original = dc.build_dashboard_cache_key

    def _spy(page: str, slice_name: str, fingerprint: dict) -> str:
        if drop and slice_name == "summary_counts":
            kept = {name: value for name, value in fingerprint["filters"].items() if name != drop}
            fingerprint = {**fingerprint, "filters": kept}
        key = original(page, slice_name, fingerprint)
        captured[slice_name] = key
        return key

    monkeypatch.setattr(*board_paths.patch_target("build_dashboard_cache_key"), _spy)
    resp = client.get(f"/erp/dashboard{query}")
    assert resp.status_code == 200, f"{query} → {resp.status_code} {resp.location}"
    return captured["summary_counts"]


def test_filters_that_change_the_counted_set_change_the_key(client, monkeypatch) -> None:
    _login_admin(client)
    base = _summary_key(client, monkeypatch, "?view=fragment")
    variants = {
        "status": "?view=fragment&status=ON_HOLD",
        "risk": "?view=fragment&risk=balance_due",
        "date": "?view=fragment&date=2026-10-06",
        "date+field": "?view=fragment&date=2026-10-06&field=measure",
        "today": "?view=fragment&today=1",
    }
    keys = {name: _summary_key(client, monkeypatch, q) for name, q in variants.items()}
    for name, key in keys.items():
        assert key != base, f"{name} 필터가 숫자판 키를 바꾸지 않는다(필터 없는 숫자가 나온다)"
    assert keys["date"] != keys["date+field"], "현장 구분(field)이 키에 없다"
    assert len(set(keys.values())) == len(keys), "서로 다른 필터가 같은 키를 쓴다"


def test_same_filters_share_the_key_and_stage_does_not_split_it(client, monkeypatch) -> None:
    """음성 대조: 같은 필터는 같은 키, 복제 뒤에 거는 단계 필터는 키를 바꾸지 않는다."""
    _login_admin(client)
    first = _summary_key(client, monkeypatch, "?view=fragment&status=RECHECK")
    again = _summary_key(client, monkeypatch, "?view=fragment&status=RECHECK")
    assert first == again
    base = _summary_key(client, monkeypatch, "?view=fragment")
    with_stage = _summary_key(client, monkeypatch, "?view=fragment&stage=MEASURE")
    assert base == with_stage


# 거르는 값마다 하나씩 골라 본 주소. 새 값이 생기면 여기에도 적어야 한다(아래 시험이 빠진 칸을 잡는다).
_ONE_OF_EACH = {
    "stage": "stage=MEASURE",
    "urgent": "urgent=1",
    "has_alert": "has_alert=1",
    "alert_type": "alert_type=drawing_overdue",
    "q": "q=가짜",
    "effective_stage": "stage=MEASURE",
    "team": "team=PRODUCTION",
    "sort": "sort=amount",
    "today": "today=1",
    "tower_mine": "tower_mine=1",
    "mine": "mine=1",
    "date": "date=2026-10-06",
    "field": "date=2026-10-06&field=construction",
    "risk": "risk=balance_due",
    "focus_order_id": "focus_order=1",
    "status": "status=ON_HOLD",
    "hold": "hold=1",
    "sort_dir": "sort=measure_date&dir=desc",
    "partner_org": "partner_org=all",
}
_FULL_TIME = re.compile(r"(datetime\.datetime\(\d+, \d+, \d+), [\d, ]+\)")


def _counted(app, query: str) -> str:
    """이 주소로 들어왔을 때 숫자판이 세는 쿼리. 부를 때마다 다른 시각은 날짜만 남긴다."""
    person = SimpleNamespace(id=1, name="가짜영업", username="fake", team="SALES", role="STAFF")
    with app.test_request_context(f"/erp/dashboard?{query}"):
        chosen = board_paths.parse_orders_dashboard_filters(request)
        counted = board_paths.build_orders_dashboard_queries(db_session, person, False, chosen)[1]
    made = counted.statement.compile()
    return f"{made} {_FULL_TIME.sub(r'\1', repr(made.params))}"


def _add_order_to_find() -> None:
    """찾은 주문이 없으면 현황판이 과거 이력으로 넘어가므로 하나 넣어 둔다."""
    db_session.add(Order(
        received_date="2026-10-01", customer_name="가짜", phone="010-0000-0000", address="가짜시 1",
        product="가짜장", status="RECEIVED", is_erp_order=True, erp_stage_code="RECEIVED",
        structured_data={"parties": {"customer": {"name": "가짜"}}},
    ))
    db_session.commit()


def _missing_in_key(app, client, monkeypatch, drop: str = "") -> set[str]:
    """세는 쿼리는 바꾸는데 캐시 키는 못 바꾸는 값. `drop` 은 키에서 일부러 지워 볼 칸이다."""
    base_sql = _counted(app, "")
    base_key = _summary_key(client, monkeypatch, "?view=fragment", drop)
    return {
        name for name, query in _ONE_OF_EACH.items()
        if _counted(app, query) != base_sql
        and _summary_key(client, monkeypatch, f"?view=fragment&{query}", drop) == base_key
    }


def test_every_filter_is_tried_below() -> None:
    names = {field.name for field in dataclasses.fields(board_paths.OrdersDashboardFilters)}
    assert names == set(_ONE_OF_EACH), "새로 생긴 거르는 값의 본보기 주소를 _ONE_OF_EACH 에 적는다"


def test_every_filter_feeding_the_stats_query_is_in_the_key(app, client, monkeypatch) -> None:
    _login_admin(client)
    _add_order_to_find()
    base = _counted(app, "")
    changing = {name for name, query in _ONE_OF_EACH.items() if _counted(app, query) != base}
    assert {"q", "team", "today", "mine", "date", "field", "risk", "status", "partner_org"} <= changing
    assert _missing_in_key(app, client, monkeypatch) == set()


def test_a_filter_left_out_of_the_key_is_caught(app, client, monkeypatch) -> None:
    """키에서 status 를 지우면 위 시험이 잡는다."""
    _login_admin(client)
    _add_order_to_find()
    assert _missing_in_key(app, client, monkeypatch, drop="status") == {"status"}
