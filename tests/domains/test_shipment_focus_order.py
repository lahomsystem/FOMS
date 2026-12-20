"""출고 알림 주소의 focus_order 줄 짚기 계약(JS 셀렉터 · 강조 CSS)."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHANGE_ALERT_JS = "static/js/shipment/shipment-change-alert.js"


def test_알림_주소의_focus_order_줄을_첫_로드와_셸_스왑에서_짚는다():
    """출고 알림 → `/erp/shipment?date=..&focus_order=N` 이 그 주문 줄 · 카드로 스크롤하고 잠깐 짚는다."""
    js = (ROOT / CHANGE_ALERT_JS).read_text(encoding="utf-8")
    assert "get('focus_order')" in js
    for sel in (
        "#shipment-dashboard-table tr[data-order-id=",
        "#foms-tablet-ship-grid tr[data-order-id=",
        "[data-ship-ph-row=",
        "article.queue-card[data-order-id=",
    ):
        assert sel in js, sel
    assert "focusOrderSoon" in js and "event.detail.url" in js
    assert js.count("foms:erp-shell-fragment-swapped") == 2
    assert len(js.splitlines()) < 300
    phone = (ROOT / "static/css/contexts/shipment/phone-schedule.css").read_text(encoding="utf-8")
    assert ".ship-ph-row.erp-ship-change-flash" in phone
    card = (ROOT / "static/css/components/foms-shipment-mobile.css").read_text(encoding="utf-8")
    assert ".queue-card.erp-ship-change-flash" in card


FOCUS_MARK_JS = "static/js/shipment/shipment-focus-mark.js"
EXTRAS_CSS = "static/css/contexts/shipment/dashboard-table-extras.css"
DASHBOARD_MAIN = "templates/shipment/partials/dashboard_main.html"


def test_짚은_줄에_깜빡임이_끝난_뒤에도_옅은_테두리가_남고_다른_줄을_누르면_사라진다():
    """focus_order 로 들어온 줄 → shipment-focus-mark.js 가 erp-ship-focus-mark 를 달고, 다른 출고 줄을 누르면 뗀다."""
    alert = (ROOT / CHANGE_ALERT_JS).read_text(encoding="utf-8")
    assert "fomsShipFocusMark(row)" in alert and "fomsShipFocusRemake(id)" in alert
    assert "params.get('remake') === '1'" in alert
    mark = (ROOT / FOCUS_MARK_JS).read_text(encoding="utf-8")
    assert "__FOMS_SHIPMENT_FOCUS_MARK_BOUND" in mark
    assert "erp-ship-focus-mark" in mark
    assert "[data-ship-rmk] [data-rmk-row][data-order=" in mark
    assert "classList.remove(MARK_CLASS)" in mark and "addEventListener('click'" in mark
    assert "$(" not in mark and "jQuery" not in mark
    assert len(mark.splitlines()) < 300
    main = (ROOT / DASHBOARD_MAIN).read_text(encoding="utf-8")
    # 새 파일은 짚기 코드(change-alert)보다 먼저 실려야 한다.
    assert main.index("shipment-focus-mark.js') }}?v=20261219a") < main.index("shipment-change-alert.js') }}?v=20261218b")


def test_옅은_테두리와_고른_깜빡임은_칸_위에_덮는_막으로_칠한다():
    """칸 box-shadow 는 시공자 칸 단추 등에 가려 하얀 칸이 남았다 → td::after 막이 모든 칸을 고르게 칠한다."""
    css = (ROOT / EXTRAS_CSS).read_text(encoding="utf-8")
    assert "tr.erp-ship-focus-mark > td::after" in css
    assert "tr.erp-ship-change-flash > td::after" in css
    assert "tr.erp-ship-focus-mark > td:first-child::after" in css and "tr.erp-ship-focus-mark > td:last-child::after" in css
    assert "pointer-events: none" in css
    assert ".ship-rmk__row.erp-ship-focus-mark" in css
    # 옛 칸 box-shadow 키프레임 방식(칸 안 덩어리에 가림)은 없다 — 키프레임은 막의 바탕색만 바꾼다.
    keyframes = css.split("@keyframes erp-ship-change-target-flash", 1)[1].split("}\n}", 1)[0]
    assert "background-color" in keyframes and "box-shadow" not in keyframes
    # 상태 표시는 무채색이 아니라 붉은 계열.
    assert "rgba(220, 38, 38, 0.55)" in css


def test_재시공_띠는_한_줄이라_짚어도_다른_판을_열거나_닫지_않는다():
    """2026-12-19 시안 A — 오른쪽 '재방문 잡기' 판이 없어졌다. 짚기는 그 줄로 옮겨 테두리만 남기고, 줄을 누르지 않는다."""
    mark = (ROOT / FOCUS_MARK_JS).read_text(encoding="utf-8")
    remake = mark.split("function focusRemake", 1)[1].split("\n  }\n", 1)[0]
    assert "data-rmk-close" not in mark and "row.click()" not in remake
    assert "scrollIntoView" in remake and "markRow(row)" in remake
