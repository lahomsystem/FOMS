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
