from pathlib import Path


from functools import partial
from tests.support.session_login import login_admin_user

ROOT = Path(__file__).resolve().parents[2]


_login_erp_admin = partial(login_admin_user, username="notification_badge_admin", name="Notification Badge Admin")


def test_erp_pages_use_single_notification_badge_fetch(client):
    _login_erp_admin(client)

    layout_scripts = (ROOT / "templates/partials/shared/layout_scripts.html").read_text(
        encoding="utf-8"
    )
    layout_head = (ROOT / "templates/partials/shared/layout_head.html").read_text(encoding="utf-8")
    chat_js = (ROOT / "static/js/runtime/layout-scripts-chat.js").read_text(encoding="utf-8")
    head_init_js = (ROOT / "static/js/runtime/layout-head-init.js").read_text(encoding="utf-8")

    # Shared badge fetch lives in inline layout_scripts (zero-RTT delivery; SSOT: layout-scripts-chat.js).
    assert "js/runtime/layout-shared.bundle.js" not in layout_scripts
    assert "js/runtime/layout-scripts-chat.js" not in layout_scripts
    assert "window.FOMSNotificationBadge" in layout_scripts
    assert chat_js.count("/erp/api/notifications/badge") == 1
    assert "window.FOMSNotificationBadge" in chat_js
    assert "setInterval(loadNotificationBadge, 60000)" not in chat_js
    assert "function initGlobalSocketIO()" in layout_head
    assert "js/runtime/layout-head-init.js" not in layout_head
    assert "refreshErpNotificationUI({ reason: 'socket-connect' });" in head_init_js
    assert "refreshErpNotificationUI({ force: true, reason: 'erp-notification' });" in head_init_js

    # Orders ERP dashboard: no inline `loadNotificationBadge(true);` — badge UI is wired from
    # `erp-dashboard-entry.js`, which loads `dashboard-notifications.js` (not a literal script
    # tag in HTML). Production still inlines two eager refreshes; construction moved the same
    # two calls into an external bundle (2026-08-11 프래그먼트 전송량 감축) — 세는 곳만 옮긴다.
    expected_badge_refresh_calls = {
        "/erp/dashboard": 0,
    }  # 옛 생산 보드(인라인 두 번)는 2026-11-27 지움
    construction_js = (ROOT / "static/js/construction/dashboard.js").read_text(encoding="utf-8")
    assert construction_js.count("loadNotificationBadge(true);") == 2

    for path in ("/erp/dashboard", "/erp/construction/dashboard"):
        response = client.get(path)
        assert response.status_code == 200
        body = response.get_data(as_text=True)
        if path == "/erp/construction/dashboard":
            # 인라인 호출은 0이어야 한다(외부 번들이 유일한 호출처 = 중복 폴링 차단 계약).
            assert body.count("loadNotificationBadge(true);") == 0
            # 옛 스크립트이거나, 새 화면이면 그 일을 옮겨 담은 묶음이다.
            assert "js/construction/dashboard.js" in body or "dist/construction-home.js" in body
            continue
        assert body.count("loadNotificationBadge(true);") == expected_badge_refresh_calls[path]
        if path == "/erp/dashboard":
            assert "js/orders/erp-dashboard-entry.js" in body
