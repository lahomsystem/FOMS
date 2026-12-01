"""출고 날짜 단추 "10 · AS 3"(사장님 2026-12-01 답 116) — 단추 시공 수 + AS 수 = 그날 출고 표 줄 수.

AS 수는 표가 AS 줄로 그리는 줄과 같은 판정(``row_kind`` · ``attach_shipment_row_kinds``)으로 센다. 견본 = 그날 시공 셋
(일반 · 같은 날 AS 방문도 있는 생산 + AS · 도면 단계 AS) + AS 줄 셋(완료 + AS 방문일 · 옛 흐름 CS + AS 의 시공일 칸 ·
생산 + AS 의 AS 방문일만). 대조군: AS 줄이 없는 날은 지금처럼 숫자 하나(바이트 그대로). '내 담당만' · 검색 · 협력사
거르기가 걸려도 같은 규칙. 쿼리는 늘지 않는다. 주문 만들기 · 로그인 도우미는 ``test_schedule_row_kind_surfaces.py`` 것.
이름 · 주소는 지어낸 것.
"""
from __future__ import annotations

import datetime
import re
from pathlib import Path

from sqlalchemy import event
from sqlalchemy.orm import load_only, selectinload

from db import db_session, engine
from foms.services.common import dashboard_cache as dc
from foms.services.datetime_kst import get_today_kst
from foms.services.shipment_read_model import (
    compute_shipment_derived_template_payloads,
    compute_shipment_panel_aggregates,
)
from models import Order, PartnerOrg
from tests.domains.test_schedule_row_kind_surfaces import (  # noqa: F401 — _reset_cache 는 fixture
    _cut,
    _d,
    _loaded,
    _login,
    _order,
    _reset_cache,
)

ROOT = Path(__file__).resolve().parents[2]
URL = "/erp/shipment"


def _seed(*, me: str = "가짜기사", partner_org_id: int | None = None) -> dict:
    """D1 = 시공 셋 + AS 줄 셋, D2 = 시공 하나(대조군). ``me`` 가 맡은 것: 일반 시공 · 완료 + AS 방문."""
    ids = {
        "plain": _order("가짜단추일반", stage="CONSTRUCTION", cons=_d(1), workers=[me]),
        "both": _order("가짜단추같은날", stage="PRODUCTION", status="AS_RECEIVED", cons=_d(1), as_visit=_d(1)),
        "drawing_as": _order("가짜단추도면AS", stage="DRAWING", status="AS_RECEIVED", cons=_d(1)),
        "done_visit": _order("가짜단추완료방문", stage="COMPLETED", status="AS_RECEIVED", as_visit=_d(1), workers=[me],
                             partner_org_id=partner_org_id),
        "cs_old": _order("가짜단추옛CS", stage="CS", status="AS_RECEIVED", cons=_d(1), partner_org_id=partner_org_id),
        "prod_visit": _order("가짜단추생산방문", stage="PRODUCTION", status="AS_RECEIVED", cons=_d(4), as_visit=_d(1)),
        "control": _order("가짜단추대조", stage="CONSTRUCTION", cons=_d(2)),
    }
    return ids


def _pc_rows(html: str) -> tuple[int, int]:
    """PC 출고 표 줄 수 · 그 가운데 AS 줄 수(하루치 출고표 줄은 id 접두어가 달라 안 섞인다)."""
    rows = re.findall(r'<tr id="shipment-row-\d+"[^>]*?data-as="(\d)"', html, flags=re.S)
    return len(rows), rows.count("1")


def _strip_numbers(html: str, day: str) -> dict:
    """한 날의 세 자리 숫자 — PC '날짜별 시공' 줄 · 태블릿 위 줄 단추 · 폰 날짜 칩."""
    pc = _cut(html, f'<a id="date-{day}"', "</a>")
    tab = _cut(html, f'data-ship-day="{day}"', "</a>")
    out = {"pc": (int(re.search(r'erp-scheduler-count">(\d+)<', pc).group(1)),
                  int(m.group(1)) if (m := re.search(r'erp-scheduler-count-as">AS (\d+)<', pc)) else 0),
           "tab": re.search(r"<em>(.*?)</em>", tab).group(1)}
    if f'data-shipment-date-chip="{day}"' in html:
        chip = _cut(html, f'data-shipment-date-chip="{day}"', "</a>")
        count = re.search(r'erp-shipment-mobile-date-chip__count">(.*?)</span>\n', chip).group(1)
        out["phone"] = re.sub(r"<[^>]+>", "", count)
    return out


def _chip_class(html: str, day: str) -> list[str]:
    """폰 날짜 칩 <a> 의 class 낱말들."""
    m = re.search(r'<a\s+class="([^"]*)"\s+href="[^"]*"\s+data-shipment-date-chip="' + day + '"', html)
    return m.group(1).split()


# ── 집계 ───────────────────────────────────────────────────────────────────────

