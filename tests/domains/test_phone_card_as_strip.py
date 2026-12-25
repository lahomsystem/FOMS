"""폰 시공 탭 카드의 열린 AS 띠(사장님 2026-12-21 "김희철은 as접수인데 따로 표기해줘야지").

- 열린 AS(접수 · 처리 중)가 있으면 "주문 상태: 시공 완료 · AS 접수" 띠가 선다(분홍 fld-rm-strip--as).
- 대조군: AS 가 없거나 끝났으면 띠가 없다 · AS 방문 카드(배지가 이미 AS)는 띠를 겹쳐 달지 않는다 ·
  작은 줄(compact)은 띠가 없다 · 열린 재시공이 있으면 재시공 띠가 먼저다.
"""
from __future__ import annotations

from flask import render_template

from foms.services.orders.as_cycle_service import AS_IN_PROGRESS, AS_RECEIVED
from tests.support.construction_home_paths import AS_OPEN_LABEL, open_as_label

TEMPLATE = "construction/partials/mobile_site_card.html"
DONE = {"id": 6458, "customer": "가나다", "day": "2026-12-18", "drawing_missing": False, "phase": "done",
        "phase_label": "시공완료", "address": "어느 시 어느 길 1", "map_query": "어느 시 어느 길 1"}


def _card(app, card: dict, *, compact: bool = False, flag: bool = True) -> str:
    with app.test_request_context():
        mod = app.jinja_env.get_template(TEMPLATE).make_module({"flag_remake": flag})
        return str(mod.site_card(card, can=True, compact=compact))


def test_open_as_labels() -> None:
    assert AS_OPEN_LABEL == {AS_RECEIVED: "AS 접수", AS_IN_PROGRESS: "AS 처리 중"}
    assert open_as_label(None) == "" and open_as_label({}) == ""  # 대조군: AS 없음


def test_done_card_with_open_as_shows_strip(app) -> None:
    html = _card(app, {**DONE, "as_open": True, "as_label": "AS 접수"})
    assert "주문 상태: 시공 완료 · AS 접수" in html and "fld-rm-strip--as" in html
    doing = _card(app, {**DONE, "phase": "doing", "phase_label": "시공중", "as_open": True, "as_label": "AS 처리 중"})
    assert "주문 상태: 시공 · AS 처리 중" in doing


def test_no_strip_without_open_as_or_on_as_visit_or_compact(app) -> None:
    assert "data-fld-as-strip" not in _card(app, {**DONE, "as_open": False, "as_label": ""})
    assert "data-fld-as-strip" not in _card(app, {**DONE, "as_visit": True, "as_open": True, "as_label": "AS 접수"})
    small = _card(app, {**DONE, "as_open": True, "as_label": "AS 접수"}, compact=True)
    assert "data-fld-as-strip" not in small and "data-fld-as-chip" in small  # 작은 줄은 배지 옆 표시
    assert "data-fld-as-chip" not in _card(app, {**DONE, "as_open": False, "as_label": ""}, compact=True)
    assert "data-fld-as-chip" not in _card(app, {**DONE, "as_open": True, "as_label": "AS 접수"})  # 큰 카드는 띠만
    rm = {"no": 1, "status": "RECEIVED", "visit_date": "", "items": ["문짝"]}
    both = _card(app, {**DONE, "phase": "doing", "remake": rm, "as_open": True, "as_label": "AS 접수"})
    assert "재시공 접수" in both and "data-fld-as-strip" not in both


def test_site_detail_shows_same_strip(app) -> None:
    """현장 상세(카드를 누르면 열리는 화면)도 같은 띠 — 운영 #6458 상세가 '시공완료' 배지만 보였다."""
    def _detail(site: dict) -> str:
        with app.test_request_context("/erp/construction/dashboard?tab=drawing"):
            return render_template("construction/partials/mobile_site_detail.html", site=site,
                                   flag_remake=True, can_act_construction=True)

    assert "주문 상태: 시공 완료 · AS 접수" in _detail({**DONE, "as_open": True, "as_label": "AS 접수"})
    assert "data-fld-as-strip" not in _detail({**DONE, "as_open": False, "as_label": ""})
    assert "data-fld-as-strip" not in _detail({**DONE, "as_visit": True, "as_open": True, "as_label": "AS 접수"})
