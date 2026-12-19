"""알림 표시(from_alert) — 그 주문을 짚는 알림 주소에만 붙고, 종 목록 · 여는 길 둘 다 붙인다(2026-12-19)."""
from pathlib import Path

from foms.services.notifications.open_path import is_alert_entry, mark_alert_entry

ROOT = Path(__file__).resolve().parents[2]


def test_mark_only_focus_order_urls():
    assert mark_alert_entry("/erp/shipment?date=2026-12-16&focus_order=4968&remake=1") == (
        "/erp/shipment?date=2026-12-16&focus_order=4968&remake=1&from_alert=1")
    assert mark_alert_entry("/erp/completion?focus_order=5") == "/erp/completion?focus_order=5&from_alert=1"
    assert mark_alert_entry("/erp/orders/5/mobile") == "/erp/orders/5/mobile"
    assert mark_alert_entry("/erp/shipment") == "/erp/shipment"
    once = mark_alert_entry("/erp/as?focus_order=5")
    assert mark_alert_entry(once) == once


def test_is_alert_entry_needs_both_marks():
    assert is_alert_entry({"from_alert": "1", "focus_order": "5"}) is True
    assert is_alert_entry({"focus_order": "5"}) is False
    assert is_alert_entry({"from_alert": "1"}) is False


def test_both_outlets_and_completion_api_carry_the_mark():
    assert "mark_alert_entry(url)" in (ROOT / "foms/web/notification_open.py").read_text(encoding="utf-8")
    api = (ROOT / "foms/api/notifications/__init__.py").read_text(encoding="utf-8")
    assert 'mark_alert_entry(link["deep_link_url"])' in api
    feed = (ROOT / "static/js/cs/completion-feed.js").read_text(encoding="utf-8")
    desk = (ROOT / "static/js/cs/completion-desk.js").read_text(encoding="utf-8")
    assert "apiParams.set('from_alert', '1')" in feed and "p.set('from_alert', '1')" in desk