def test_aggregates_count_as_rows_with_the_table_rule(app) -> None:
    ids = _seed()
    today = get_today_kst()
    agg = compute_shipment_panel_aggregates(_loaded(*ids.values()), today, today + datetime.timedelta(days=14), {})
    assert agg["construction_counts"] == {_d(1): 3, _d(2): 1, _d(4): 1}  # 지금 그대로
    assert agg["as_visit_counts"] == {_d(1): 3}  # 완료 방문 · 옛 CS 시공일 칸 · 생산 + AS 의 방문일만(대조군 D2 · D4 = 0)
    derived = compute_shipment_derived_template_payloads(
        today, today + datetime.timedelta(days=14), set(), agg["construction_counts"], _d(1), [], {}, {},
        as_visit_counts=agg["as_visit_counts"])
    by_day = {d["date"]: d for d in derived["construction_panel_dates"]}
    assert (by_day[_d(1)]["count"], by_day[_d(1)]["as_count"]) == (3, 3)
    assert (by_day[_d(2)]["count"], by_day[_d(2)]["as_count"]) == (1, 0)


def test_aggregates_read_no_more_queries(app) -> None:
    """라우트처럼 읽어 온 주문(일정 줄 · 구조 자료 실림)으로 셀 때 쿼리 0 — 이미 읽은 것만 쓴다."""
    ids = _seed()
    db_session.expire_all()
    orders = (db_session.query(Order).filter(Order.id.in_(list(ids.values())))
              .options(load_only(Order.id, Order.status, Order.erp_stage_code, Order.is_erp_order, Order.scheduled_date,
                                 Order.structured_data), selectinload(Order.schedule_dates)).all())
    n = {"n": 0}

    def _on(*_a) -> None:
        n["n"] += 1

    today = get_today_kst()
    event.listen(engine, "before_cursor_execute", _on)
    try:
        agg = compute_shipment_panel_aggregates(orders, today, today + datetime.timedelta(days=14), {})
    finally:
        event.remove(engine, "before_cursor_execute", _on)
    assert n["n"] == 0 and agg["as_visit_counts"] == {_d(1): 3}


# ── 화면: 단추 수 + AS 수 = 표 줄 수 ─────────────────────────────────────────────

def test_buttons_add_up_to_the_table_rows_on_pc_tablet_and_phone(app, client, monkeypatch) -> None:
    _seed()
    _login(client, monkeypatch, tablet=True)  # 모바일 셸 켬 — 한 응답에 PC 줄 · 태블릿 위 줄 · 폰 칩이 다 든다
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    rows, as_rows = _pc_rows(html)
    assert (rows, as_rows) == (6, 3)
    nums = _strip_numbers(html, _d(1))
    assert nums["pc"] == (3, 3) and sum(nums["pc"]) == rows
    assert nums["tab"] == '3 · <span class="foms-ship-day__as">AS 3</span>'
    assert nums["phone"] == "3 · AS 3"
    assert 'class="foms-ship-days has-as"' in html
    assert "has-as" in _chip_class(html, _d(1)) and "has-as" not in _chip_class(html, _d(2))
    assert '<span class="erp-shipment-mobile-date-chip__as">AS 3</span>' in _cut(html, f'data-shipment-date-chip="{_d(1)}"', "</a>")
    # 대조군: AS 줄이 없는 날은 지금처럼 숫자 하나(단추 · 줄 · 칩 모두 옛 글 그대로)
    other = _strip_numbers(html, _d(2))
    assert other["pc"] == (1, 0) and other["tab"] == "1건" and other["phone"] == "1"
    assert '<span class="badge badge-count erp-scheduler-count">1</span>\n' in _cut(html, f'<a id="date-{_d(2)}"', "</a>")
    control_day = client.get(f"{URL}?date={_d(2)}").get_data(as_text=True)
    assert _pc_rows(control_day) == (1, 0)


def test_mine_search_and_partner_filters_keep_the_sum(app, client, monkeypatch) -> None:
    """'내 담당만' · 검색 · 협력사 거르기 — 거른 주문만 세고, 그때도 단추 시공 수 + AS 수 = 표 줄 수."""
    user = _login(client, monkeypatch, role="STAFF", team="PRODUCTION")  # 범위 = 전부(시공자 이름도 내 것)
    org = PartnerOrg(name="가짜단추협력사")
    db_session.add(org)
    db_session.commit()
    org_id, me = org.id, user.name
    _seed(me=me, partner_org_id=org_id)

    def _check(query: str, expected: tuple[int, int]) -> None:
        dc.reset_dashboard_cache_runtime_for_tests()
        html = client.get(f"{URL}?date={_d(1)}&{query}").get_data(as_text=True)
        rows, as_rows = _pc_rows(html)
        nums = _strip_numbers(html, _d(1))
        assert nums["pc"] == expected, (query, nums)
        assert sum(nums["pc"]) == rows and nums["pc"][1] == as_rows, (query, rows, as_rows)

    _check("mine=", (3, 3))
    _check("mine=1", (1, 1))  # 내 것 = 일반 시공 · 완료 + AS 방문
    _check("mine=&q=가짜단추옛", (0, 1))  # 검색: 옛 CS + AS 하나(검색 중엔 표를 따로 읽는 길)
    _check(f"mine=&partner_org={org_id}", (0, 2))  # 협력사: 완료 방문 · 옛 CS


def test_rows_on_a_day_without_as_rows_render_like_before(app, client, monkeypatch) -> None:
    """AS 줄이 하나도 없는 14일 — 띠에 .has-as 가 안 붙고(단추 폭 그대로) 칩도 76px 그대로."""
    _order("가짜단추AS없음", stage="CONSTRUCTION", cons=_d(1))
    _login(client, monkeypatch, tablet=True)
    html = client.get(f"{URL}?date={_d(1)}").get_data(as_text=True)
    assert 'class="foms-ship-days" role="group"' in html and "has-as" not in html
    assert "<em>1건</em>" in _cut(html, f'data-ship-day="{_d(1)}"', "</a>")
    assert "erp-scheduler-count-as" not in html and "erp-shipment-mobile-date-chip__as" not in html


def test_route_query_count_does_not_grow_with_as_orders(app, client, monkeypatch) -> None:
    """AS 주문이 늘어도 출고 화면 쿼리 수는 같다(셈은 이미 읽은 패널 주문 · 일정 줄로)."""
    _seed()
    _login(client, monkeypatch)
    client.get(f"{URL}?date={_d(1)}")  # 설정 · 공휴일 캐시를 데운다

    def _count() -> int:
        dc.reset_dashboard_cache_runtime_for_tests()
        db_session.expire_all()
        n = {"n": 0}

        def _on(*_a) -> None:
            n["n"] += 1

        event.listen(engine, "before_cursor_execute", _on)
        try:
            assert client.get(f"{URL}?date={_d(1)}").status_code == 200
        finally:
            event.remove(engine, "before_cursor_execute", _on)
        return n["n"]

    small = _count()
    for i in range(4):
        _order(f"가짜단추더AS{i}", stage="COMPLETED", status="AS_RECEIVED", as_visit=_d(1))
        _order(f"가짜단추더생산AS{i}", stage="PRODUCTION", status="AS_RECEIVED", cons=_d(3), as_visit=_d(1))
    assert _count() == small


# ── 모양 계약 ──────────────────────────────────────────────────────────────────

def _read(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_css_widens_buttons_keeps_font_and_uses_as_row_colors() -> None:
    cols = re.sub(r"\s+", " ", _read("static/css/contexts/shipment/shipment-dashboard-columns.css"))
    rule = "body.erp-mobile-v2-layout .foms-ship-days.has-as { --ship-day-w: calc(66px * var(--foms-fs, 1)); }"
    mq = "@media (min-width: 992px) and (orientation: landscape) and (pointer: coarse)"
    assert rule in cols and cols.rindex(mq, 0, cols.index(rule)) > 0  # 태블릿 가로 문지기 안 · 60 → 66, 글자 그대로
    as_rule = cols.split(".foms-ship-day__as {")[1].split("}")[0]
    assert "var(--foms-color-danger-600" in as_rule and "font-size" not in as_rule  # 무채색 아님 · 13px 그대로
    pc_rule = cols.split(".erp-shipment-scheduler-col .erp-scheduler-count-as {")[1].split("}")[0]
    assert "font-size: 0.85rem" in pc_rule  # 옆 시공 수 딱지와 같은 크기
    main = _read("templates/shipment/partials/dashboard_main.html")
    assert '<span class="badge bg-danger erp-scheduler-count-as">AS {{ item.as_count }}</span>' in main  # PC AS 줄 딱지 색
    assert "shipment-dashboard-columns.css') }}?v=20261201s" in main
    mobile = re.sub(r"\s+", " ", _read("static/css/components/foms-shipment-mobile.css"))
    assert ".erp-shipment-mobile-date-chip.has-as { flex: 0 0 auto; }" in mobile
    assert "var(--foms-stage-drawing" in mobile.split(".erp-shipment-mobile-date-chip__as {")[1].split("}")[0]  # 폰 AS 카드 색
    for rel in ("templates/shipment/dashboard.html", "templates/shipment/partials/dashboard_fragment.html"):
        assert "foms-shipment-mobile.css') }}?v=20261201s" in _read(rel), rel


def test_partner_shipment_tab_is_untouched() -> None:
    """협력사 출고 탭은 날짜 단추 집계를 안 쓴다 — 이번 고침이 닿지 않는다."""
    for path in (ROOT / "templates/partner").rglob("*.html"):
        text = path.read_text(encoding="utf-8")
        assert "as_count" not in text and "foms-ship-day__as" not in text, path
    assert "construction_panel_dates" not in _read("foms/services/partners/shipment_board.py")
